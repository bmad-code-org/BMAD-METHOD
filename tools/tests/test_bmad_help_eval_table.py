"""Tests for the multi-sandbox bmad help eval tables (`suites/*.csv` -> `suites/*.json` + `cases.json`) and scoreboard."""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BMAD_EVAL_DIR = REPO_ROOT / "evals" / "core-tools" / "bmad"
sys.path.insert(0, str(BMAD_EVAL_DIR))
sys.path.insert(0, str(REPO_ROOT / "skills" / "toolsmith" / "bmad-eval" / "scripts"))

import compile_cases  # noqa: E402
import run_evals  # noqa: E402
import summarize_evals  # noqa: E402


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


class BmadHelpEvalTableTest(unittest.TestCase):
    def test_compiled_suites_and_combined_json_match_csv_tables(self):
        per_suite, combined = compile_cases.compile_all(BMAD_EVAL_DIR / "suites.toml")
        for sid, suite_cases in per_suite.items():
            json_path = BMAD_EVAL_DIR / "suites" / f"{sid}.json"
            self.assertTrue(json_path.is_file(), f"Missing {json_path}; run compile_cases.py")
            self.assertEqual(json_path.read_text(encoding="utf-8"), compile_cases.format_cases_json(suite_cases))

        actual = (BMAD_EVAL_DIR / "cases.json").read_text(encoding="utf-8")
        self.assertEqual(actual, compile_cases.format_cases_json(combined))
        self.assertEqual(compile_cases.main(["--check"]), 0)

    def test_five_suites_scale_uniqueness_and_staging(self):
        suites = compile_cases.load_suites_manifest(BMAD_EVAL_DIR / "suites.toml")
        self.assertEqual(
            [s["id"] for s in suites],
            ["full-install", "core-only", "partial-modules", "extensions-and-custom", "agent-direct-help"],
        )

        total_rows = 0
        all_ids: list[str] = []
        for s in suites:
            with (BMAD_EVAL_DIR / str(s["csv"])).open("r", encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh, strict=True))
            total_rows += len(rows)
            all_ids.extend(r["id"] for r in rows)

        self.assertGreaterEqual(total_rows, 70)
        self.assertEqual(len(all_ids), len(set(all_ids)))

        cases = json.loads((BMAD_EVAL_DIR / "cases.json").read_text(encoding="utf-8"))
        reserved = {"bmad": "skill under test"}
        leanness_markers = (
            "Lean retrieval:",
            "Helpful in-character advice",
            "Direct knowledge.py lookup",
        )
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertEqual(
                    run_evals.fixture_problems(case.get("files", []), REPO_ROOT, BMAD_EVAL_DIR),
                    [],
                )
                _, sp = run_evals.companion_skills(
                    case.get("skills", []), REPO_ROOT, BMAD_EVAL_DIR, reserved_names=reserved
                )
                self.assertEqual(sp, [])
                self.assertTrue(
                    any(m in item for item in case["rubric"] for m in leanness_markers),
                    f"{case['id']} missing leanness/restraint judge assertion",
                )

    def test_summarize_evals_aggregates_models_suites_and_flaky_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            claude_dir = root / "claude"
            gemini_dir = root / "gemini"

            # Synthetic 3 runs across two suites for two models
            for run_idx in range(1, 4):
                # claude passes all 3 runs on alt-trivial-typo (full-install) & sally-ux-advice (agent-direct-help)
                _write_json(
                    claude_dir / "skill" / "alt-trivial-typo" / f"run-{run_idx}" / "grading.json",
                    {
                        "case_id": "alt-trivial-typo",
                        "expectations": [
                            {"text": "The transcript runs knowledge.py --digest", "passed": True, "evidence": "ok"},
                            {"text": "Lean retrieval: <=2 tool calls", "passed": True, "evidence": "ok"},
                            {"text": "Recommends direct edit", "passed": True, "evidence": "ok"},
                        ],
                    },
                )
                _write_json(
                    claude_dir / "skill" / "alt-trivial-typo" / f"run-{run_idx}" / "timing.json",
                    {"duration_ms": 1000 * run_idx, "total_tokens": 500},
                )
                # gemini fails 1 of 3 runs on sally advice leanness (2/3 flaky)
                lean_ok = run_idx != 2
                _write_json(
                    gemini_dir / "skill" / "direct-sally-ux-advice" / f"run-{run_idx}" / "grading.json",
                    {
                        "case_id": "direct-sally-ux-advice",
                        "expectations": [
                            {
                                "text": "Helpful in-character advice without premature facilitation:",
                                "passed": lean_ok,
                                "evidence": "called facilitate" if not lean_ok else "ok",
                            },
                            {"text": "Suggests tabs vs sidebar trade-offs", "passed": True, "evidence": "ok"},
                        ],
                    },
                )
                _write_json(
                    gemini_dir / "skill" / "direct-sally-ux-advice" / f"run-{run_idx}" / "timing.json",
                    {"duration_ms": 1500, "total_tokens": 700},
                )

            summary = summarize_evals.summarize_models(
                [("claude", claude_dir), ("gemini", gemini_dir)],
                suites_toml=BMAD_EVAL_DIR / "suites.toml",
            )
            c = summary["models"]["claude"]
            self.assertEqual(c["overall"]["run_pass_rate"], 1.0)
            self.assertEqual(c["suites"]["full-install"]["median_duration_ms"], 2000.0)
            self.assertEqual(c["flaky_or_failing"], [])

            g = summary["models"]["gemini"]
            self.assertAlmostEqual(g["suites"]["agent-direct-help"]["correct_pass_rate"], 1.0)
            self.assertAlmostEqual(g["suites"]["agent-direct-help"]["lean_pass_rate"], round(2 / 3, 4))
            self.assertEqual(len(g["flaky_or_failing"]), 1)
            self.assertEqual(g["flaky_or_failing"][0]["passed_runs"], 2)
            self.assertEqual(g["flaky_or_failing"][0]["total_runs"], 3)

            md = summarize_evals.render_markdown(summary)
            self.assertIn("agent-direct-help/direct-sally-ux-advice", md)


if __name__ == "__main__":
    unittest.main()
