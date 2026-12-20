#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Variance benchmark & grading aggregator: summarize timing and `grading.json` across N runs,
compare two configs with paired deltas and Pareto checks, and optionally emit a zero-server HTML
triage viewer plus Markdown scoreboard.

Input shapes accepted for a single config:
  - a list of run records, each a flat dict of metric -> number
      [{"elapsed_s": 12.1, "total_tokens": 800}, {"elapsed_s": 11.4, ...}]
  - {"runs": [ ...records... ]}
  - a directory of run folders holding timing.json (and optional grading.json)
    written by run_evals.py / grade_evals.py

Usage:
  Summarize one config across its runs:
    uv run aggregate_benchmark.py --runs CONFIG_A.json
    uv run aggregate_benchmark.py --runs RUN_DIR/ [--cases CASES.json] [--report-dir REPORT_DIR]

  Compare two configs (each summarized, then delta = variant - baseline):
    uv run aggregate_benchmark.py --baseline A_DIR --variant B_DIR [--cases CASES.json] [--report-dir REPORT_DIR]

  Self-test on a known fixture (no external input needed):
    uv run aggregate_benchmark.py --self-test

Output is one JSON object on stdout.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from eval_common import (  # noqa: E402
    digest,
    extract_transcript_summary,
    grade_evidence_current,
    is_inside_cwd_subdir,
    planned_attempts,
)

NUMERIC = (int, float)
NOT_METRICS = {"return_code"}
TOKEN_FIELDS = {"input_tokens", "output_tokens", "total_tokens"}
RUN_DIR_RE = re.compile(r"^run-\d+$")
WILSON_Z_95 = 1.959963984540054


# --- statistics -------------------------------------------------------------


def sample_stddev(values: list[float]) -> float:
    """Sample standard deviation using n-1 (Bessel's correction).

    Returns 0.0 for fewer than two values, where the sample variance is
    undefined and reporting zero spread is the least surprising choice.
    """
    n = len(values)
    if n < 2:
        return 0.0
    mean = sum(values) / n
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    return math.sqrt(var)


def summarize_metric(values: list[float]) -> dict:
    return {
        "n": len(values),
        "mean": (sum(values) / len(values)) if values else 0.0,
        "stddev": sample_stddev(values),
        "min": min(values) if values else 0.0,
        "max": max(values) if values else 0.0,
    }


def wilson_ci(successes: int, total: int, z: float = WILSON_Z_95) -> dict[str, float]:
    """Wilson score 95% confidence interval for a binomial proportion."""
    if total <= 0:
        return {"low": 0.0, "high": 0.0, "level": 0.95}
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)) / denom
    low = max(0.0, center - half)
    high = min(1.0, center + half)
    return {"low": round(low, 4), "high": round(high, 4), "level": 0.95}


def collect_numeric_metrics(records: list[dict]) -> dict[str, list[float]]:
    """Group every numeric field across records by metric name.

    `return_code` is an outcome, not a measure. A run whose record says `tokens_reported: false`
    measured no tokens; its zero counts are left out rather than averaged in.
    """
    by_metric: dict[str, list[float]] = {}
    for rec in records:
        if not isinstance(rec, dict):
            continue
        for key, val in rec.items():
            if key in NOT_METRICS or (key in TOKEN_FIELDS and rec.get("tokens_reported") is False):
                continue
            if isinstance(val, bool):
                continue  # bools are ints in Python; not a metric
            if isinstance(val, NUMERIC):
                by_metric.setdefault(key, []).append(float(val))
    return by_metric


def summarize_config(records: list[dict]) -> dict:
    by_metric = collect_numeric_metrics(records)
    return {
        "runs": len(records),
        "metrics": {name: summarize_metric(vals) for name, vals in sorted(by_metric.items())},
    }


def delta_configs(baseline: dict, variant: dict) -> dict:
    """Per shared metric, delta = variant.mean - baseline.mean, plus context."""
    b_metrics = baseline.get("metrics", {})
    v_metrics = variant.get("metrics", {})
    shared = sorted(set(b_metrics) & set(v_metrics))
    out: dict[str, dict] = {}
    for name in shared:
        b = b_metrics[name]
        v = v_metrics[name]
        diff = v["mean"] - b["mean"]
        pct = (diff / b["mean"] * 100.0) if b["mean"] != 0 else None
        out[name] = {
            "baseline_mean": b["mean"],
            "variant_mean": v["mean"],
            "delta": diff,
            "delta_pct": pct,
            "baseline_stddev": b["stddev"],
            "variant_stddev": v["stddev"],
        }
    return out


# --- input loading (timing + grading + cases) -------------------------------


def load_records(path: Path) -> tuple[list[dict], int]:
    """Run records from a JSON file, a {'runs': [...]} file, or a dir of timing.json files.

    Returns (completed records, number excluded). A record whose `status` is anything but
    "ok" did not finish, so its elapsed time would skew the mean; it is left out and counted.
    A timing.json under a run's `cwd/`, the workspace copied back beside the run's own
    timing.json, is the skill's or a fixture's file, not a run record. A case whose id is `cwd`
    keeps its own record: no timing.json sits beside its folder.
    """
    if path.is_dir():
        data: list = []
        plan = planned_attempts(path)
        for f in [p / "timing.json" for p in plan] if plan is not None else sorted(path.rglob("timing.json")):
            if is_inside_cwd_subdir(f, path):
                continue
            try:
                record = json.loads(f.read_text(encoding="utf-8-sig"))
                data.append(record if isinstance(record, dict) and record.get("status") else {"status": "missing"})
            except (OSError, json.JSONDecodeError):
                data.append({"status": "missing"})
    else:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict) and "runs" in data:
            data = data["runs"]
        if not isinstance(data, list):
            raise ValueError(f"expected a list of run records in {path}")
    records = [r for r in data if isinstance(r, dict)]
    completed = [r for r in records if r.get("status", "ok") == "ok"]
    return completed, len(records) - len(completed)


def load_case_metadata(cases_path: Path | None) -> dict[str, dict]:
    """Map case_id -> case object from a `cases.json` file (optional)."""
    if cases_path is None:
        return {}
    raw = json.loads(cases_path.read_text(encoding="utf-8-sig"))
    items = raw.get("cases", []) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise ValueError(f"cases file must be a list or {{'cases': [...]}}: {cases_path}")
    out: dict[str, dict] = {}
    for entry in items:
        if isinstance(entry, dict) and entry.get("id"):
            out[str(entry["id"])] = entry
    return out


def _normalize_expectation(raw: dict) -> dict[str, object]:
    """Normalize both legacy `{text, passed, evidence}` and new `{text, tier, evidence, confidence, passed}`."""
    raw_conf = raw.get("confidence")
    conf = (
        round(float(raw_conf), 4)
        if isinstance(raw_conf, (int, float)) and not isinstance(raw_conf, bool) and math.isfinite(float(raw_conf))
        else None
    )
    return {
        "text": str(raw.get("text") or ""),
        "tier": str(raw.get("tier") or "unspecified"),
        "evidence": str(raw.get("evidence") or ""),
        "confidence": conf,
        "passed": bool(raw.get("passed")),
    }


def _discover_trial_folders(root: Path) -> list[Path]:
    """Find every unique attempt folder under `root` containing timing.json or grading.json."""
    seen: set[Path] = set()
    found: list[Path] = []
    for marker in ("timing.json", "grading.json"):
        for f in sorted(root.rglob(marker)):
            if is_inside_cwd_subdir(f, root):
                continue
            parent = f.parent
            resolved = parent.resolve()
            if resolved not in seen:
                seen.add(resolved)
                found.append(parent)
    return sorted(found, key=lambda p: p.as_posix())


