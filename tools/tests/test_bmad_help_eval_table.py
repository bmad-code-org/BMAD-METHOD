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
import grade_runs  # noqa: E402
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

    def test_transcript_extraction_judge_parsing_and_review_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agy_tx = root / "agy.jsonl"
            agy_tx.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "event": "step_update",
                                "step_update": {
                                    "step_index": 1,
                                    "step_type": "tool",
                                    "state": "DONE",
                                    "tool_name": "run_command",
                                    "tool_info": {
                                        "parameters": {"CommandLine": "uv run knowledge.py --digest"},
                                        "output": "digest text",
                                    },
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "event": "step_update",
                                "step_update": {
                                    "step_index": 2,
                                    "step_type": "agent_response",
                                    "state": "DONE",
                                    "usage": {"input_tokens": 500, "output_tokens": 120},
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "event": "result",
                                "result": {"response": "Use direct edit and check </script> safety."},
                            }
                        ),
                    ]
                ),
                encoding="utf-8",
            )
            extracted = grade_runs.extract_transcript_summary(agy_tx)
            self.assertEqual(extracted["final_response"], "Use direct edit and check </script> safety.")
            self.assertEqual(len(extracted["tool_calls"]), 1)
            self.assertEqual(extracted["usage"]["total_tokens"], 620)

            claude_tx = root / "claude.jsonl"
            claude_tx.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "type": "assistant",
                                "message": {
                                    "usage": {"input_tokens": 200, "output_tokens": 50},
                                    "content": [
                                        {
                                            "type": "tool_use",
                                            "id": "t1",
                                            "name": "Bash",
                                            "input": {"command": "uv run knowledge.py --search x"},
                                        },
                                        {"type": "text", "text": "Claude answer."},
                                    ],
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "type": "user",
                                "message": {
                                    "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "hit"}]
                                },
                            }
                        ),
                    ]
                ),
                encoding="utf-8",
            )
            c_extracted = grade_runs.extract_transcript_summary(claude_tx)
            self.assertEqual(c_extracted["final_response"], "Claude answer.")
            self.assertEqual(c_extracted["tool_calls"][0]["output_preview"], "hit")

            fenced = '```json\n{"case_id": "alt-trivial-typo", "expectations": [{"text": "wrong text", "passed": false, "evidence": "bad"}, {"text": "two", "passed": true, "evidence": "ok"}], "summary": {"passed": 99, "failed": 0, "total": 99}, "rubric_feedback": {"weak": [], "uncovered": [], "overall": "Looks crisp."}}\n```'
            parsed = grade_runs.parse_judge_json(fenced, "alt-trivial-typo", ["Exp 1", "Exp 2"], "gemini-4-neon-high")
            self.assertEqual(parsed["expectations"][0]["text"], "Exp 1")
            self.assertEqual(parsed["summary"]["passed"], 1)
            self.assertEqual(parsed["summary"]["failed"], 1)
            self.assertEqual(parsed["judge_model"], "gemini-4-neon-high")

            # Build minimal graded run folder using elapsed_s + agy transcript -> write full review reports
            run_dir = root / "neon" / "skill" / "alt-trivial-typo"
            run_dir.mkdir(parents=True)
            (run_dir / "transcript.jsonl").write_text(agy_tx.read_text(encoding="utf-8"), encoding="utf-8")
            _write_json(
                run_dir / "case.json",
                {
                    "id": "alt-trivial-typo",
                    "input": "We have a button typo. Which workflow?",
                    "skills": ["skills/core-tools/bmad"],
                    "rubric": ["Exp 1", "Exp 2"],
                },
            )
            _write_json(run_dir / "timing.json", {"elapsed_s": 12.34, "total_tokens": 620})
            _write_json(run_dir / "grading.json", parsed)

            summary = summarize_evals.summarize_models(
                [("neon", root / "neon")], suites_toml=BMAD_EVAL_DIR / "suites.toml"
            )
            self.assertEqual(summary["models"]["neon"]["suites"]["full-install"]["median_duration_ms"], 12340.0)
            cases = summarize_evals.collect_review_cases(
                [("neon", root / "neon")], suites_toml=BMAD_EVAL_DIR / "suites.toml"
            )
            report_dir = root / "report"
            summarize_evals.write_review_reports(summary, cases, report_dir)
            self.assertTrue((report_dir / "scoreboard.md").is_file())
            self.assertTrue((report_dir / "report-full-install.md").is_file())
            all_md = (report_dir / "report-all.md").read_text(encoding="utf-8")
            self.assertIn("We have a button typo. Which workflow?", all_md)
            self.assertIn("Use direct edit and check </script> safety.", all_md)
            html_text = (report_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("check <\\/script> safety.", html_text)
            self.assertNotIn("check </script> safety.", html_text)

    def test_judge_harness_env_and_explicit_question_prefixes(self):
        harness = {
            "command": ["fake-judge", "-p", "{prompt}", "--output-format", "text"],
            "env": {"CUSTOM_VAR": "1"},
        }
        env = grade_runs._build_judge_env(harness, Path("/tmp/fake-home"), {"PATH": "/usr/bin"})
        self.assertEqual(env["HOME"], "/tmp/fake-home")
        self.assertEqual(env["BROWSER"], "/usr/bin/false")
        self.assertEqual(env["NO_BROWSER"], "1")
        self.assertEqual(env["CUSTOM_VAR"], "1")

        valid_prefixes = ("use bmad help", "hey bmad", "/bmad", "close-time next step", "talk to ")
        for csv_path in sorted((BMAD_EVAL_DIR / "suites").glob("*.csv")):
            with csv_path.open(encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    q = row["question"].strip().lower()
                    self.assertTrue(
                        any(q.startswith(pref) for pref in valid_prefixes),
                        f"{csv_path.name}:{row['id']} does not explicitly address bmad or an agent: {row['question']!r}",
                    )


if __name__ == "__main__":
    unittest.main()
