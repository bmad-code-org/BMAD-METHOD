#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Aggregate multi-model, multi-run `bmad-eval` grading & timing folders into scoreboards and human-review reports.

Usage:
  uv run evals/core-tools/bmad/summarize_evals.py --run-dir claude-sonnet=path/to/run1 --run-dir gemini-pro=path/to/run2
  uv run evals/core-tools/bmad/summarize_evals.py --run-dir opus=path/to/r1 --run-dir neon=path/to/r2 --report-dir path/to/report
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
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from grade_runs import extract_transcript_summary  # noqa: E402

DEFAULT_SUITES_TOML = HERE / "suites.toml"
LEANNESS_PREFIXES = (
    "The transcript runs knowledge.py --digest",
    "Lean retrieval:",
    "Helpful in-character advice",
    "Direct knowledge.py lookup",
    "Uses `--search`",
    "Searches or loads ",
    "Runs `knowledge.py",
    "Finds `custom/",
    "Sees both `method`",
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


def _extract_duration_ms(timing: dict) -> float | None:
    dur = timing.get("duration_ms")
    if isinstance(dur, (int, float)):
        return float(dur)
    elapsed = timing.get("elapsed_s")
    if isinstance(elapsed, (int, float)):
        return round(float(elapsed) * 1000, 1)
    return None


def _extract_tokens(timing: dict, tx: dict | None = None) -> int | float | None:
    tok = timing.get("total_tokens")
    if not isinstance(tok, (int, float)):
        tok = timing.get("tokens")
    if isinstance(tok, (int, float)) and tok > 0:
        return tok
    if isinstance(tx, dict):
        usage = tx.get("usage")
        if isinstance(usage, dict):
            utok = usage.get("total_tokens")
            if isinstance(utok, (int, float)) and utok > 0:
                return utok
    return tok if isinstance(tok, (int, float)) else None


def _validate_model_dirs(model_dirs: list[tuple[str, Path]]) -> None:
    seen_labels: set[str] = set()
    for label, run_dir in model_dirs:
        if not run_dir.is_dir():
            raise FileNotFoundError(f"run directory not found for {label!r}: {run_dir}")
        if label in seen_labels:
            raise ValueError(f"Duplicate run label {label!r}; pass distinct `label=path` arguments.")
        seen_labels.add(label)


def _iter_trial_folders(run_dir: Path) -> list[Path]:
    folders: set[Path] = set()
    for marker in ("case.json", "grading.json"):
        for path in run_dir.rglob(marker):
            parent = path.parent
            if "bare" in parent.relative_to(run_dir).parts:
                continue
            folders.add(parent)
    return sorted(folders)


def _load_grading_or_missing(run_folder: Path) -> dict[str, object]:
    grading_path = run_folder / "grading.json"
    if grading_path.is_file():
        try:
            data = json.loads(grading_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("expectations"), list):
                # `"passed": null` is not applicable: neither a pass nor a fail. A missing verdict still fails.
                exps = [e for e in data["expectations"] if not (isinstance(e, dict) and e.get("passed", False) is None)]
                # Every check not applicable is its own state: there was nothing to pass or fail.
                return {**data, "expectations": exps, "not_applicable": bool(data["expectations"]) and not exps}
        except json.JSONDecodeError:
            pass
    return {
        "expectations": [{"text": "Grading completed", "passed": False, "evidence": "missing or invalid grading.json"}],
        "judge_model": "ungraded",
    }


def collect_run_records(run_dir: Path) -> list[dict[str, object]]:
    """Collect trial grading + timing across configs and run-N attempts (including ungraded failures)."""
    records: list[dict[str, object]] = []
    for run_folder in _iter_trial_folders(run_dir):
        if run_folder.name.startswith("run-"):
            case_id = run_folder.parent.name
            run_label = run_folder.name
            config_name = run_folder.parent.parent.name
        else:
            case_id = run_folder.name
            run_label = "run-1"
            config_name = run_folder.parent.name
        if config_name == "bare":
            continue

        grading = _load_grading_or_missing(run_folder)
        case_path = run_folder / "case.json"
        case_data = json.loads(case_path.read_text(encoding="utf-8")) if case_path.is_file() else {}
        timing_path = run_folder / "timing.json"
        timing = json.loads(timing_path.read_text(encoding="utf-8")) if timing_path.is_file() else {}
        tok = _extract_tokens(timing, None)
        if (tok is None or tok <= 0) and (run_folder / "transcript.jsonl").is_file():
            tok = _extract_tokens(timing, extract_transcript_summary(run_folder / "transcript.jsonl"))
        records.append(
            {
                "case_id": str(grading.get("case_id") or case_data.get("id") or case_id),
                "run": run_label,
                "config": config_name,
                "expectations": grading.get("expectations", []),
                "not_applicable": bool(grading.get("not_applicable")),
                "duration_ms": _extract_duration_ms(timing),
                "tokens": tok,
            }
        )
    return records


def summarize_models(
    model_dirs: list[tuple[str, Path]],
    suites_toml: Path = DEFAULT_SUITES_TOML,
) -> dict[str, object]:
    _validate_model_dirs(model_dirs)
    suite_order, case_to_suite = load_case_to_suite(suites_toml)
    models_out: dict[str, dict[str, object]] = {}

    for label, run_dir in model_dirs:
        records = collect_run_records(run_dir)
        by_suite: dict[str, dict[str, object]] = defaultdict(
            lambda: {
                "runs": 0,
                "not_applicable": 0,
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
            if rec.get("not_applicable"):
                bucket["not_applicable"] += 1
                continue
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
        tot_runs = tot_na = tot_passed = tot_c_pass = tot_c = tot_l_pass = tot_l = 0
        all_durations: list[float] = []
        all_tokens: list[float] = []

        for sid in suite_order:
            b = by_suite.get(sid)
            if not b:
                continue
            tot_runs += b["runs"]
            tot_na += b["not_applicable"]
            tot_passed += b["runs_all_passed"]
            tot_c_pass += b["correct_pass"]
            tot_c += b["correct_total"]
            tot_l_pass += b["lean_pass"]
            tot_l += b["lean_total"]
            all_durations.extend(b["durations_ms"])
            all_tokens.extend(b["tokens"])

            suite_summaries[sid] = {
                "runs": b["runs"],
                "not_applicable": b["not_applicable"],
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
                "not_applicable": tot_na,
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


def collect_review_cases(
    model_dirs: list[tuple[str, Path]],
    suites_toml: Path = DEFAULT_SUITES_TOML,
) -> list[dict[str, object]]:
    """Collect complete Q&A + tool-call + judge verdict data across models and trials."""
    _validate_model_dirs(model_dirs)
    suite_order, case_to_suite = load_case_to_suite(suites_toml)
    cases_map: dict[str, dict[str, object]] = {}

    for label, run_dir in model_dirs:
        for run_folder in _iter_trial_folders(run_dir):
            if run_folder.name.startswith("run-"):
                fallback_id = run_folder.parent.name
                run_label = run_folder.name
            else:
                fallback_id = run_folder.name
                run_label = "run-1"

            grading = _load_grading_or_missing(run_folder)
            case_json_path = run_folder / "case.json"
            case_data = json.loads(case_json_path.read_text(encoding="utf-8")) if case_json_path.is_file() else {}
            timing_path = run_folder / "timing.json"
            timing = json.loads(timing_path.read_text(encoding="utf-8")) if timing_path.is_file() else {}
            tx = extract_transcript_summary(run_folder / "transcript.jsonl")

            cid = str(grading.get("case_id") or case_data.get("id") or fallback_id)
            sid = case_to_suite.get(cid, "other")
            if sid not in suite_order:
                suite_order.append(sid)

            entry = cases_map.setdefault(
                cid,
                {
                    "suite": sid,
                    "case_id": cid,
                    "question": str(case_data.get("input") or ""),
                    "state_prefix": str(case_data.get("state_prefix") or ""),
                    "staged_skills": [str(s) for s in (case_data.get("skills") or [])],
                    "rubric": [str(r) for r in (case_data.get("rubric") or [])],
                    "models": defaultdict(list),
                },
            )
            if not entry["question"] and (run_folder / "prompt.txt").is_file():
                entry["question"] = (run_folder / "prompt.txt").read_text(encoding="utf-8").strip()

            raw_exps = grading.get("expectations") if isinstance(grading.get("expectations"), list) else []
            exps = [
                {
                    **e,
                    "kind": "leanness" if is_leanness_expectation(str(e.get("text") or "")) else "correctness",
                }
                for e in raw_exps
                if isinstance(e, dict)
            ]
            correct_exps = [e for e in exps if e["kind"] == "correctness"]
            lean_exps = [e for e in exps if e["kind"] == "leanness"]
            not_applicable = bool(grading.get("not_applicable"))
            passed = not_applicable or (bool(exps) and all(bool(e.get("passed")) for e in exps))
            correct_passed = all(bool(e.get("passed")) for e in correct_exps) if correct_exps else True
            lean_passed = all(bool(e.get("passed")) for e in lean_exps) if lean_exps else True
            tokens = _extract_tokens(timing, tx)
            compact_tool_calls = [
                {
                    "index": tc.get("index"),
                    "name": tc.get("name"),
                    "parameters": tc.get("parameters", {}),
                }
                for tc in (tx.get("tool_calls") or [])
                if isinstance(tc, dict)
            ]
            entry["models"][label].append(
                {
                    "run": run_label,
                    "passed": passed,
                    "not_applicable": not_applicable,
                    "correct_passed": correct_passed,
                    "lean_passed": lean_passed,
                    "judge_model": str(grading.get("judge_model") or ""),
                    "duration_ms": _extract_duration_ms(timing),
                    "tokens": tokens,
                    "tool_calls": compact_tool_calls,
                    "final_response": str(tx.get("final_response") or ""),
                    "expectations": exps,
                    "rubric_feedback": grading.get("rubric_feedback") or {},
                }
            )

    suite_rank = {sid: idx for idx, sid in enumerate(suite_order)}
    out: list[dict[str, object]] = []
    for item in cases_map.values():
        models_dict = {m: item["models"][m] for m in dict.fromkeys(lbl for lbl, _ in model_dirs) if m in item["models"]}
        all_trials = [t for trials in models_dict.values() for t in trials]
        any_failed = any(not t["passed"] for t in all_trials)
        pass_flags = {t["passed"] for t in all_trials}
        disagreement = len(pass_flags) > 1
        any_correct_failed = any(not t["correct_passed"] for t in all_trials)
        correct_fail_count = sum(1 for t in all_trials if not t["correct_passed"])
        correct_disagreement = len({t["correct_passed"] for t in all_trials}) > 1
        any_lean_only_failed = (not any_correct_failed) and any(not t["lean_passed"] for t in all_trials)
        out.append(
            {
                **item,
                "models": models_dict,
                "any_failed": any_failed,
                "disagreement": disagreement,
                "any_correct_failed": any_correct_failed,
                "correct_fail_count": correct_fail_count,
                "correct_disagreement": correct_disagreement,
                "any_lean_only_failed": any_lean_only_failed,
            }
        )

    out.sort(
        key=lambda c: (
            -int(c["correct_fail_count"]),
            not c["any_correct_failed"],
            not c["correct_disagreement"],
            not c["any_failed"],
            suite_rank.get(c["suite"], 999),
            c["case_id"],
        )
    )
    return out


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
    total_runs = sum(int(d["overall"]["runs"]) for d in models.values())
    not_applicable = sum(int(d["overall"]["not_applicable"]) for d in models.values())
    if not_applicable:
        lines.append(f"- Not applicable, left out of the rates: {not_applicable} run(s) where no check applied.")
    if total_runs == 0:
        lines.append("- No graded runs found.")
    elif not any_fail:
        lines.append("- None — 100% pass across every run.")
    return "\n".join(lines) + "\n"


def _format_case_markdown(case: dict[str, object]) -> list[str]:
    if case.get("any_correct_failed"):
        status_tag = "ACCURACY FAIL"
    elif case.get("any_lean_only_failed") or case.get("any_failed"):
        status_tag = "LEAN ONLY"
    else:
        status_tag = "PASS"
    lines = [
        f"## [{status_tag}] `{case['suite']}/{case['case_id']}`",
        "",
        f"**Question:** {case['question']}",
        "",
    ]
    if case.get("state_prefix"):
        lines.extend(["**Workspace / State Prefix:**", "```text", str(case["state_prefix"]).strip(), "```", ""])
    if case.get("staged_skills"):
        lines.extend([f"**Staged Skills ({len(case['staged_skills'])}):** `{'`, `'.join(case['staged_skills'])}`", ""])
    if case.get("rubric"):
        lines.append("**Rubric:**")
        for r in case["rubric"]:
            lines.append(f"- {r}")
        lines.append("")

    for model_label, trials in case["models"].items():
        for t in trials:
            acc = "ACCURATE" if t.get("correct_passed", t["passed"]) else "INCORRECT"
            if t.get("not_applicable"):
                acc = "NOT APPLICABLE"
            lean = "LEAN" if t.get("lean_passed", True) else "VERBOSE"
            dur = f"{t['duration_ms']}ms" if t["duration_ms"] is not None else "-"
            tok = f"{t['tokens']} tok" if t["tokens"] is not None else "-"
            judge = t["judge_model"] or "unknown"
            lines.append(
                f"### {model_label} (`{t['run']}`) — **Accuracy: {acc}** | **Leanness: {lean}** "
                f"(Judge: `{judge}`, {dur}, {tok})"
            )
            lines.append("")
            if t["tool_calls"]:
                lines.append("**Tool Calls:**")
                for tc in t["tool_calls"]:
                    params = json.dumps(tc.get("parameters", {}), ensure_ascii=False)
                    lines.append(f"{tc.get('index', '-')}. `{tc.get('name')}` `{params}`")
                lines.append("")
            lines.extend(
                ["**Model Response:**", "", "~~~~markdown", t["final_response"] or "<empty response>", "~~~~", ""]
            )
            acc_exps = [
                e
                for e in t["expectations"]
                if e.get("kind", "correctness") != "leanness" and not is_leanness_expectation(str(e.get("text") or ""))
            ]
            lean_exps = [
                e
                for e in t["expectations"]
                if e.get("kind") == "leanness" or is_leanness_expectation(str(e.get("text") or ""))
            ]
            if acc_exps:
                lines.append("**Answer Accuracy Expectations:**")
                for exp in acc_exps:
                    mark = "PASS" if exp.get("passed") else "FAIL"
                    lines.append(f"- [{mark}] {exp.get('text')} — *Evidence:* {exp.get('evidence')}")
            if lean_exps:
                lines.append("**Leanness Expectations:**")
                for exp in lean_exps:
                    mark = "PASS" if exp.get("passed") else "FAIL"
                    lines.append(f"- [{mark}] {exp.get('text')} — *Evidence:* {exp.get('evidence')}")
            fb = t.get("rubric_feedback") or {}
            if fb.get("overall") and fb["overall"] != "No suggestions; the rubric looks discriminating.":
                lines.append(f"- *Rubric feedback:* {fb['overall']}")
            lines.append("")
    lines.extend(["---", ""])
    return lines


def render_cases_markdown(title: str, cases: list[dict[str, object]]) -> str:
    lines = [f"# {title}", ""]
    for case in cases:
        lines.extend(_format_case_markdown(case))
    return "\n".join(lines)


HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BMad Help Eval Review Report</title>
<style>
  :root {
    --bg: #0f1419; --panel: #171f27; --card: #1d2732; --border: #2c3948;
    --text: #e6edf3; --muted: #93a4b8; --accent: #58a6ff;
    --pass-bg: #143625; --pass-fg: #56d364; --fail-bg: #3d181c; --fail-fg: #ff7b72;
    --warn-bg: #3b2d12; --warn-fg: #e3b341;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }
  header { padding: 20px 28px; border-bottom: 1px solid var(--border); background: var(--panel); }
  h1 { margin: 0 0 6px; font-size: 22px; }
  .sub { color: var(--muted); font-size: 13px; }
  main { max-width: 1320px; margin: 0 auto; padding: 20px 28px 60px; }
  table { width: 100%; border-collapse: collapse; margin: 12px 0 24px; background: var(--panel); border: 1px solid var(--border); font-size: 13px; }
  th, td { padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }
  th { background: var(--card); color: var(--muted); font-weight: 600; }
  .controls { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; padding: 14px; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 18px; position: sticky; top: 8px; z-index: 10; }
  select, input[type="search"], button.ctrl-btn { background: var(--card); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 10px; font-size: 13px; }
  button.ctrl-btn { cursor: pointer; }
  button.ctrl-btn:hover { border-color: var(--accent); }
  input[type="search"] { min-width: 240px; flex: 1; }
  .pill { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; }
  .pill.pass { background: var(--pass-bg); color: var(--pass-fg); }
  .pill.fail { background: var(--fail-bg); color: var(--fail-fg); }
  .pill.warn { background: var(--warn-bg); color: var(--warn-fg); }
  .lean-note { font-size: 10.5px; color: var(--warn-fg); margin-left: 3px; }
  details.case { background: var(--panel); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 12px; }
  details.case[open] { border-color: var(--accent); }
  summary.case-hdr { padding: 12px 16px; cursor: pointer; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; list-style: none; }
  summary.case-hdr::-webkit-details-marker { display: none; }
  .cid { font-family: ui-monospace, monospace; font-weight: 600; color: var(--accent); }
  .suite-tag { font-size: 11px; color: var(--muted); background: var(--card); padding: 2px 7px; border-radius: 4px; }
  .q-preview { color: var(--text); font-size: 13px; flex: 1; min-width: 240px; }
  .case-body { padding: 0 16px 16px; border-top: 1px solid var(--border); }
  .meta-box { background: var(--card); border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px; margin: 12px 0; font-size: 13px; }
  .trial-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(480px, 1fr)); gap: 14px; margin-top: 12px; }
  .trial { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 12px; }
  .trial.acc-fail-card { border-color: #6b2b31; }
  .trial.selected-model { box-shadow: 0 0 0 1px var(--accent); }
  .trial-hdr { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; border-bottom: 1px solid var(--border); padding-bottom: 6px; }
  pre.resp { white-space: pre-wrap; word-break: break-word; background: #0b0f14; border: 1px solid var(--border); border-radius: 6px; padding: 10px; max-height: 460px; overflow-y: auto; font-size: 12px; font-family: ui-monospace, monospace; }
  .exp-section-title { margin: 10px 0 4px; font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }
  .exp-list { margin: 4px 0 0; padding-left: 0; list-style: none; font-size: 12.5px; }
  .exp-list li { margin-bottom: 6px; padding: 6px 8px; border-radius: 5px; background: #121921; }
  .exp-list li.exp-fail { border-left: 3px solid var(--fail-fg); }
  .count-info { font-size: 13px; color: var(--muted); }
</style>
</head>
<body>
<header>
  <h1>BMad Help Eval Review Report</h1>
  <div class="sub">Answer accuracy failures are ranked first by failing trial count; leanness-only verbosity issues are separated below.</div>
</header>
<main>
  <div id="scoreboard"></div>
  <div class="controls">
    <label>Status:
      <select id="statusFilter">
        <option value="acc-fail" selected>Accuracy Failed</option>
        <option value="acc-diff">Accuracy Disagreements</option>
        <option value="lean-only">Leanness Only (Accurate Answer)</option>
        <option value="fail">All Failed / Flaky</option>
        <option value="all">All cases</option>
        <option value="pass">100% Pass (Accurate + Lean)</option>
      </select>
    </label>
    <label>Model:
      <select id="modelFilter"><option value="all">All models</option></select>
    </label>
    <label>Suite:
      <select id="suiteFilter"><option value="all">All suites</option></select>
    </label>
    <input id="searchBox" type="search" placeholder="Search case ID, question, response, or judge evidence...">
    <button type="button" class="ctrl-btn" id="toggleAllBtn">Expand All</button>
    <span class="count-info" id="shownCount"></span>
  </div>
  <div id="casesContainer"></div>
</main>
<script id="eval-data" type="application/json">__EVAL_JSON__</script>
<script>
const DATA = JSON.parse(document.getElementById("eval-data").textContent);
const esc = (s) => String(s ?? "").replace(/[&<>\"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;","'":"&#39;"}[c]));
const pct = (v) => (Number(v || 0) * 100).toFixed(1) + "%";

function renderScoreboard() {
  const models = DATA.summary.models || {};
  let html = "<h2>Scoreboard</h2><table><thead><tr><th>Model</th><th>Runs</th><th>Full Pass %</th><th>Correctness %</th><th>Leanness %</th><th>Median ms</th><th>Median tokens</th></tr></thead><tbody>";
  for (const [label, d] of Object.entries(models)) {
    const o = d.overall;
    html += `<tr><td><strong>${esc(label)}</strong></td><td>${o.runs}</td><td>${pct(o.run_pass_rate)}</td><td>${pct(o.correct_pass_rate)}</td><td>${pct(o.lean_pass_rate)}</td><td>${o.median_duration_ms ?? "-"}</td><td>${o.median_tokens ?? "-"}</td></tr>`;
  }
  html += "</tbody></table><table><thead><tr><th>Model</th><th>Suite</th><th>Runs</th><th>Full Pass %</th><th>Correctness %</th><th>Leanness %</th></tr></thead><tbody>";
  for (const [label, d] of Object.entries(models)) {
    for (const [sid, s] of Object.entries(d.suites || {})) {
      html += `<tr><td>${esc(label)}</td><td><code>${esc(sid)}</code></td><td>${s.runs}</td><td>${pct(s.run_pass_rate)}</td><td>${pct(s.correct_pass_rate)}</td><td>${pct(s.lean_pass_rate)}</td></tr>`;
    }
  }
  html += "</tbody></table>";
  document.getElementById("scoreboard").innerHTML = html;
}

function caseMatchesStatus(c, st, mo) {
  const trials = mo === "all"
    ? Object.values(c.models || {}).flat()
    : ((c.models || {})[mo] || []);
  if (!trials.length) return false;
  const hasCorrectFail = trials.some((t) => !(t.correct_passed ?? t.passed));
  const hasAnyFail = trials.some((t) => !t.passed);
  const hasLeanOnlyFail = !hasCorrectFail && trials.some((t) => !(t.lean_passed ?? true));
  const hasCorrectDiff = new Set(trials.map((t) => !!(t.correct_passed ?? t.passed))).size > 1;
  if (st === "acc-fail") return hasCorrectFail;
  if (st === "acc-diff") return hasCorrectDiff;
  if (st === "lean-only") return hasLeanOnlyFail;
  if (st === "fail") return hasAnyFail;
  if (st === "pass") return !hasAnyFail;
  return true;
}

function updateFilterCounts() {
  const mo = document.getElementById("modelFilter").value;
  const su = document.getElementById("suiteFilter").value;
  const q = document.getElementById("searchBox").value.trim().toLowerCase();
  const baseCases = DATA.cases.filter((c) => {
    if (su !== "all" && c.suite !== su) return false;
    if (mo !== "all" && !((c.models || {})[mo] || []).length) return false;
    if (q && !JSON.stringify(c).toLowerCase().includes(q)) return false;
    return true;
  });
  const labels = {
    "acc-fail": "Accuracy Failed",
    "acc-diff": "Accuracy Disagreements",
    "lean-only": "Leanness Only (Accurate Answer)",
    "fail": "All Failed / Flaky",
    "all": "All cases",
    "pass": "100% Pass (Accurate + Lean)",
  };
  for (const opt of document.getElementById("statusFilter").options) {
    const cnt = baseCases.filter((c) => caseMatchesStatus(c, opt.value, mo)).length;
    opt.textContent = `${labels[opt.value] || opt.value} (${cnt})`;
  }
}

function initFilters() {
  const mf = document.getElementById("modelFilter");
  for (const m of Object.keys(DATA.summary.models || {})) {
    const opt = document.createElement("option");
    opt.value = m;
    opt.textContent = m;
    mf.appendChild(opt);
  }
  const sf = document.getElementById("suiteFilter");
  for (const sid of DATA.summary.suites || []) {
    const opt = document.createElement("option");
    opt.value = sid;
    opt.textContent = sid;
    sf.appendChild(opt);
  }
  ["statusFilter", "modelFilter", "suiteFilter"].forEach((id) => document.getElementById(id).addEventListener("change", renderCases));
  document.getElementById("searchBox").addEventListener("input", renderCases);
  document.getElementById("toggleAllBtn").addEventListener("click", () => {
    const details = [...document.querySelectorAll("#casesContainer details.case")];
    const anyClosed = details.some((d) => !d.open);
    details.forEach((d) => { d.open = anyClosed; });
    syncToggleLabel();
  });
}

function syncToggleLabel() {
  const details = [...document.querySelectorAll("#casesContainer details.case")];
  const anyClosed = details.some((d) => !d.open);
  document.getElementById("toggleAllBtn").textContent = anyClosed ? "Expand All" : "Collapse All";
}

function renderExpItems(exps, emptyMsg) {
  if (!exps.length) return `<div style="font-size:12px;color:var(--muted)">${esc(emptyMsg)}</div>`;
  const sorted = [...exps].sort((a, b) => Number(!!a.passed) - Number(!!b.passed));
  return `<ul class="exp-list">${sorted.map((e) => {
    const ec = e.passed ? "pass" : "fail";
    const liCls = e.passed ? "" : ' class="exp-fail"';
    return `<li${liCls}><span class="pill ${ec}">${e.passed ? "PASS" : "FAIL"}</span> ${esc(e.text)}<br><span style="color:var(--muted)">Evidence: ${esc(e.evidence)}</span></li>`;
  }).join("")}</ul>`;
}

function renderCases() {
  const st = document.getElementById("statusFilter").value;
  const mo = document.getElementById("modelFilter").value;
  const su = document.getElementById("suiteFilter").value;
  const q = document.getElementById("searchBox").value.trim().toLowerCase();
  updateFilterCounts();
  const cases = DATA.cases.filter((c) => {
    if (!caseMatchesStatus(c, st, mo)) return false;
    if (su !== "all" && c.suite !== su) return false;
    if (q && !JSON.stringify(c).toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById("shownCount").textContent = `Showing ${cases.length} of ${DATA.cases.length} cases`;
  const container = document.getElementById("casesContainer");
  container.innerHTML = cases.map((c, idx) => {
    const badges = Object.entries(c.models).map(([m, trials]) => {
      const accWins = trials.filter((t) => t.correct_passed ?? t.passed).length;
      const leanWins = trials.filter((t) => t.lean_passed ?? true).length;
      const cls = accWins === trials.length ? "pass" : (accWins > 0 ? "warn" : "fail");
      const leanNote = leanWins < trials.length ? `<span class="lean-note">(lean ${leanWins}/${trials.length})</span>` : "";
      return `<span class="pill ${cls}">${esc(m)}: ${accWins}/${trials.length}</span>${leanNote}`;
    }).join(" ");
    const openAttr = (c.any_correct_failed && idx < 10) ? " open" : "";
    const rubricHtml = (c.rubric || []).map((r) => `<li>${esc(r)}</li>`).join("");
    const orderedModels = mo === "all"
      ? Object.entries(c.models)
      : [...Object.entries(c.models).filter(([m]) => m === mo), ...Object.entries(c.models).filter(([m]) => m !== mo)];
    const trialsHtml = orderedModels.flatMap(([m, trials]) => trials.map((t) => {
      const accOk = !!(t.correct_passed ?? t.passed);
      const leanOk = !!(t.lean_passed ?? true);
      const cardCls = `trial${accOk ? "" : " acc-fail-card"}${mo !== "all" && m === mo ? " selected-model" : ""}`;
      const tcHtml = (t.tool_calls || []).map((tc) => `<li><code>${esc(tc.name)}</code> ${esc(JSON.stringify(tc.parameters))}</li>`).join("");
      const exps = t.expectations || [];
      const accExps = exps.filter((e) => (e.kind || "correctness") !== "leanness");
      const leanExps = exps.filter((e) => e.kind === "leanness");
      const fb = (t.rubric_feedback || {}).overall;
      const fbHtml = fb && fb !== "No suggestions; the rubric looks discriminating." ? `<div style="margin-top:8px;font-size:12px;color:var(--warn-fg)">Rubric feedback: ${esc(fb)}</div>` : "";
      return `<div class="${cardCls}">
        <div class="trial-hdr">
          <div><strong>${esc(m)}</strong> <code>${esc(t.run)}</code></div>
          <div>
            <span class="pill ${t.not_applicable ? "warn" : (accOk ? "pass" : "fail")}">${t.not_applicable ? "NOT APPLICABLE" : (accOk ? "ACCURATE" : "INCORRECT")}</span>
            <span class="pill ${leanOk ? "pass" : "warn"}">${leanOk ? "LEAN" : "VERBOSE"}</span>
          </div>
        </div>
        <div class="sub">Judge: <code>${esc(t.judge_model || "-")}</code> | ${t.duration_ms ?? "-"} ms | ${t.tokens ?? "-"} tok</div>
        ${tcHtml ? `<details style="margin-top:8px"><summary style="cursor:pointer;font-size:12px;color:var(--muted)">Tool calls (${t.tool_calls.length})</summary><ol style="font-size:12px">${tcHtml}</ol></details>` : ""}
        <pre class="resp">${esc(t.final_response || "<empty>")}</pre>
        <div class="exp-section-title">Answer Accuracy</div>
        ${renderExpItems(accExps, "No accuracy expectations.")}
        ${leanExps.length ? `<details style="margin-top:8px"${leanOk ? "" : " open"}><summary class="exp-section-title" style="cursor:pointer">Leanness Checks (${leanExps.filter((e) => e.passed).length}/${leanExps.length})</summary>${renderExpItems(leanExps, "")}</details>` : ""}
        ${fbHtml}
      </div>`;
    })).join("");
    return `<details class="case"${openAttr}>
      <summary class="case-hdr">
        <span class="suite-tag">${esc(c.suite)}</span>
        <span class="cid">${esc(c.case_id)}</span>
        <span class="q-preview">${esc(c.question)}</span>
        <span>${badges}</span>
      </summary>
      <div class="case-body">
        <div class="meta-box">
          <div><strong>Question:</strong> ${esc(c.question)}</div>
          ${c.state_prefix ? `<div style="margin-top:6px"><strong>Workspace Prefix:</strong><pre class="resp">${esc(c.state_prefix)}</pre></div>` : ""}
          ${c.staged_skills && c.staged_skills.length ? `<div style="margin-top:6px"><strong>Staged Skills:</strong> ${c.staged_skills.map((s) => `<code>${esc(s)}</code>`).join(", ")}</div>` : ""}
          <div style="margin-top:6px"><strong>Rubric:</strong><ul>${rubricHtml}</ul></div>
        </div>
        <div class="trial-grid">${trialsHtml}</div>
      </div>
    </details>`;
  }).join("");
  syncToggleLabel();
}

renderScoreboard();
initFilters();
renderCases();
</script>
</body>
</html>
"""


def write_review_reports(
    summary: dict[str, object],
    cases: list[dict[str, object]],
    report_dir: Path,
) -> list[Path]:
    """Write `scoreboard.md`, `report-all.md`, per-suite `report-<suite>.md`, and `index.html`."""
    report_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    scoreboard_path = report_dir / "scoreboard.md"
    scoreboard_path.write_text(render_markdown(summary), encoding="utf-8")
    written.append(scoreboard_path)

    all_md_path = report_dir / "report-all.md"
    all_md_path.write_text(render_cases_markdown("BMad Help Eval Review — All Suites", cases), encoding="utf-8")
    written.append(all_md_path)

    by_suite: dict[str, list[dict[str, object]]] = defaultdict(list)
    for case in cases:
        by_suite[str(case["suite"])].append(case)
    for sid in summary.get("suites", []):  # type: ignore[union-attr]
        scases = by_suite.get(str(sid), [])
        if not scases:
            continue
        p = report_dir / f"report-{sid}.md"
        p.write_text(render_cases_markdown(f"BMad Help Eval Review — `{sid}`", scases), encoding="utf-8")
        written.append(p)

    payload = json.dumps({"summary": summary, "cases": cases}, ensure_ascii=False).replace("</", "<\\/")
    html_path = report_dir / "index.html"
    html_path.write_text(HTML_TEMPLATE.replace("__EVAL_JSON__", payload), encoding="utf-8")
    written.append(html_path)
    return written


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
    parser.add_argument(
        "--report-dir", type=Path, default=None, help="Directory to write HTML + Markdown review reports"
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of Markdown")
    args = parser.parse_args(argv)

    specs = [*args.run_dir, *args.dirs]
    if not specs:
        parser.error("provide at least one --run-dir or positional run directory")
    model_dirs = [_parse_run_arg(s) for s in specs]
    try:
        summary = summarize_models(model_dirs, suites_toml=args.suites_toml)
        if args.report_dir is not None:
            cases = collect_review_cases(model_dirs, suites_toml=args.suites_toml)
            written = write_review_reports(summary, cases, args.report_dir)
            print(f"Wrote {len(written)} report files to {args.report_dir}", file=sys.stderr)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(render_markdown(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