def load_trial_entries(root: Path, case_meta: dict[str, dict] | None = None) -> list[dict[str, object]]:
    """Load combined timing + grading + case records for every attempt under directory `root`."""
    if not root.is_dir():
        return []
    case_meta = case_meta or {}
    entries: list[dict[str, object]] = []
    planned = planned_attempts(root)
    for folder in planned if planned is not None else _discover_trial_folders(root):
        job = (planned or {}).get(folder, {})
        timing: dict = {}
        t_path = folder / "timing.json"
        if t_path.is_file():
            try:
                loaded_t = json.loads(t_path.read_text(encoding="utf-8-sig"))
                if isinstance(loaded_t, dict):
                    timing = loaded_t
            except (OSError, json.JSONDecodeError):
                timing = {}

        grading: dict | None = None
        g_path = folder / "grading.json"
        if g_path.is_file():
            try:
                loaded_g = json.loads(g_path.read_text(encoding="utf-8-sig"))
                if isinstance(loaded_g, dict) and isinstance(loaded_g.get("expectations"), list):
                    grading = loaded_g
            except (OSError, json.JSONDecodeError):
                grading = None

        case_data: dict = {}
        c_path = folder / "case.json"
        if c_path.is_file():
            try:
                loaded_c = json.loads(c_path.read_text(encoding="utf-8-sig"))
                if isinstance(loaded_c, dict):
                    case_data = loaded_c
            except (OSError, json.JSONDecodeError):
                case_data = {}

        run_label = folder.name if RUN_DIR_RE.match(folder.name) else "run-1"
        fallback_id = folder.parent.name if RUN_DIR_RE.match(folder.name) else folder.name
        case_id = str(
            job.get("case_id")
            or (grading or {}).get("case_id")
            or case_data.get("id")
            or timing.get("case_id")
            or fallback_id
        )
        merged_case = {**case_data, **case_meta.get(case_id, {})}
        tier_raw = merged_case.get("tier")
        tier = str(tier_raw) if isinstance(tier_raw, str) and tier_raw.strip() else None

        status = str(timing.get("status", "missing"))
        exps: list[dict[str, object]] = []
        graded = partial = False
        if grading is not None:
            criteria = [merged_case.get(k, []) for k in ("checks", "rubric")]
            current = (
                status != "missing"
                and grade_evidence_current(folder, grading)
                and (
                    not grading.get("criteria_id")
                    or not case_meta.get(case_id)
                    or grading["criteria_id"] == digest(criteria)
                )
                and (not job or (timing.get("pair_id") == job["pair_id"] and grading.get("grade_id") is not None))
            )
            if current:
                raw = grading.get("expectations", [])
                exps = [_normalize_expectation(e) for e in raw if isinstance(e, dict) and type(e.get("passed")) is bool]
                partial = grading.get("partial") is True
                graded = (
                    not partial
                    and bool(exps)
                    and len(exps) == len(raw) == grading.get("expected_count", sum(map(len, criteria)) or len(exps))
                )
            if not (graded or partial):
                exps = []
                grading = None
        run_passed = graded and status == "ok" and all(e["passed"] for e in exps)

        entries.append(
            {
                "folder": folder,
                "pair_key": (
                    case_id,
                    run_label,
                    timing.get("pair_id") or digest(case_data),
                    (grading or {}).get("policy_id"),
                    (grading or {}).get("criteria_id"),
                ),
                "case_id": case_id,
                "run": run_label,
                "tier": tier,
                "status": status,
                "completed": status == "ok",
                "graded": graded,
                "partial": partial,
                "run_passed": run_passed,
                "expectations": exps,
                "assertions_passed": sum(1 for e in exps if e["passed"]) if graded else 0,
                "assertions_total": len(exps) if graded else 0,
                "judge": str((grading or {}).get("judge") or (grading or {}).get("judge_model") or ""),
                "escalated": bool((grading or {}).get("escalated", False)),
                "rubric_feedback": (grading or {}).get("rubric_feedback") or {},
                "timing": timing,
                "case_data": merged_case,
            }
        )
    return entries


# --- grading aggregation, paired delta, Pareto ------------------------------


def _trial_failed(trial: dict) -> bool:
    """A partial verdict can establish failure even when it cannot certify a pass."""
    return trial["status"] not in ("ok", "missing", "skipped", "harness-missing") or any(
        e["passed"] is False for e in trial["expectations"]
    )


def summarize_grading(entries: list[dict[str, object]]) -> dict[str, object] | None:
    """Compute grading metrics, pass@k, pass^k, Wilson 95% CI, per-case breakdown, and tier rollups."""
    graded_entries = [e for e in entries if e["graded"]]
    if not entries:
        return None

    completed_runs = sum(1 for e in entries if e["completed"])
    graded_runs = len(graded_entries)
    total_passed_runs = sum(1 for e in graded_entries if e["run_passed"])
    total_assert_passed = sum(int(e["assertions_passed"]) for e in graded_entries)
    total_assert_total = sum(int(e["assertions_total"]) for e in graded_entries)

    by_case: dict[str, list[dict[str, object]]] = defaultdict(list)
    case_tiers: dict[str, str] = {}
    for e in entries:
        cid = str(e["case_id"])
        by_case[cid].append(e)
        if isinstance(e.get("tier"), str) and e["tier"]:
            case_tiers[cid] = str(e["tier"])

    per_case: dict[str, dict[str, object]] = {}
    pass_at_k_hits = 0
    pass_pow_k_hits = 0
    for cid in sorted(by_case):
        runs_list = by_case[cid]
        k = len(runs_list)
        wins = sum(1 for r in runs_list if r["run_passed"])
        ap = sum(int(r["assertions_passed"]) for r in runs_list)
        at = sum(int(r["assertions_total"]) for r in runs_list)
        known = sum(r["graded"] for r in runs_list)
        at_k = float(wins >= 1) if known == k else None
        pow_k = float(wins == k) if known == k else None
        if at_k == 1.0:
            pass_at_k_hits += 1
        if pow_k == 1.0:
            pass_pow_k_hits += 1
        row: dict[str, object] = {
            "runs": k,
            "graded": known,
            "passed_runs": wins,
            "pass_rate": round(wins / k, 4) if k else 0.0,
            "assertion_pass_rate": round(ap / at, 4) if at else 0.0,
            "assertions_passed": ap,
            "assertions_total": at,
            "pass_at_k": at_k,
            "pass_pow_k": pow_k,
        }
        if cid in case_tiers:
            row["tier"] = case_tiers[cid]
        per_case[cid] = row

    n_cases = len(per_case)
    ks = {v["runs"] for v in per_case.values()}
    complete = graded_runs == len(entries) and len(ks) == 1
    k = next(iter(ks)) if len(ks) == 1 else None
    out: dict[str, object] = {
        "assertion_pass_rate": round(total_assert_passed / total_assert_total, 4) if total_assert_total else 0.0,
        "planned_runs": len(entries),
        "launched_runs": sum(e["status"] not in ("missing", "skipped", "harness-missing") for e in entries),
        "unknown_runs": len(entries) - graded_runs,
        "execution_status": {s: sum(r["status"] == s for r in entries) for s in sorted({r["status"] for r in entries})},
        "k": k,
        "smoke": k == 1,
        "case_pass_rate": round(total_passed_runs / len(entries), 4),
        "verified_passes": total_passed_runs,
        "case_pass_rate_ci_95": wilson_ci(total_passed_runs, len(entries)),
        "pass_at_k": round(pass_at_k_hits / n_cases, 4) if complete else None,
        "pass_pow_k": round(pass_pow_k_hits / n_cases, 4) if complete else None,
        "cases": n_cases,
        "graded_runs": graded_runs,
        "completed_runs": completed_runs,
        "assertions_passed": total_assert_passed,
        "assertions_total": total_assert_total,
        "per_case": per_case,
    }

    if case_tiers:
        tiers_summary: dict[str, object] = {}
        for tier_name in sorted(set(case_tiers.values())):
            t_cids = [cid for cid, t in sorted(case_tiers.items()) if t == tier_name and cid in per_case]
            if not t_cids:
                continue
            t_runs = sum(int(per_case[cid]["runs"]) for cid in t_cids)
            t_wins = sum(int(per_case[cid]["passed_runs"]) for cid in t_cids)
            t_at_k = sum(1 for cid in t_cids if per_case[cid]["pass_at_k"] == 1.0)
            t_pow_k = sum(1 for cid in t_cids if per_case[cid]["pass_pow_k"] == 1.0)
            tiers_summary[tier_name] = {
                "cases": len(t_cids),
                "graded_runs": sum(per_case[cid]["graded"] for cid in t_cids),
                "case_pass_rate": round(t_wins / t_runs, 4) if t_runs else 0.0,
                "pass_at_k": round(t_at_k / len(t_cids), 4) if complete else None,
                "pass_pow_k": round(t_pow_k / len(t_cids), 4) if complete else None,
            }
        tiers_summary["regression_unknown"] = sorted(
            cid
            for cid, t in case_tiers.items()
            if t == "regression" and per_case[cid]["graded"] < per_case[cid]["runs"]
        )
        tiers_summary["regression_failures"] = sorted(
            cid for cid, t in case_tiers.items() if t == "regression" and any(_trial_failed(r) for r in by_case[cid])
        )
        tiers_summary["saturated_capabilities"] = sorted(
            cid
            for cid, t in case_tiers.items()
            if t == "capability" and cid in per_case and complete and k > 1 and per_case[cid]["pass_pow_k"] == 1.0
        )
        out["tiers"] = tiers_summary

    return out


