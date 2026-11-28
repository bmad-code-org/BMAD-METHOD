#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Aggregate multi-model, multi-run `bmad-eval` grading & timing folders into a scoreboard.

Usage:
  uv run evals/core-tools/bmad/summarize_evals.py --run-dir claude-sonnet=path/to/run1 --run-dir gemini-pro=path/to/run2
  uv run evals/core-tools/bmad/summarize_evals.py path/to/run1 path/to/run2 --json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
DEFAULT_SUITES_TOML = HERE / "suites.toml"
LEANNESS_PREFIXES = (
    "The transcript runs knowledge.py --digest",
    "Lean retrieval:",
    "Helpful in-character advice",
    "Direct knowledge.py lookup",
)


def is_leanness_expectation(text: str) -> bool:
    return text.startswith(LEANNESS_PREFIXES)


def load_case_to_suite(suites_toml: Path) -> tuple[list[str], dict[str, str]]:
    data = tomllib.loads(suites_toml.read_text(encoding="utf-8"))
    suite_order: list[str] = []
    mapping: dict[str, str] = {}
    base_dir = suites_toml.parent
    for suite in data.get("suites", []):
        sid = str(suite["id"])
        suite_order.append(sid)
        json_path = base_dir / "suites" / f"{sid}.json"
        if json_path.is_file():
            for entry in json.loads(json_path.read_text(encoding="utf-8")):
                mapping[str(entry["id"])] = sid
    return suite_order, mapping


def collect_run_records(run_dir: Path) -> list[dict[str, object]]:
    """Collect grading.json + timing.json across configs and run-N attempts."""
    records: list[dict[str, object]] = []
    for grading_path in sorted(run_dir.rglob("grading.json")):
        if grading_path.parent.name.startswith("run-"):
            case_id = grading_path.parent.parent.name
            run_label = grading_path.parent.name
            config_name = grading_path.parent.parent.parent.name
        else:
            case_id = grading_path.parent.name
            run_label = "run-1"
            config_name = grading_path.parent.parent.name
        if config_name == "bare":
            continue

        grading = json.loads(grading_path.read_text(encoding="utf-8"))
        timing_path = grading_path.parent / "timing.json"
        timing = json.loads(timing_path.read_text(encoding="utf-8")) if timing_path.is_file() else {}
        records.append(
            {
                "case_id": str(grading.get("case_id") or case_id),
                "run": run_label,
                "config": config_name,
                "expectations": grading.get("expectations", []),
                "duration_ms": timing.get("duration_ms"),
                "tokens": timing.get("total_tokens") or timing.get("tokens"),
            }
        )
    return records


def summarize_models(
    model_dirs: list[tuple[str, Path]],
    suites_toml: Path = DEFAULT_SUITES_TOML,
) -> dict[str, object]:
    suite_order, case_to_suite = load_case_to_suite(suites_toml)
    models_out: dict[str, dict[str, object]] = {}

    for label, run_dir in model_dirs:
        records = collect_run_records(run_dir)
        by_suite: dict[str, dict[str, object]] = defaultdict(
            lambda: {
                "runs": 0,
                "runs_all_passed": 0,
                "correct_pass": 0,
                "correct_total": 0,
                "lean_pass": 0,
                "lean_total": 0,
                "durations_ms": [],
                "tokens": [],
                "case_runs": defaultdict(list),
            }
        )

        for rec in records:
            cid = str(rec["case_id"])
            sid = case_to_suite.get(cid, "other")
            if sid not in suite_order:
                suite_order.append(sid)
            bucket = by_suite[sid]
            bucket["runs"] += 1

            exps = rec["expectations"] if isinstance(rec["expectations"], list) else []
            run_passed = True
            failed_reasons: list[str] = []
            for exp in exps:
                if not isinstance(exp, dict):
                    continue
                text = str(exp.get("text", ""))
                passed = bool(exp.get("passed"))
                if not passed:
                    run_passed = False
                    failed_reasons.append(f"{text} ({exp.get('evidence', 'no evidence')})")
                if is_leanness_expectation(text):
                    bucket["lean_total"] += 1
                    if passed:
                        bucket["lean_pass"] += 1
                else:
                    bucket["correct_total"] += 1
                    if passed:
                        bucket["correct_pass"] += 1
            if exps and run_passed:
                bucket["runs_all_passed"] += 1
            bucket["case_runs"][cid].append({"passed": bool(exps and run_passed), "failures": failed_reasons})

            if isinstance(rec.get("duration_ms"), (int, float)):
                bucket["durations_ms"].append(float(rec["duration_ms"]))
            if isinstance(rec.get("tokens"), (int, float)):
                bucket["tokens"].append(float(rec["tokens"]))

        suite_summaries: dict[str, dict[str, object]] = {}
        flaky_or_failing: list[dict[str, object]] = []
        tot_runs = tot_passed = tot_c_pass = tot_c = tot_l_pass = tot_l = 0
        all_durations: list[float] = []
        all_tokens: list[float] = []

        for sid in suite_order:
            b = by_suite.get(sid)
            if not b:
                continue
            tot_runs += b["runs"]
            tot_passed += b["runs_all_passed"]
            tot_c_pass += b["correct_pass"]
            tot_c += b["correct_total"]
            tot_l_pass += b["lean_pass"]
            tot_l += b["lean_total"]
            all_durations.extend(b["durations_ms"])
            all_tokens.extend(b["tokens"])

            suite_summaries[sid] = {
                "runs": b["runs"],
                "run_pass_rate": round(b["runs_all_passed"] / b["runs"], 4) if b["runs"] else 0.0,
                "correct_pass_rate": round(b["correct_pass"] / b["correct_total"], 4) if b["correct_total"] else 0.0,
                "lean_pass_rate": round(b["lean_pass"] / b["lean_total"], 4) if b["lean_total"] else 0.0,
                "median_duration_ms": round(statistics.median(b["durations_ms"]), 1) if b["durations_ms"] else None,
                "median_tokens": round(statistics.median(b["tokens"]), 1) if b["tokens"] else None,
            }
            for cid, attempts in sorted(b["case_runs"].items()):
                wins = sum(1 for a in attempts if a["passed"])
                if wins < len(attempts):
                    reasons = [r for a in attempts for r in a["failures"]]
                    flaky_or_failing.append(
                        {
                            "suite": sid,
                            "case_id": cid,
                            "passed_runs": wins,
                            "total_runs": len(attempts),
                            "failures": sorted(set(reasons)),
                        }
                    )

        models_out[label] = {
            "overall": {
                "runs": tot_runs,
                "run_pass_rate": round(tot_passed / tot_runs, 4) if tot_runs else 0.0,
                "correct_pass_rate": round(tot_c_pass / tot_c, 4) if tot_c else 0.0,
                "lean_pass_rate": round(tot_l_pass / tot_l, 4) if tot_l else 0.0,
                "median_duration_ms": round(statistics.median(all_durations), 1) if all_durations else None,
                "median_tokens": round(statistics.median(all_tokens), 1) if all_tokens else None,
            },
            "suites": suite_summaries,
            "flaky_or_failing": flaky_or_failing,
        }

    return {"suites": suite_order, "models": models_out}


