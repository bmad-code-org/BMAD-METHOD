"""aggregate_benchmark.py: timing stats, grading ingestion, pass@k/pass^k, Wilson CI, paired deltas, Pareto, tiers, and reports."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from aggregate_benchmark import (  # noqa: E402
    _build_report_cases,
    compute_pareto_summary,
    load_config,
    load_records,
    summarize_config,
    wilson_ci,
)

SCRIPT = SCRIPTS_DIR / "aggregate_benchmark.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_agg(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_legacy_timing_excludes_corrupt_records_and_skips_nested_fixtures(tmp_path):
    write(tmp_path / "cwd/timing.json", '{"status":"ok","case_id":0,"elapsed_s":2}')
    write(tmp_path / "cwd/cwd/fixture/timing.json", '{"status":"ok"}')
    write(tmp_path / "corrupt/timing.json", "{")
    write(tmp_path / "no-status/timing.json", "{}")
    write(tmp_path / "grade-only/grading.json", '{"expectations":[]}')
    _, excluded, trials = load_config(tmp_path, {"0": {"tier": "regression"}})
    assert excluded == 2
    assert len(trials) == 4
    assert [(t["case_id"], t["tier"]) for t in trials if t["completed"]] == [("0", "regression")]


def test_all_pass_requires_every_repetition_to_be_verified(tmp_path):
    for n in (1, 2):
        write(tmp_path / f"item/run-{n}/timing.json", '{"status":"ok"}')
        write(tmp_path / f"item/run-{n}/grading.json", '{"expectations":[{"passed":true}]}')

    def all_passed():
        _, _, rows = load_config(tmp_path, {})
        return _build_report_cases([("skill", rows)])[0]["all_passed"]

    assert all_passed()
    write(tmp_path / "item/run-2/grading.json", '{"partial":true,"expectations":[{"passed":null}]}')
    assert not all_passed()


def write_trial(
    folder: Path,
    *,
    case_id: str,
    elapsed_s: float,
    total_tokens: int,
    expectations: list[dict],
    prompt: str = "prompt",
    response: str = "response",
    status: str = "ok",
    legacy: bool = False,
) -> None:
    write(
        folder / "timing.json",
        json.dumps(
            {
                "case_id": case_id,
                "status": status,
                "elapsed_s": elapsed_s,
                "total_tokens": total_tokens,
                "tokens_reported": True,
            }
        ),
    )
    write(folder / "case.json", json.dumps({"id": case_id, "input": prompt}))
    write(
        folder / "transcript.jsonl",
        json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": response}]}}) + "\n",
    )
    passed = sum(1 for e in expectations if e["passed"])
    total = len(expectations)
    grading: dict = {
        "case_id": case_id,
        "expectations": expectations,
        "summary": {
            "passed": passed,
            "failed": total - passed,
            "total": total,
            "pass_rate": passed / total if total else 0.0,
        },
    }
    if not legacy:
        grading["judge"] = "j1"
    write(folder / "grading.json", json.dumps(grading))


class AggregateTest(unittest.TestCase):
    def test_incomplete_runs_are_excluded_and_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = [
                ("a", {"status": "ok", "elapsed_s": 10.0}),
                ("b", {"status": "ok", "elapsed_s": 12.0}),
                ("c", {"status": "timeout", "elapsed_s": 600.0}),
                ("d", {"status": "harness-missing", "elapsed_s": 0.01}),
            ]
            for name, data in rows:
                (root / name).mkdir()
                (root / name / "timing.json").write_text(json.dumps(data), encoding="utf-8")
            records, excluded = load_records(root)
            self.assertEqual(excluded, 2)
            self.assertEqual(summarize_config(records)["metrics"]["elapsed_s"]["mean"], 11.0)

    def test_a_timing_file_in_a_run_workspace_is_not_a_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, elapsed in (("a", 10.0), ("cwd", 12.0)):  # a case may be named cwd
                (root / name / "cwd" / "fixtures").mkdir(parents=True)
                (root / name / "timing.json").write_text(
                    json.dumps({"status": "ok", "elapsed_s": elapsed}), encoding="utf-8"
                )
                (root / name / "cwd" / "fixtures" / "timing.json").write_text(
                    json.dumps({"elapsed_s": 900.0}), encoding="utf-8"
                )
            records, excluded = load_records(root)
            self.assertEqual((len(records), excluded), (2, 0))
            self.assertEqual(summarize_config(records)["metrics"]["elapsed_s"]["mean"], 11.0)

    def test_records_without_status_count_as_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "runs.json"
            f.write_text(json.dumps({"runs": [{"elapsed_s": 1.0}, {"elapsed_s": 3.0}]}), encoding="utf-8")
            records, excluded = load_records(f)
            self.assertEqual((len(records), excluded), (2, 0))

    def test_unmeasured_tokens_and_the_return_code_are_not_metrics(self):
        records = [
            {"status": "ok", "elapsed_s": 10.0, "return_code": 0, "total_tokens": 0, "tokens_reported": False},
            {"status": "ok", "elapsed_s": 12.0, "return_code": 0, "total_tokens": 900, "tokens_reported": True},
        ]
        metrics = summarize_config(records)["metrics"]
        self.assertEqual(sorted(metrics), ["elapsed_s", "total_tokens"])
        self.assertEqual((metrics["total_tokens"]["n"], metrics["total_tokens"]["mean"]), (1, 900.0))

    def test_self_test_passes(self):
        res = run_agg("--self-test")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["self_test"], "passed")

    def test_grading_ingestion_pass_at_k_pass_pow_k_wilson_and_tiers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "skill"
            # c-reg-ok (regression): 3/3 pass -> pass@3=1, pass^3=1 (legacy format)
            for i in range(1, 4):
                write_trial(
                    cfg / "c-reg-ok" / f"run-{i}",
                    case_id="c-reg-ok",
                    elapsed_s=10.0,
                    total_tokens=100,
                    expectations=[{"text": "ok", "passed": True, "evidence": "legacy ok"}],
                    legacy=True,
                )
            # c-reg-flaky (regression): 1/3 pass -> regression_failure! (new evidence-first format)
            for i, ok in ((1, True), (2, False), (3, False)):
                write_trial(
                    cfg / "c-reg-flaky" / f"run-{i}",
                    case_id="c-reg-flaky",
                    elapsed_s=12.0,
                    total_tokens=120,
                    expectations=[
                        {"text": "a1", "tier": "tier0", "evidence": "ev1", "confidence": 1.0, "passed": True},
                        {"text": "a2", "tier": "tier1", "evidence": "ev2", "confidence": 0.9, "passed": ok},
                    ],
                )
            # c-cap-sat (capability): 3/3 pass -> saturated_capability!
            for i in range(1, 4):
                write_trial(
                    cfg / "c-cap-sat" / f"run-{i}",
                    case_id="c-cap-sat",
                    elapsed_s=11.0,
                    total_tokens=110,
                    expectations=[
                        {"text": "cap", "tier": "tier2", "evidence": "solid", "confidence": 0.95, "passed": True}
                    ],
                )
            # c-cap-hard (capability): 0/3 pass
            for i in range(1, 4):
                write_trial(
                    cfg / "c-cap-hard" / f"run-{i}",
                    case_id="c-cap-hard",
                    elapsed_s=15.0,
                    total_tokens=150,
                    expectations=[
                        {"text": "hard", "tier": "tier2", "evidence": "failed", "confidence": 0.92, "passed": False}
                    ],
                )

            cases_file = root / "cases.json"
            write(
                cases_file,
                json.dumps(
                    [
                        {"id": "c-reg-ok", "tier": "regression"},
                        {"id": "c-reg-flaky", "tier": "regression"},
                        {"id": "c-cap-sat", "tier": "capability"},
                        {"id": "c-cap-hard", "tier": "capability"},
                    ]
                ),
            )
            res = run_agg("--runs", str(cfg), "--cases", str(cases_file))
            self.assertEqual(res.returncode, 0, res.stderr)
            out = json.loads(res.stdout)
            g = out["grading"]
            # 12 graded runs: 3 + 1 + 3 + 0 = 7 full-pass runs -> 7/12
            self.assertEqual(g["graded_runs"], 12)
            self.assertEqual(g["completed_runs"], 12)
            self.assertAlmostEqual(g["case_pass_rate"], 7 / 12, places=4)
            # 3 of 4 cases had >= 1 pass; 2 of 4 cases had 3/3 passes
            self.assertEqual(g["pass_at_k"], 0.75)
            self.assertEqual(g["pass_pow_k"], 0.5)
            ci = g["case_pass_rate_ci_95"]
            self.assertEqual(ci, {"low": 0.3195, "high": 0.8067, "level": 0.95})
            self.assertEqual(wilson_ci(7, 12), {"low": 0.3195, "high": 0.8067, "level": 0.95})
            # Tier rollups
            self.assertEqual(g["tiers"]["regression_failures"], ["c-reg-flaky"])
            self.assertEqual(g["tiers"]["saturated_capabilities"], ["c-cap-sat"])

    def test_baseline_vs_variant_paired_delta_pareto_and_report_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "baseline"
            var = root / "variant"

            # c1: tied pass (both pass), c2: improved (base fail, var pass), c3: regressed (base pass, var fail)
            write_trial(
                base / "c1", case_id="c1", elapsed_s=10.0, total_tokens=100,
                expectations=[{"text": "x", "tier": "tier1", "evidence": "ok", "confidence": 0.9, "passed": True}],
                response="clean </script> injection test",
            )  # fmt: skip
            write_trial(
                var / "c1", case_id="c1", elapsed_s=12.0, total_tokens=150,
                expectations=[{"text": "x", "tier": "tier1", "evidence": "ok", "confidence": 0.9, "passed": True}],
            )  # fmt: skip
            write_trial(
                base / "c2", case_id="c2", elapsed_s=10.0, total_tokens=100,
                expectations=[{"text": "y", "tier": "tier1", "evidence": "missing y", "confidence": 0.9, "passed": False}],
            )  # fmt: skip
            write_trial(
                var / "c2", case_id="c2", elapsed_s=12.0, total_tokens=150,
                expectations=[{"text": "y", "tier": "tier1", "evidence": "found y", "confidence": 0.95, "passed": True}],
            )  # fmt: skip
            write_trial(
                base / "c3", case_id="c3", elapsed_s=10.0, total_tokens=100,
                expectations=[{"text": "z", "tier": "tier1", "evidence": "found z", "confidence": 0.95, "passed": True}],
            )  # fmt: skip
            write_trial(
                var / "c3", case_id="c3", elapsed_s=12.0, total_tokens=150,
                expectations=[{"text": "z", "tier": "tier1", "evidence": "broke z", "confidence": 0.95, "passed": False}],
            )  # fmt: skip

            report_dir = root / "report"
            res = run_agg("--baseline", str(base), "--variant", str(var), "--report-dir", str(report_dir))
            self.assertEqual(res.returncode, 0, res.stderr)
            out = json.loads(res.stdout)

            pd = out["paired_delta"]
            self.assertEqual(pd["shared_cases"], 3)
            self.assertEqual(pd["improved"], ["c2"])
            self.assertEqual(pd["regressed"], ["c3"])
            self.assertEqual(pd["tied"], ["c1"])
            self.assertEqual(pd["mean_paired_delta"], 0.0)

            # Quality did not improve (0 delta) while tokens (+50) and elapsed (+2s) increased -> dominated!
            self.assertEqual(out["pareto"]["status"], "dominated")
            self.assertTrue(out["pareto"]["dominated"])

            # Report artifacts exist, have zero CDN links, escape </script>, and sort failures/disagreements first
            html_path = report_dir / "index.html"
            md_path = report_dir / "scoreboard.md"
            self.assertTrue(html_path.is_file())
            self.assertTrue(md_path.is_file())
            html = html_path.read_text(encoding="utf-8")
            md = md_path.read_text(encoding="utf-8")
            self.assertNotRegex(html, r"https?://")
            self.assertNotIn("clean </script>", html)
            m = re.search(r'<script id="eval-data" type="application/json">(.*?)</script>', html, re.DOTALL)
            self.assertIsNotNone(m)
            self.assertNotIn("<", m.group(1))
            embedded = json.loads(m.group(1))
            clean = next(c for c in embedded["cases"] if c["case_id"] == "c1")
            self.assertEqual(clean["configs"]["baseline"][0]["final_response"], "clean </script> injection test")
            # Failures/disagreements (c2, c3) must precede all-pass c1
            ordered_ids = [c["case_id"] for c in embedded["cases"]]
            self.assertEqual(ordered_ids[-1], "c1")
            self.assertEqual(set(ordered_ids[:2]), {"c2", "c3"})
            self.assertIn("Pareto Quality vs Cost", md)
            self.assertIn("dominated", md)

    def test_pareto_4d_dominance_tradeoff_dominated_and_equivalent(self):
        base = {"case_pass_rate": 0.5, "pass_pow_k": 0.5}
        better = {"case_pass_rate": 0.8, "pass_pow_k": 0.8}
        worse = {"case_pass_rate": 0.3, "pass_pow_k": 0.3}
        split_q = {"case_pass_rate": 0.7, "pass_pow_k": 0.4}

        # Strictly better quality + lower cost -> dominates
        dom = compute_pareto_summary(base, better, {"total_tokens": {"delta": -20.0, "delta_pct": -10.0}})
        self.assertEqual((dom["status"], dom["dominated"]), ("dominates", False))

        # Improved quality + higher cost -> tradeoff
        tradeoff = compute_pareto_summary(base, better, {"total_tokens": {"delta": 50.0, "delta_pct": 25.0}})
        self.assertEqual((tradeoff["status"], tradeoff["dominated"]), ("tradeoff", False))

        # Opposite-sign cost (tokens down, elapsed up) with equal quality -> tradeoff, NOT dominated
        opp_cost = compute_pareto_summary(
            base,
            base,
            {"total_tokens": {"delta": -50.0, "delta_pct": -10.0}, "elapsed_s": {"delta": 2.0, "delta_pct": 20.0}},
        )
        self.assertEqual((opp_cost["status"], opp_cost["dominated"]), ("tradeoff", False))

        # Opposite-sign cost with improved quality -> tradeoff, NOT dominates
        opp_cost_better = compute_pareto_summary(
            base,
            better,
            {"total_tokens": {"delta": -50.0, "delta_pct": -10.0}, "elapsed_s": {"delta": 2.0, "delta_pct": 20.0}},
        )
        self.assertEqual((opp_cost_better["status"], opp_cost_better["dominated"]), ("tradeoff", False))

        # Split quality (case_pass_rate up, pass_pow_k down) with equal cost -> tradeoff
        split = compute_pareto_summary(base, split_q, {"total_tokens": {"delta": 0.0, "delta_pct": 0.0}})
        self.assertEqual((split["status"], split["dominated"]), ("tradeoff", False))

        # Quality regressed with unchanged or increased cost -> dominated
        reg_dom = compute_pareto_summary(base, worse, {"total_tokens": {"delta": 0.0, "delta_pct": 0.0}})
        self.assertEqual((reg_dom["status"], reg_dom["dominated"]), ("dominated", True))

        # Quality regressed with cost savings -> tradeoff
        reg_trade = compute_pareto_summary(base, worse, {"total_tokens": {"delta": -40.0, "delta_pct": -20.0}})
        self.assertEqual((reg_trade["status"], reg_trade["dominated"]), ("tradeoff", False))

        # All four dimensions unchanged -> equivalent
        equiv = compute_pareto_summary(
            base,
            base,
            {"total_tokens": {"delta": 0.0, "delta_pct": 0.0}, "elapsed_s": {"delta": 0.0, "delta_pct": 0.0}},
        )
        self.assertEqual((equiv["status"], equiv["dominated"]), ("equivalent", False))

    def test_ungraded_timeout_nested_cwd_grading_custom_tier_and_corrupt_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "skill"

            # Ungraded ok trial (no grading.json)
            write(
                cfg / "c-ungraded" / "timing.json",
                json.dumps({"case_id": "c-ungraded", "status": "ok", "elapsed_s": 5.0, "total_tokens": 50}),
            )
            write(cfg / "c-ungraded" / "case.json", json.dumps({"id": "c-ungraded", "input": "ungraded prompt"}))
            # Nested cwd/grading.json inside c-ungraded/cwd/ must be ignored!
            write(
                cfg / "c-ungraded" / "cwd" / "grading.json",
                json.dumps({"case_id": "fake-inside-cwd", "expectations": [{"text": "x", "passed": True}]}),
            )

            # Timed-out trial whose grading.json had all expectations passed still fails run_passed
            write_trial(
                cfg / "c-timeout",
                case_id="c-timeout",
                elapsed_s=600.0,
                total_tokens=100,
                status="timeout",
                expectations=[{"text": "x", "tier": "tier0", "evidence": "ok", "confidence": 1.0, "passed": True}],
            )

            # Graded passing trial in a custom tier ("smoke")
            write_trial(
                cfg / "c-smoke",
                case_id="c-smoke",
                elapsed_s=7.0,
                total_tokens=70,
                expectations=[{"text": "ok", "tier": "tier0", "evidence": "ok", "confidence": 1.0, "passed": True}],
            )

            cases_file = root / "cases.json"
            write(cases_file, json.dumps([{"id": "c-smoke", "tier": "smoke"}]))

            report_dir = root / "report"
            res = run_agg("--runs", str(cfg), "--cases", str(cases_file), "--report-dir", str(report_dir))
            self.assertEqual(res.returncode, 0, res.stderr)
            out = json.loads(res.stdout)
            # Timeout excluded from timing metrics; nested cwd/grading.json ignored
            self.assertEqual(out["excluded_incomplete"], 1)
            self.assertEqual(out["grading"]["graded_runs"], 2)
            self.assertEqual(out["grading"]["per_case"]["c-timeout"]["passed_runs"], 0)
            self.assertNotIn("fake-inside-cwd", out["grading"]["per_case"])

            md = (report_dir / "scoreboard.md").read_text(encoding="utf-8")
            html = (report_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("**smoke**:", md)
            self.assertNotIn("`c-ungraded`", md)
            m = re.search(r'<script id="eval-data" type="application/json">(.*?)</script>', html, re.DOTALL)
            self.assertIsNotNone(m)
            embedded = json.loads(m.group(1).replace("<\\/", "</"))
            by_id = {c["case_id"]: c for c in embedded["cases"]}
            self.assertEqual(by_id["c-ungraded"]["fail_count"], 0)
            self.assertFalse(by_id["c-ungraded"]["any_failed"])
            self.assertFalse(by_id["c-ungraded"]["configs"]["runs"][0]["graded"])
            self.assertIsNone(by_id["c-ungraded"]["configs"]["runs"][0]["passed"])
            self.assertIn("UNGRADED", html)
            self.assertTrue(by_id["c-timeout"]["any_failed"])

            # Corrupt JSON file exits 2 cleanly
            bad_json = root / "corrupt.json"
            write(bad_json, "{not valid json")
            bad_res = run_agg("--runs", str(bad_json))
            self.assertEqual(bad_res.returncode, 2)
            self.assertIn("invalid input", bad_res.stderr)


if __name__ == "__main__":
    unittest.main()