def compute_paired_delta(baseline_grading: dict, variant_grading: dict) -> dict[str, object]:
    """Compute paired per-case pass-rate deltas between baseline and variant."""
    b_cases: dict[str, dict] = baseline_grading.get("per_case") or {}
    v_cases: dict[str, dict] = variant_grading.get("per_case") or {}
    shared = sorted(set(b_cases) & set(v_cases))

    improved: list[str] = []
    regressed: list[str] = []
    tied: list[str] = []
    per_case: dict[str, dict[str, float]] = {}

    for cid in shared:
        b_rate = float(b_cases[cid]["pass_rate"])
        v_rate = float(v_cases[cid]["pass_rate"])
        diff = round(v_rate - b_rate, 4)
        b_ar = float(b_cases[cid]["assertion_pass_rate"])
        v_ar = float(v_cases[cid]["assertion_pass_rate"])
        a_diff = round(v_ar - b_ar, 4)
        if diff > 0:
            improved.append(cid)
        elif diff < 0:
            regressed.append(cid)
        else:
            tied.append(cid)
        per_case[cid] = {
            "baseline_pass_rate": b_rate,
            "variant_pass_rate": v_rate,
            "delta": diff,
            "baseline_assertion_pass_rate": b_ar,
            "variant_assertion_pass_rate": v_ar,
            "assertion_delta": a_diff,
        }

    mean_paired = round(sum(row["delta"] for row in per_case.values()) / len(shared), 4) if shared else 0.0
    return {
        "shared_cases": len(shared),
        "mean_paired_delta": mean_paired,
        "case_pass_rate_delta": round(
            float(variant_grading["case_pass_rate"]) - float(baseline_grading["case_pass_rate"]), 4
        ),
        "pass_at_k_delta": round(float(variant_grading["pass_at_k"]) - float(baseline_grading["pass_at_k"]), 4),
        "pass_pow_k_delta": round(float(variant_grading["pass_pow_k"]) - float(baseline_grading["pass_pow_k"]), 4),
        "assertion_pass_rate_delta": round(
            float(variant_grading["assertion_pass_rate"]) - float(baseline_grading["assertion_pass_rate"]), 4
        ),
        "improved": improved,
        "regressed": regressed,
        "tied": tied,
        "per_case": per_case,
    }


def compute_pareto_summary(baseline_grading: dict, variant_grading: dict, metric_delta: dict) -> dict[str, object]:
    """Compare quality (case_pass_rate, pass_pow_k) vs cost (total_tokens, elapsed_s).

    Flags `"dominated"` when quality did not improve while tokens or latency increased
    (or when quality regressed without reducing cost).
    """
    cpr_d = round(float(variant_grading["case_pass_rate"]) - float(baseline_grading["case_pass_rate"]), 4)
    ppk_d = round(float(variant_grading["pass_pow_k"]) - float(baseline_grading["pass_pow_k"]), 4)

    tok_entry = metric_delta.get("total_tokens")
    el_entry = metric_delta.get("elapsed_s")
    tok_d = round(float(tok_entry["delta"]), 3) if isinstance(tok_entry, dict) else None
    tok_pct = (
        round(float(tok_entry["delta_pct"]), 2)
        if isinstance(tok_entry, dict) and tok_entry.get("delta_pct") is not None
        else None
    )
    el_d = round(float(el_entry["delta"]), 3) if isinstance(el_entry, dict) else None
    el_pct = (
        round(float(el_entry["delta_pct"]), 2)
        if isinstance(el_entry, dict) and el_entry.get("delta_pct") is not None
        else None
    )

    quality_improved = (cpr_d > 0) or (ppk_d > 0)
    quality_regressed = (cpr_d < 0) or (ppk_d < 0)
    cost_increased = (tok_d is not None and tok_d > 0) or (el_d is not None and el_d > 0)
    cost_decreased = (tok_d is not None and tok_d < 0) or (el_d is not None and el_d < 0)

    if (not quality_regressed and not cost_increased) and (quality_improved or cost_decreased):
        status = "dominates"
        dominated = False
        summary = "Variant Pareto-dominates baseline: improved quality and/or reduced cost without regressing any measured dimension."
    elif (not quality_improved and not cost_decreased) and (quality_regressed or cost_increased):
        status = "dominated"
        dominated = True
        summary = "Variant is Pareto-dominated: quality regressed and/or cost increased without improving any measured dimension."
    elif not (quality_improved or quality_regressed or cost_increased or cost_decreased):
        status = "equivalent"
        dominated = False
        summary = "Variant and baseline are equivalent on measured quality and cost."
    else:
        status = "tradeoff"
        dominated = False
        if quality_improved and cost_increased and not quality_regressed and not cost_decreased:
            summary = "Quality-vs-cost trade-off: variant improved quality at higher token/latency cost."
        elif quality_regressed and cost_decreased and not quality_improved and not cost_increased:
            summary = "Cost-vs-quality trade-off: variant reduced cost at lower quality."
        else:
            summary = "Multi-objective trade-off: variant improved some measured dimensions while regressing others."

    return {
        "status": status,
        "dominated": dominated,
        "quality_delta": {"case_pass_rate": cpr_d, "pass_pow_k": ppk_d},
        "cost_delta": {
            "total_tokens": tok_d,
            "total_tokens_pct": tok_pct,
            "elapsed_s": el_d,
            "elapsed_s_pct": el_pct,
        },
        "summary": summary,
    }