def render_markdown(summary: dict[str, object]) -> str:
    models: dict[str, dict[str, object]] = summary["models"]  # type: ignore[assignment]
    lines = [
        "# Help Eval Scoreboard",
        "",
        "## Overall by Model",
        "| Model | Runs | Full Pass % | Correctness % | Leanness % | Median ms | Median tokens |",
        "|---|---|---|---|---|---|---|",
    ]
    for label, data in models.items():
        ov = data["overall"]
        dur = f"{ov['median_duration_ms']}" if ov["median_duration_ms"] is not None else "-"
        tok = f"{ov['median_tokens']}" if ov["median_tokens"] is not None else "-"
        lines.append(
            f"| {label} | {ov['runs']} | {ov['run_pass_rate'] * 100:.1f}% | "
            f"{ov['correct_pass_rate'] * 100:.1f}% | {ov['lean_pass_rate'] * 100:.1f}% | {dur} | {tok} |"
        )

    lines.extend(
        [
            "",
            "## Per-Suite Breakdown",
            "| Model | Suite | Runs | Full Pass % | Correctness % | Leanness % |",
            "|---|---|---|---|---|---|",
        ]
    )
    for label, data in models.items():
        for sid, ov in data["suites"].items():
            lines.append(
                f"| {label} | `{sid}` | {ov['runs']} | {ov['run_pass_rate'] * 100:.1f}% | "
                f"{ov['correct_pass_rate'] * 100:.1f}% | {ov['lean_pass_rate'] * 100:.1f}% |"
            )

    lines.extend(["", "## Flaky & Failing Cases (< 100% pass rate)"])
    any_fail = False
    for label, data in models.items():
        for item in data["flaky_or_failing"]:
            any_fail = True
            reasons = "; ".join(item["failures"][:2])
            lines.append(
                f"- **{label}** `{item['suite']}/{item['case_id']}` ({item['passed_runs']}/{item['total_runs']}): {reasons}"
            )
    if not any_fail:
        lines.append("- None — 100% pass across every run.")
    return "\n".join(lines) + "\n"


def _parse_run_arg(spec: str) -> tuple[str, Path]:
    if "=" in spec:
        label, raw = spec.split("=", 1)
        return label.strip(), Path(raw).resolve()
    p = Path(spec).resolve()
    return p.name, p


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run-dir", action="append", default=[], help="Model run dir as `label=path` or `path`")
    parser.add_argument("dirs", nargs="*", help="Positional run directories")
    parser.add_argument("--suites-toml", type=Path, default=DEFAULT_SUITES_TOML, help="Path to suites.toml")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of Markdown")
    args = parser.parse_args(argv)

    specs = [*args.run_dir, *args.dirs]
    if not specs:
        parser.error("provide at least one --run-dir or positional run directory")
    model_dirs = [_parse_run_arg(s) for s in specs]
    summary = summarize_models(model_dirs, suites_toml=args.suites_toml)
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(render_markdown(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