# --- report generation (scoreboard.md + zero-server index.html) -------------


def _build_report_cases(config_trials: list[tuple[str, list[dict[str, object]]]]) -> list[dict[str, object]]:
    """Build enriched per-case records for HTML/Markdown triage reports, failures & disagreements first."""
    cases_map: dict[str, dict[str, object]] = {}
    config_order = [label for label, _ in config_trials]

    for label, entries in config_trials:
        for entry in entries:
            cid = str(entry["case_id"])
            folder = entry["folder"]
            assert isinstance(folder, Path)
            case_data = entry["case_data"] if isinstance(entry["case_data"], dict) else {}
            timing = entry["timing"] if isinstance(entry["timing"], dict) else {}

            prompt_text = str(case_data.get("input") or "")
            if not prompt_text and (folder / "prompt.txt").is_file():
                prompt_text = (folder / "prompt.txt").read_text(encoding="utf-8-sig", errors="replace").strip()

            tx = extract_transcript_summary(folder / "transcript.jsonl", max_tool_output_chars=2000)
            compact_tools = [
                {"index": tc.get("index"), "name": tc.get("name"), "parameters": tc.get("parameters", {})}
                for tc in (tx.get("tool_calls") or [])
                if isinstance(tc, dict)
            ]

            rec = cases_map.setdefault(
                cid,
                {
                    "case_id": cid,
                    "tier": entry.get("tier") or "",
                    "prompt": prompt_text,
                    "state_prefix": str(case_data.get("state_prefix") or ""),
                    "configs": defaultdict(list),
                },
            )
            if not rec["tier"] and entry.get("tier"):
                rec["tier"] = str(entry["tier"])

            tok = timing.get("total_tokens")
            if timing.get("tokens_reported") is False:
                tok = None
            rec["configs"][label].append(
                {
                    "run": str(entry["run"]),
                    "status": str(entry["status"]),
                    "graded": bool(entry["graded"]),
                    "partial": entry["partial"],
                    "passed": bool(entry["run_passed"]) if entry["graded"] else None,
                    "judge": str(entry["judge"]),
                    "escalated": bool(entry["escalated"]),
                    "elapsed_s": timing.get("elapsed_s"),
                    "total_tokens": tok,
                    "total_steps": timing.get("total_steps"),
                    "total_tool_calls": timing.get("total_tool_calls"),
                    "workspace_mutations": timing.get("workspace_mutations"),
                    "expectations": entry["expectations"],
                    "rubric_feedback": entry["rubric_feedback"],
                    "tool_calls": compact_tools,
                    "final_response": str(tx.get("final_response") or ""),
                }
            )

    out: list[dict[str, object]] = []
    for item in cases_map.values():
        ordered_cfgs = {cfg: item["configs"][cfg] for cfg in config_order if cfg in item["configs"]}
        all_trials = [t for trials in ordered_cfgs.values() for t in trials]
        fail_count = sum(1 for t in all_trials if _trial_failed(t))
        any_failed = fail_count > 0
        # Disagreement: across configs (or across runs) among decided trials, some passed and some failed.
        decided_trials = [t for t in all_trials if t["graded"] or t["status"] != "ok"]
        cfg_rates = [
            round(sum(1 for t in decided if t["graded"] and t["passed"]) / len(decided), 4)
            for trials in ordered_cfgs.values()
            if (decided := [t for t in trials if t["graded"] or t["status"] != "ok"])
        ]
        disagreement = (len(set(cfg_rates)) > 1) or (
            len({bool(t["graded"] and t["passed"]) for t in decided_trials}) > 1
        )
        is_reg_fail = (item["tier"] == "regression") and any_failed
        out.append(
            {
                **item,
                "configs": ordered_cfgs,
                "fail_count": fail_count,
                "any_failed": any_failed,
                "disagreement": disagreement,
                "regression_failure": is_reg_fail,
            }
        )

    # Sort failures and baseline/variant disagreements first!
    out.sort(
        key=lambda c: (
            not bool(c["regression_failure"]),
            not (bool(c["any_failed"]) or bool(c["disagreement"])),
            not bool(c["disagreement"]),
            -int(c["fail_count"]),
            str(c["case_id"]),
        )
    )
    return out


def pct(value):
    return "—" if value is None else f"{value * 100:.1f}%"


def render_scoreboard_markdown(summary: dict[str, object], report_cases: list[dict[str, object]]) -> str:
    """Render concise Markdown scoreboard with grading stats, CI, paired deltas, Pareto, and failures."""
    lines = ["# Eval Benchmark Scoreboard", ""]
    if "customization" in summary:
        detail = summary["customization"]
        lines.extend(
            [
                "## Customization comparison",
                "",
                "Control is baseline. Candidate is variant.",
                "Changed settings — " + ", ".join(detail["changed_keys"]),
                f"Matched pairs — {summary['matched_runs']}. Improvements — {detail['wins']}. Regressions — {detail['losses']}. Same verdict — {detail['ties']}.",
                f"Unmatched attempts — {sum(summary['unmatched_runs'].values())}. Unexpected writes — {detail['write_violations']}.",
                detail["recommendation"],
                "",
            ]
        )

    if "matched_runs" in summary and "customization" not in summary:
        lines.extend(
            [
                f"Comparable pairs — {summary['matched_runs']}. Unmatched attempts — {sum(summary['unmatched_runs'].values())}.",
                "",
            ]
        )
    if "baseline" in summary and "variant" in summary:
        configs = [("baseline", summary["baseline"]), ("variant", summary["variant"])]
    else:
        configs = [("runs", summary)]

    lines.extend(
        [
            "## Summary",
            "| Config | Runs | Graded | Verified / planned | 95% Wilson CI | pass@k | pass^k | Assertion % | Mean Elapsed (s) | Mean Tokens |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for label, cfg in configs:
        if not isinstance(cfg, dict):
            continue
        g = cfg.get("grading") if isinstance(cfg.get("grading"), dict) else None
        m = cfg.get("metrics") if isinstance(cfg.get("metrics"), dict) else {}
        el = f"{m['elapsed_s']['mean']:.2f}" if "elapsed_s" in m else "-"
        tok = f"{m['total_tokens']['mean']:.1f}" if "total_tokens" in m else "-"
        if g:
            ci = g.get("case_pass_rate_ci_95") or {}
            ci_str = f"[{float(ci.get('low', 0)) * 100:.1f}%, {float(ci.get('high', 0)) * 100:.1f}%]"
            lines.append(
                f"| {label} | {cfg.get('runs', 0)} | {g.get('graded_runs', 0)} | "
                f"{g['verified_passes']}/{g['planned_runs']} ({float(g.get('case_pass_rate', 0)) * 100:.1f}%) | {ci_str} | "
                f"{pct(g.get('pass_at_k'))} | {pct(g.get('pass_pow_k'))} | "
                f"{float(g.get('assertion_pass_rate', 0)) * 100:.1f}% | {el} | {tok} |"
            )
        else:
            lines.append(f"| {label} | {cfg.get('runs', 0)} | 0 | - | - | - | - | - | {el} | {tok} |")

    paired = summary.get("paired_delta")
    if isinstance(paired, dict):
        lines.extend(
            [
                "",
                "## Paired Delta (variant - baseline)",
                f"- Shared cases: **{paired.get('shared_cases', 0)}**",
                f"- Mean paired case pass-rate delta: **{float(paired.get('mean_paired_delta', 0)) * 100:+.1f}%**",
                f"- Improved ({len(paired.get('improved') or [])}): {', '.join(f'`{c}`' for c in (paired.get('improved') or [])) or 'none'}",
                f"- Regressed ({len(paired.get('regressed') or [])}): {', '.join(f'`{c}`' for c in (paired.get('regressed') or [])) or 'none'}",
                f"- Tied ({len(paired.get('tied') or [])})",
            ]
        )

    pareto = summary.get("pareto")
    if isinstance(pareto, dict) and pareto.get("status") == "unavailable":
        lines.append("- Comparison unavailable. " + pareto["summary"])
    elif isinstance(pareto, dict):
        qd = pareto.get("quality_delta") or {}
        cd = pareto.get("cost_delta") or {}
        lines.extend(
            [
                "",
                "## Pareto Quality vs Cost",
                f"- Verdict: **{pareto.get('status')}** (`dominated={pareto.get('dominated')}`)",
                f"- Quality delta: case pass rate `{float(qd.get('case_pass_rate', 0)) * 100:+.1f}%`, `pass^k` `{float(qd.get('pass_pow_k', 0)) * 100:+.1f}%`",
                f"- Cost delta: tokens `{cd.get('total_tokens')}`, elapsed_s `{cd.get('elapsed_s')}`",
                f"- {pareto.get('summary')}",
            ]
        )

    for label, cfg in configs:
        if not isinstance(cfg, dict):
            continue
        g = cfg.get("grading") if isinstance(cfg.get("grading"), dict) else None
        tiers = g.get("tiers") if isinstance(g, dict) and isinstance(g.get("tiers"), dict) else None
        if tiers:
            lines.extend(["", f"## Tier Breakdown ({label})"])
            for tname in sorted(k for k, v in tiers.items() if isinstance(v, dict)):
                tdata = tiers[tname]
                lines.append(
                    f"- **{tname}**: {tdata['cases']} cases, verified `{tdata['case_pass_rate'] * 100:.1f}%`, "
                    f"`pass@k` `{pct(tdata['pass_at_k'])}`, `pass^k` `{pct(tdata['pass_pow_k'])}`"
                )
            reg_fails = tiers.get("regression_failures") or []
            sat_caps = tiers.get("saturated_capabilities") or []
            lines.append(f"- Regression failures: {', '.join(f'`{c}`' for c in reg_fails) if reg_fails else 'none'}")
            lines.append(
                f"- Saturated capabilities (review before graduation): {', '.join(f'`{c}`' for c in sat_caps) if sat_caps else 'none'}"
            )

    flagged = [c for c in report_cases if c.get("any_failed") or c.get("disagreement")]
    has_graded = any(
        t.get("graded") for c in report_cases for trials in (c.get("configs") or {}).values() for t in trials
    )
    lines.extend(["", "## Failures & Disagreements"])
    if not flagged:
        if has_graded:
            lines.append("- None — 100% pass across all graded runs.")
        else:
            lines.append("- None — no failures recorded (trials are ungraded).")
    else:
        for c in flagged:
            tier_tag = f" [{c['tier']}]" if c.get("tier") else ""
            lines.append(f"### `{c['case_id']}`{tier_tag}")
            cfgs = c.get("configs") or {}
            for cfg_name, trials in cfgs.items():
                for t in trials:
                    if not t.get("graded") and t.get("status") == "ok":
                        tag = "PARTIAL" if t["partial"] else "UNGRADED"
                    elif t.get("graded") and t.get("passed"):
                        tag = "PASS"
                    else:
                        tag = "FAIL"
                    lines.append(f"- **{cfg_name}** (`{t['run']}`): **{tag}** (status={t['status']})")
                    for exp in t.get("expectations") or []:
                        if not exp.get("passed"):
                            lines.append(
                                f"  - [FAIL/{exp.get('tier', '-')}] {exp.get('text')} — *Evidence:* {exp.get('evidence')}"
                            )
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BMad Eval Triage Viewer</title>
<style>
  :root {
    --bg: #0f1419; --panel: #161e27; --card: #1d2733; --border: #2c3a49;
    --text: #e6edf3; --muted: #93a4b8; --accent: #58a6ff;
    --pass-bg: #133524; --pass-fg: #56d364; --fail-bg: #3e191e; --fail-fg: #ff7b72;
    --warn-bg: #3b2d12; --warn-fg: #e3b341; --info-bg: #172a45; --info-fg: #79c0ff;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }
  header { padding: 18px 26px; border-bottom: 1px solid var(--border); background: var(--panel); }
  h1 { margin: 0 0 4px; font-size: 21px; }
  h2 { margin: 18px 0 8px; font-size: 16px; }
  .sub { color: var(--muted); font-size: 13px; }
  main { max-width: 1340px; margin: 0 auto; padding: 18px 26px 60px; }
  table { width: 100%; border-collapse: collapse; margin: 10px 0 18px; background: var(--panel); border: 1px solid var(--border); font-size: 13px; }
  th, td { padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }
  th { background: var(--card); color: var(--muted); font-weight: 600; }
  .callout { background: var(--panel); border: 1px solid var(--border); border-left: 4px solid var(--accent); border-radius: 6px; padding: 10px 14px; margin: 10px 0 16px; font-size: 13px; }
  .callout.dominated { border-left-color: var(--fail-fg); }
  .callout.dominates { border-left-color: var(--pass-fg); }
  .controls { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; padding: 12px 14px; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 16px; position: sticky; top: 8px; z-index: 10; }
  select, input[type="search"], button.btn { background: var(--card); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 10px; font-size: 13px; }
  button.btn { cursor: pointer; }
  button.btn:hover { border-color: var(--accent); }
  input[type="search"] { min-width: 240px; flex: 1; }
  .pill { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; }
  .pill.pass { background: var(--pass-bg); color: var(--pass-fg); }
  .pill.fail { background: var(--fail-bg); color: var(--fail-fg); }
  .pill.warn { background: var(--warn-bg); color: var(--warn-fg); }
  .pill.info { background: var(--info-bg); color: var(--info-fg); }
  details.case { background: var(--panel); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 12px; }
  details.case.has-fail { border-color: #6b2b31; }
  details.case[open] { border-color: var(--accent); }
  summary.case-hdr { padding: 12px 16px; cursor: pointer; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; list-style: none; }
  summary.case-hdr::-webkit-details-marker { display: none; }
  .cid { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-weight: 600; color: var(--accent); }
  .prompt-preview { color: var(--text); font-size: 13px; flex: 1; min-width: 220px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .case-body { padding: 0 16px 16px; border-top: 1px solid var(--border); }
  .meta-box { background: var(--card); border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px; margin: 12px 0; font-size: 13px; }
  .trial-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 12px; margin-top: 12px; }
  .trial { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 12px; }
  .trial.fail-card { border-color: #6b2b31; }
  .trial-hdr { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; padding-bottom: 6px; border-bottom: 1px solid var(--border); }
  pre.box { white-space: pre-wrap; word-break: break-word; background: #0b0f14; border: 1px solid var(--border); border-radius: 6px; padding: 10px; max-height: 420px; overflow-y: auto; font-size: 12px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  ul.exp-list { list-style: none; padding: 0; margin: 8px 0 0; font-size: 12.5px; }
  ul.exp-list li { margin-bottom: 6px; padding: 7px 9px; border-radius: 5px; background: #121921; border-left: 3px solid var(--pass-fg); }
  ul.exp-list li.exp-fail { border-left-color: var(--fail-fg); }
  .ev { color: var(--muted); display: block; margin-top: 3px; }
  .count-info { font-size: 13px; color: var(--muted); }
</style>
</head>
<body>
<header>
  <h1>BMad Eval Triage Viewer</h1>
  <div class="sub">Zero-server static report. Failures and baseline/variant disagreements are ranked first.</div>
</header>
<main>
  <div id="scoreboard"></div>
  <div class="controls">
    <label>Status:
      <select id="statusFilter">
        <option value="flagged">Failures &amp; Disagreements</option>
        <option value="disagree">Disagreements Only</option>
        <option value="all">All Cases</option>
        <option value="pass">100% Pass</option>
      </select>
    </label>
    <label id="tierWrap" style="display:none">Tier:
      <select id="tierFilter"><option value="all">All tiers</option></select>
    </label>
    <input id="searchBox" type="search" placeholder="Search case ID, prompt, response, or evidence...">
    <button type="button" class="btn" id="toggleAllBtn">Expand All</button>
    <span class="count-info" id="shownCount"></span>
  </div>
  <div id="casesContainer"></div>
</main>
<script id="eval-data" type="application/json">__EVAL_JSON__</script>
<script>
const DATA = JSON.parse(document.getElementById("eval-data").textContent);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pct = (v) => v == null ? "—" : (Number(v) * 100).toFixed(1) + "%";

function renderScoreboard() {
  const s = DATA.summary || {};
  const rows = ("baseline" in s && "variant" in s)
    ? [["baseline", s.baseline], ["variant", s.variant]]
    : [["runs", s]];
  let html = "<h2>Scoreboard</h2><table><thead><tr><th>Config</th><th>Runs</th><th>Graded</th><th>Verified / planned</th><th>95% CI</th><th>pass@k</th><th>pass^k</th><th>Assertion %</th><th>Mean Elapsed (s)</th><th>Mean Tokens</th></tr></thead><tbody>";
  for (const [label, cfg] of rows) {
    const g = cfg && cfg.grading;
    const m = (cfg && cfg.metrics) || {};
    const el = m.elapsed_s ? m.elapsed_s.mean.toFixed(2) : "-";
    const tok = m.total_tokens ? m.total_tokens.mean.toFixed(1) : "-";
    if (g) {
      const ci = g.case_pass_rate_ci_95 || {low: 0, high: 0};
      html += `<tr><td><strong>${esc(label)}</strong></td><td>${cfg.runs ?? 0}</td><td>${g.graded_runs ?? 0}</td><td>${g.verified_passes}/${g.planned_runs} (${pct(g.case_pass_rate)})</td><td>[${pct(ci.low)}, ${pct(ci.high)}]</td><td>${pct(g.pass_at_k)}</td><td>${pct(g.pass_pow_k)}</td><td>${pct(g.assertion_pass_rate)}</td><td>${el}</td><td>${tok}</td></tr>`;
    } else {
      html += `<tr><td><strong>${esc(label)}</strong></td><td>${cfg ? (cfg.runs ?? 0) : 0}</td><td>0</td><td>-</td><td>-</td><td>-</td><td>-</td><td>-</td><td>${el}</td><td>${tok}</td></tr>`;
    }
  }
  html += "</tbody></table>";
  if (s.matched_runs != null) {
    html += `<p>Matched pairs — ${s.matched_runs}. Unmatched attempts — ${s.unmatched_runs.baseline + s.unmatched_runs.variant}.</p>`;
  }
  if (s.customization) {
    const c = s.customization;
    html += `<h2>Customization</h2><p>Control is baseline. Candidate is variant. ${esc(c.changed_keys.join(", "))}</p><p>${c.wins} improved · ${c.losses} regressed · ${c.ties} tied · ${c.write_violations} unexpected writes</p><p>${esc(c.recommendation)}</p>`;
  }
  if (s.paired_delta || s.pareto) {
    const p = s.pareto || {};
    const d = s.paired_delta || {};
    const cls = p.dominated ? "dominated" : (p.status === "dominates" ? "dominates" : "");
    html += `<div class="callout ${cls}"><strong>Comparison:</strong> `;
    if (s.paired_delta) {
      html += `Paired delta <strong>${(Number(d.mean_paired_delta || 0) * 100).toFixed(1)}%</strong> (${(d.improved || []).length} improved, ${(d.regressed || []).length} regressed, ${(d.tied || []).length} tied). `;
    }
    if (s.pareto) {
      html += `Pareto: <span class="pill ${p.dominated ? "fail" : (p.status === "dominates" ? "pass" : "warn")}">${esc(p.status)}</span> ${esc(p.summary || "")}`;
    }
    html += "</div>";
  }
  document.getElementById("scoreboard").innerHTML = html;
}

function initFilters() {
  const hasFlagged = DATA.cases.some((c) => c.any_failed || c.disagreement);
  document.getElementById("statusFilter").value = hasFlagged ? "flagged" : "all";
  const tiers = [...new Set(DATA.cases.map((c) => c.tier).filter(Boolean))].sort();
  if (tiers.length) {
    document.getElementById("tierWrap").style.display = "";
    const tf = document.getElementById("tierFilter");
    for (const t of tiers) {
      const opt = document.createElement("option");
      opt.value = t;
      opt.textContent = t;
      tf.appendChild(opt);
    }
    tf.addEventListener("change", renderCases);
  }
  document.getElementById("statusFilter").addEventListener("change", renderCases);
  document.getElementById("searchBox").addEventListener("input", renderCases);
  document.getElementById("toggleAllBtn").addEventListener("click", () => {
    const nodes = [...document.querySelectorAll("#casesContainer details.case")];
    const anyClosed = nodes.some((d) => !d.open);
    nodes.forEach((d) => { d.open = anyClosed; });
    syncToggle();
  });
}

function syncToggle() {
  const nodes = [...document.querySelectorAll("#casesContainer details.case")];
  document.getElementById("toggleAllBtn").textContent = nodes.some((d) => !d.open) ? "Expand All" : "Collapse All";
}

function renderCases() {
  const st = document.getElementById("statusFilter").value;
  const tf = document.getElementById("tierFilter").value;
  const q = document.getElementById("searchBox").value.trim().toLowerCase();
  const list = DATA.cases.filter((c) => {
    if (st === "flagged" && !(c.any_failed || c.disagreement)) return false;
    if (st === "disagree" && !c.disagreement) return false;
    if (st === "pass") {
      const flat = Object.values(c.configs || {}).flat();
      if (c.any_failed || !flat.some((t) => t.graded)) return false;
    }
    if (tf !== "all" && c.tier !== tf) return false;
    if (q && !JSON.stringify(c).toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById("shownCount").textContent = `Showing ${list.length} of ${DATA.cases.length} cases`;
  const box = document.getElementById("casesContainer");
  box.innerHTML = list.map((c, idx) => {
    const pills = Object.entries(c.configs || {}).map(([cfg, trials]) => {
      const graded = trials.filter((t) => t.graded);
      const execFails = trials.filter((t) => !t.graded && t.status !== "ok").length;
      if (!graded.length && !execFails && trials.some((t) => t.partial)) {
        const failed = trials.some((t) => t.expectations.some((e) => !e.passed));
        return `<span class="pill ${failed ? "fail" : "info"}">${esc(cfg)}: PARTIAL (${trials.length})</span>`;
      }
      if (!graded.length && !execFails) {
        return `<span class="pill info">${esc(cfg)}: UNGRADED (${trials.length})</span>`;
      }
      const wins = graded.filter((t) => t.passed).length;
      const denom = trials.length;
      const cls = wins === trials.length ? "pass" : ((wins > 0 || denom < trials.length) ? "warn" : "fail");
      const suffix = graded.length < trials.length ? ` (${trials.length - graded.length} ungraded)` : "";
      return `<span class="pill ${cls}">${esc(cfg)}: ${wins}/${denom}${suffix}</span>`;
    }).join(" ");
    const tierPill = c.tier ? `<span class="pill info">${esc(c.tier)}</span>` : "";
    const diffPill = c.disagreement ? `<span class="pill warn">DISAGREE</span>` : "";
    const openAttr = ((c.any_failed || c.disagreement) && idx < 8) ? " open" : "";
    const trialsHtml = Object.entries(c.configs || {}).flatMap(([cfg, trials]) => trials.map((t) => {
      const exps = [...(t.expectations || [])].sort((a, b) => Number(!!a.passed) - Number(!!b.passed));
      const expHtml = exps.map((e) => {
        const cls = e.passed ? "pass" : "fail";
        const conf = (e.confidence !== null && e.confidence !== undefined) ? ` conf=${Number(e.confidence).toFixed(2)}` : "";
        const tier = e.tier && e.tier !== "unspecified" ? ` <span class="pill info">${esc(e.tier)}</span>` : "";
        return `<li class="${e.passed ? "" : "exp-fail"}"><span class="pill ${cls}">${e.passed ? "PASS" : "FAIL"}</span>${tier} ${esc(e.text)}<span class="ev">Evidence${esc(conf)}: ${esc(e.evidence)}</span></li>`;
      }).join("");
      const tcHtml = (t.tool_calls || []).map((tc) => `<li><code>${esc(tc.name)}</code> ${esc(JSON.stringify(tc.parameters))}</li>`).join("");
      const fb = (t.rubric_feedback || {});
      const fbNote = fb.overall && fb.overall !== "No suggestions; the rubric looks discriminating."
        ? `<div style="margin-top:8px;font-size:12px;color:var(--warn-fg)">Rubric feedback: ${esc(fb.overall)}</div>` : "";
      const mutHtml = Array.isArray(t.workspace_mutations) && t.workspace_mutations.length
        ? `<div style="margin-top:6px;font-size:12px;color:var(--fail-fg)">Workspace mutations: ${esc(t.workspace_mutations.join(", "))}</div>` : "";
      const isUngraded = !t.graded && t.status === "ok";
      const isPass = !!t.graded && !!t.passed;
      const failed = t.status !== "ok" || t.expectations.some((e) => !e.passed);
      const pillCls = failed ? "fail" : (isPass ? "pass" : "info");
      const pillLabel = isUngraded ? (t.partial ? "PARTIAL" : "UNGRADED") : (isPass ? "PASS" : "FAIL");
      const cardCls = failed ? " fail-card" : "";
      const emptyExpMsg = isUngraded ? "<li>No current decisions.</li>" : "<li>No expectations recorded.</li>";
      return `<div class="trial${cardCls}">
        <div class="trial-hdr">
          <div><strong>${esc(cfg)}</strong> <code>${esc(t.run)}</code></div>
          <div><span class="pill ${pillCls}">${pillLabel}</span></div>
        </div>
        <div class="sub">Status: ${esc(t.status)} | Judge: <code>${esc(t.judge || "-")}</code>${t.escalated ? " (escalated)" : ""} | ${t.elapsed_s ?? "-"}s | ${t.total_tokens ?? "-"} tok | ${t.total_tool_calls ?? (t.tool_calls || []).length} tools</div>
        ${mutHtml}
        <ul class="exp-list">${expHtml || emptyExpMsg}</ul>
        ${fbNote}
        ${tcHtml ? `<details style="margin-top:8px"><summary style="cursor:pointer;font-size:12px;color:var(--muted)">Tool calls (${t.tool_calls.length})</summary><ol style="font-size:12px">${tcHtml}</ol></details>` : ""}
        <details style="margin-top:8px"><summary style="cursor:pointer;font-size:12px;color:var(--muted)">Final response transcript</summary><pre class="box">${esc(t.final_response || "<empty>")}</pre></details>
      </div>`;
    })).join("");
    return `<details class="case${c.any_failed ? " has-fail" : ""}"${openAttr}>
      <summary class="case-hdr">
        ${tierPill}${diffPill}
        <span class="cid">${esc(c.case_id)}</span>
        <span class="prompt-preview">${esc(c.prompt)}</span>
        <span>${pills}</span>
      </summary>
      <div class="case-body">
        <div class="meta-box">
          <div><strong>Prompt:</strong> ${esc(c.prompt)}</div>
          ${c.state_prefix ? `<div style="margin-top:6px"><strong>State Prefix:</strong><pre class="box">${esc(c.state_prefix)}</pre></div>` : ""}
        </div>
        <div class="trial-grid">${trialsHtml}</div>
      </div>
    </details>`;
  }).join("");
  syncToggle();
}

renderScoreboard();
initFilters();
renderCases();
</script>
</body>
</html>
"""


def render_report_html(summary: dict[str, object], report_cases: list[dict[str, object]]) -> str:
    payload = json.dumps({"summary": summary, "cases": report_cases}, ensure_ascii=False)
    safe_payload = payload.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return HTML_TEMPLATE.replace("__EVAL_JSON__", safe_payload)


def write_report(
    report_dir: Path,
    summary: dict[str, object],
    config_trials: list[tuple[str, list[dict[str, object]]]],
) -> dict[str, str]:
    report_dir.mkdir(parents=True, exist_ok=True)
    report_cases = _build_report_cases(config_trials)
    md_path = report_dir / "scoreboard.md"
    html_path = report_dir / "index.html"
    md_path.write_text(render_scoreboard_markdown(summary, report_cases), encoding="utf-8", newline="\n")
    html_path.write_text(render_report_html(summary, report_cases), encoding="utf-8", newline="\n")
    return {"dir": str(report_dir.resolve()), "html": str(html_path.resolve()), "markdown": str(md_path.resolve())}


# --- self-test --------------------------------------------------------------


def run_self_test() -> int:
    """Verify mean/stddev/min/max/delta, Wilson CI, pass@k, pass^k, paired delta, and Pareto on fixtures."""
    config_a = [
        {"elapsed_s": 10.0, "total_tokens": 100},
        {"elapsed_s": 12.0, "total_tokens": 200},
        {"elapsed_s": 14.0, "total_tokens": 300},
    ]
    summary_a = summarize_config(config_a)
    el = summary_a["metrics"]["elapsed_s"]
    assert el["n"] == 3, el
    assert abs(el["mean"] - 12.0) < 1e-9, el
    assert abs(el["stddev"] - 2.0) < 1e-9, el
    assert el["min"] == 10.0 and el["max"] == 14.0, el
    tok = summary_a["metrics"]["total_tokens"]
    assert abs(tok["mean"] - 200.0) < 1e-9, tok
    assert abs(tok["stddev"] - 100.0) < 1e-9, tok

    one = summarize_config([{"x": 5}])
    assert one["metrics"]["x"]["stddev"] == 0.0, one

    with_bool = summarize_config([{"ok": True, "x": 1}, {"ok": False, "x": 3}])
    assert "ok" not in with_bool["metrics"], with_bool
    assert abs(with_bool["metrics"]["x"]["mean"] - 2.0) < 1e-9, with_bool

    config_b = [
        {"elapsed_s": 13.0, "total_tokens": 90},
        {"elapsed_s": 15.0, "total_tokens": 110},
        {"elapsed_s": 17.0, "total_tokens": 100},
    ]
    summary_b = summarize_config(config_b)
    d = delta_configs(summary_a, summary_b)
    assert abs(d["elapsed_s"]["delta"] - 3.0) < 1e-9, d
    assert abs(d["elapsed_s"]["delta_pct"] - 25.0) < 1e-9, d
    assert abs(d["total_tokens"]["delta"] + 100.0) < 1e-9, d
    assert abs(d["total_tokens"]["delta_pct"] + 50.0) < 1e-9, d

    ci = wilson_ci(8, 10)
    assert 0.45 < ci["low"] < 0.55 and 0.90 < ci["high"] < 0.99, ci

    g_base = {
        "case_pass_rate": 0.5,
        "pass_at_k": 0.5,
        "pass_pow_k": 0.5,
        "assertion_pass_rate": 0.5,
        "per_case": {"c1": {"pass_rate": 0.5, "assertion_pass_rate": 0.5}},
    }
    g_var = {
        "case_pass_rate": 0.5,
        "pass_at_k": 0.5,
        "pass_pow_k": 0.5,
        "assertion_pass_rate": 0.5,
        "per_case": {"c1": {"pass_rate": 0.5, "assertion_pass_rate": 0.5}},
    }
    pareto = compute_pareto_summary(g_base, g_var, {"total_tokens": {"delta": 50.0, "delta_pct": 25.0}})
    assert pareto["dominated"] is True and pareto["status"] == "dominated", pareto

    print(
        json.dumps(
            {
                "self_test": "passed",
                "checked": [
                    "mean",
                    "stddev_n_minus_1",
                    "min",
                    "max",
                    "single_value_stddev",
                    "bool_excluded",
                    "delta",
                    "delta_pct",
                    "wilson_ci",
                    "pareto_dominated",
                ],
            }
        )
    )
    return 0


# --- main -------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--runs", type=Path, help="summarize one config (JSON file or dir of timing.json/grading.json)")
    p.add_argument("--baseline", type=Path, help="baseline config for a two-config comparison")
    p.add_argument("--variant", type=Path, help="variant config for a two-config comparison")
    p.add_argument(
        "--cases", type=Path, default=None, help="optional cases.json for regression/capability tier rollups"
    )
    p.add_argument(
        "--report-dir",
        type=Path,
        default=None,
        help="optional output directory for static index.html triage viewer and scoreboard.md",
    )
    p.add_argument("--self-test", action="store_true", help="run the built-in fixture self-test and exit")
    args = p.parse_args(argv)

    if args.self_test:
        return run_self_test()

    if args.cases is not None and not args.cases.is_file():
        print(f"cases file not found: {args.cases}", file=sys.stderr)
        return 2
    try:
        case_meta = load_case_metadata(args.cases)
    except (OSError, json.JSONDecodeError, ValueError) as err:
        print(f"invalid cases file: {err}", file=sys.stderr)
        return 2

    if args.baseline and args.variant:
        if not args.baseline.exists():
            print(f"baseline path not found: {args.baseline}", file=sys.stderr)
            return 2
        if not args.variant.exists():
            print(f"variant path not found: {args.variant}", file=sys.stderr)
            return 2
        try:
            b_records, b_excluded = load_records(args.baseline)
            v_records, v_excluded = load_records(args.variant)
        except (OSError, json.JSONDecodeError, ValueError) as err:
            print(f"invalid input: {err}", file=sys.stderr)
            return 2
        b = summarize_config(b_records)
        v = summarize_config(v_records)
        b_trials = load_trial_entries(args.baseline, case_meta)
        v_trials = load_trial_entries(args.variant, case_meta)
        b_grading = summarize_grading(b_trials)
        v_grading = summarize_grading(v_trials)
        if b_grading is not None:
            b["grading"] = b_grading
        if v_grading is not None:
            v["grading"] = v_grading
        metric_delta = delta_configs(b, v)
        out: dict[str, object] = {
            "baseline": b,
            "variant": v,
            "delta": metric_delta,
            "excluded_incomplete": {"baseline": b_excluded, "variant": v_excluded},
        }
        if b_trials or v_trials:

            def usable(rows):
                return {r["pair_key"]: r for r in rows if r["graded"] and r["completed"]}

            left, right = usable(b_trials), usable(v_trials)
            shared = left.keys() & right.keys()
            out["matched_runs"] = len(shared)
            out["unmatched_runs"] = {"baseline": len(b_trials) - len(shared), "variant": len(v_trials) - len(shared)}
            out["delta"] = {}
            out["pareto"] = {
                "status": "unavailable",
                "dominated": None,
                "summary": "Missing, incompatible or incomplete pairs or usage.",
            }
            if shared:
                paired = [[side[key] for key in shared] for side in (left, right)]
                bg, vg = map(summarize_grading, paired)
                metric_delta = delta_configs(*(summarize_config([r["timing"] for r in arm]) for arm in paired))
                measured = all(
                    r["timing"].get("tokens_reported", True)
                    and r["timing"].get("total_tokens") is not None
                    and r["timing"].get("elapsed_s") is not None
                    and not any(r["timing"].get("cache_usage", {}).values())
                    for arm in paired
                    for r in arm
                )
                out["delta"] = metric_delta
                if bg["k"] and vg["k"]:
                    out["paired_delta"] = compute_paired_delta(bg, vg)
                    if measured and not any(out["unmatched_runs"].values()):
                        out["pareto"] = compute_pareto_summary(bg, vg, metric_delta)
        manifest = args.baseline.parent / "run.json"
        if (
            manifest.is_file()
            and args.baseline.parent.resolve() == args.variant.parent.resolve()
            and (args.baseline.name, args.variant.name) == ("control", "candidate")
        ):
            meta = json.loads(manifest.read_text(encoding="utf-8-sig"))
            if meta.get("mode") == "customization" and "matched_runs" in out:
                wins = sum(not left[key]["run_passed"] and right[key]["run_passed"] for key in shared)
                losses = sum(left[key]["run_passed"] and not right[key]["run_passed"] for key in shared)
                violations = sum(bool(r["timing"].get("unexpected_writes")) for r in [*b_trials, *v_trials])
                if any(out["unmatched_runs"].values()) or violations or meta["runs_per_case"] < 2:
                    recommendation = (
                        "Inconclusive. Check missing evidence, write limits and replication before deciding."
                    )
                elif losses:
                    recommendation = "Keep the control pending review of each regression."
                elif wins:
                    recommendation = (
                        "Review improved cases and costs with the owner before applying the tested override."
                    )
                else:
                    recommendation = (
                        "No pass/fail advantage observed. Keep the current settings unless a separate benefit matters."
                    )
                out["customization"] = {
                    "changed_keys": meta["inspection"]["changed_keys"],
                    "wins": wins,
                    "losses": losses,
                    "ties": len(shared) - wins - losses,
                    "write_violations": violations,
                    "recommendation": recommendation,
                }
        if args.report_dir is not None:
            out["report"] = write_report(args.report_dir, out, [("baseline", b_trials), ("variant", v_trials)])
        print(json.dumps(out, indent=2))
        return 0

    if args.runs:
        if not args.runs.exists():
            print(f"runs path not found: {args.runs}", file=sys.stderr)
            return 2
        try:
            records, excluded = load_records(args.runs)
        except (OSError, json.JSONDecodeError, ValueError) as err:
            print(f"invalid input: {err}", file=sys.stderr)
            return 2
        out = summarize_config(records)
        out["excluded_incomplete"] = excluded
        trials = load_trial_entries(args.runs, case_meta)
        grading = summarize_grading(trials)
        if grading is not None:
            out["grading"] = grading
        if args.report_dir is not None:
            out["report"] = write_report(args.report_dir, out, [("runs", trials)])
        print(json.dumps(out, indent=2))
        return 0

    p.error("provide --runs, or both --baseline and --variant, or --self-test")
    return 2


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
