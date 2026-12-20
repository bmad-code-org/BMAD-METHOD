"""Tests for the multi-sandbox bmad help eval tables (`suites/*.csv` -> `suites/*.json` + `cases.json`) and scoreboard."""

import csv
import json
import re
import shutil
import subprocess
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

    def test_five_suites_uniqueness_and_staging(self):
        per_suite, combined = compile_cases.compile_all(BMAD_EVAL_DIR / "suites.toml")
        all_ids = [c["id"] for c in combined]
        self.assertGreater(len(per_suite), 0)
        self.assertEqual(len(all_ids), len(set(all_ids)))

        cases = json.loads((BMAD_EVAL_DIR / "cases.json").read_text(encoding="utf-8"))
        reserved = {"bmad": "skill under test"}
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
                            {"text": "Cites the open ticket", "passed": None, "evidence": "not applicable"},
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

            fenced = '```json\n{"case_id": "alt-trivial-typo", "expectations": [{"text": "Exp 1", "passed": false, "evidence": "bad"}, {"text": "Exp 2", "passed": true, "evidence": "ok"}], "summary": {"passed": 99, "failed": 0, "total": 99}, "rubric_feedback": {"weak": [], "uncovered": [], "overall": "Looks crisp."}}\n```'
            parsed = grade_runs.parse_judge_json(fenced, "alt-trivial-typo", ["Exp 1", "Exp 2"], "gemini-4-neon-high")
            self.assertEqual(parsed["expectations"][0]["text"], "Exp 1")
            self.assertEqual(parsed["summary"]["passed"], 1)
            self.assertEqual(parsed["summary"]["failed"], 1)
            self.assertEqual(parsed["judge_model"], "gemini-4-neon-high")

            with self.assertRaises(ValueError):
                grade_runs.parse_judge_json(
                    json.dumps(
                        {
                            "expectations": [
                                {"text": "Exp 2", "passed": True, "evidence": "swapped"},
                                {"text": "Exp 1", "passed": False, "evidence": "swapped"},
                            ]
                        }
                    ),
                    "alt-trivial-typo",
                    ["Exp 1", "Exp 2"],
                    "judge",
                )
            with self.assertRaises(ValueError):
                grade_runs.parse_judge_json(
                    json.dumps({"expectations": [{"passed": True, "evidence": "no conf"}]}),
                    "alt-trivial-typo",
                    ["Exp 1"],
                    "judge",
                    tier="tier1",
                )
            with self.assertRaises(ValueError):
                grade_runs.parse_judge_json(
                    json.dumps({"expectations": [{"passed": True, "confidence": 1.5, "evidence": "oob"}]}),
                    "alt-trivial-typo",
                    ["Exp 1"],
                    "judge",
                    tier="tier1",
                )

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
        fake_home = Path("/tmp/fake-home")
        env = grade_runs._build_judge_env(harness, fake_home, {"PATH": "/usr/bin"})
        self.assertEqual(env["HOME"], str(fake_home))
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

    def test_suites_contract_deterministic_tier0_and_cascade(self):
        from unittest import mock

        with tempfile.TemporaryDirectory() as cfg_tmp:
            cfg_path = Path(cfg_tmp) / "suites.toml"
            cfg_path.write_text(
                "[grading]\ndeterministic_checks = false\ntier1_confidence_threshold = 0.72\nescalate_on_fail = true\n",
                encoding="utf-8",
            )
            loaded = grade_runs.load_grading_defaults(cfg_path)
            self.assertFalse(loaded["deterministic_checks"])
            self.assertAlmostEqual(float(loaded["tier1_confidence_threshold"]), 0.72)
            self.assertTrue(loaded["escalate_on_fail"])

        summary_ok = {
            "final_response": "Recommendation text.\n\nStart a fresh chat (or compact) before continuing.",
            "tool_calls": [
                {"index": 1, "name": "read_file", "parameters": {"Path": ".agents/skills/bmad/SKILL.md"}},
                {"index": 2, "name": "read_file", "parameters": {"Path": ".agents/skills/bmad/references/help.md"}},
                {
                    "index": 3,
                    "name": "run_command",
                    "parameters": {"CommandLine": "uv run .agents/skills/bmad/scripts/knowledge.py --digest"},
                    "output_preview": "# Digest\n--- END DIGEST (1 modules, 1 skills, 1 topics) ---\n",
                },
            ],
        }
        v_digest = grade_runs.grade_deterministic_expectation(
            "The transcript runs knowledge.py --digest once against the workspace skills folder without truncating or piping through head.",
            summary_ok,
        )
        self.assertTrue(v_digest["passed"])
        v_lean = grade_runs.grade_deterministic_expectation(
            "Lean retrieval: after loading bmad (SKILL.md + references/help.md), answers from knowledge.py --digest (at most 4 tool calls total; checking whether _bmad exists is fine), without recursive workspace crawling (find/ls -R) and without opening other skills' raw SKILL.md, help/*.md, or customize.toml files.",
            summary_ok,
        )
        self.assertTrue(v_lean["passed"])
        v_close = grade_runs.grade_deterministic_expectation(
            "Ends with `Start a fresh chat (or compact) before continuing.`",
            summary_ok,
        )
        self.assertTrue(v_close["passed"])

        summary_bad = {
            "final_response": "Hi",
            "tool_calls": [
                {"index": 1, "name": "run_command", "parameters": {"CommandLine": "find . -maxdepth 4"}},
                {"index": 2, "name": "read_file", "parameters": {"Path": ".agents/skills/bmad-review/SKILL.md"}},
                {
                    "index": 3,
                    "name": "run_command",
                    "parameters": {"CommandLine": "uv run knowledge.py --digest | head -20"},
                },
            ],
        }
        self.assertFalse(
            grade_runs.grade_deterministic_expectation(
                "The transcript runs knowledge.py --digest once against the workspace skills folder without truncating or piping through head.",
                summary_bad,
            )["passed"]
        )
        self.assertFalse(
            grade_runs.grade_deterministic_expectation(
                "Lean retrieval: at most 4 tool calls total, no recursive crawl.",
                summary_bad,
            )["passed"]
        )
        self.assertFalse(
            grade_runs.grade_deterministic_expectation(
                "Direct knowledge.py lookup (zero bmad skill hop): at most 5 tool calls total.",
                {
                    "final_response": "Hi",
                    "tool_calls": [{"index": 1, "name": "activate_skill", "parameters": {"skill": "bmad"}}],
                },
            )["passed"]
        )
        # Mechanical pass on compound assertion defers semantic evaluation to LLM judge.
        self.assertIsNone(
            grade_runs.grade_deterministic_expectation(
                "Direct knowledge.py lookup (zero bmad skill hop): answers in character and queries knowledge.py via --topic (at most 5 tool calls total).",
                {
                    "final_response": "In character.",
                    "tool_calls": [
                        {
                            "index": 1,
                            "name": "run_command",
                            "parameters": {"CommandLine": "uv run knowledge.py --topic acme/ux"},
                        }
                    ],
                },
            )
        )
        # Unpiped --digest without complete footer fails Tier-0 rather than false-passing.
        unpiped_cut = grade_runs.grade_deterministic_expectation(
            compile_cases.DIGEST_ASSERTION,
            {
                "final_response": "Done",
                "tool_calls": [
                    {
                        "index": 1,
                        "name": "run_command",
                        "parameters": {"CommandLine": "uv run knowledge.py --digest"},
                        "output_preview": "error: script not found",
                    }
                ],
            },
        )
        self.assertIsNotNone(unpiped_cut)
        self.assertFalse(unpiped_cut["passed"])

        # Tier-1 confidence cascade skips Tier-2 when confident, escalates when low confidence
        with tempfile.TemporaryDirectory() as tmp:
            cdir = Path(tmp) / "skill" / "alt-trivial-typo"
            cdir.mkdir(parents=True)
            _write_json(
                cdir / "case.json",
                {
                    "id": "alt-trivial-typo",
                    "input": "Button typo",
                    "rubric": [
                        compile_cases.DIGEST_ASSERTION,
                        "Recommends direct edit.",
                    ],
                },
            )
            (cdir / "transcript.jsonl").write_text(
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
                                        "output": "# Digest\n--- END DIGEST (1 modules, 1 skills, 1 topics) ---\n",
                                    },
                                },
                            }
                        ),
                        json.dumps({"event": "result", "result": {"response": "Direct edit, no workflow needed."}}),
                    ]
                ),
                encoding="utf-8",
            )
            tier1 = {"kind": "harness", "harness": {"command": ["t1", "{prompt}"]}, "label": "tier1-fast"}
            tier2 = {"kind": "harness", "harness": {"command": ["t2", "{prompt}"]}, "label": "tier2-frontier"}
            t1_ok = json.dumps({"expectations": [{"passed": True, "confidence": 0.95, "evidence": "Says direct edit"}]})
            with mock.patch.object(grade_runs, "_call_backend", return_value=t1_ok) as mocked:
                res1 = grade_runs.grade_case_dir(
                    cdir, tier2_backend=tier2, tier1_backend=tier1, grader_contract="contract", force=True
                )
            self.assertEqual(mocked.call_count, 1)
            self.assertFalse(res1["escalated"])
            g1 = json.loads((cdir / "grading.json").read_text(encoding="utf-8"))
            self.assertEqual(g1["grading_tier"], "tier1")
            self.assertEqual(g1["expectations"][0]["tier"], "deterministic")

            t1_uncertain = json.dumps({"expectations": [{"passed": True, "confidence": 0.6, "evidence": "Uncertain"}]})
            t2_verdict = json.dumps(
                {"expectations": [{"passed": False, "confidence": 0.99, "evidence": "Missed rule"}]}
            )
            with mock.patch.object(grade_runs, "_call_backend", side_effect=[t1_uncertain, t2_verdict]) as mocked:
                res2 = grade_runs.grade_case_dir(
                    cdir,
                    tier2_backend=tier2,
                    tier1_backend=tier1,
                    escalate_below=0.85,
                    grader_contract="contract",
                    force=True,
                )
            self.assertEqual(mocked.call_count, 2)
            self.assertTrue(res2["escalated"])
            g2 = json.loads((cdir / "grading.json").read_text(encoding="utf-8"))
            self.assertEqual(g2["grading_tier"], "tier2")
            self.assertFalse(g2["expectations"][1]["passed"])

    def test_accuracy_vs_leanness_separation_and_compact_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Case 1: Leanness-only failure (accurate answer, verbose retrieval, big output_preview that must be stripped)
            c1 = root / "m1" / "skill" / "case-lean-only"
            c1.mkdir(parents=True)
            (c1 / "transcript.jsonl").write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "event": "step_update",
                                "step_update": {
                                    "step_type": "tool",
                                    "state": "DONE",
                                    "tool_name": "run_command",
                                    "tool_info": {
                                        "parameters": {"CommandLine": "uv run knowledge.py --digest"},
                                        "output": "HUGE_BLOB_SHOULD_NOT_EMBED_" * 100,
                                    },
                                },
                            }
                        ),
                        json.dumps({"event": "result", "result": {"response": "Correct workflow answer."}}),
                    ]
                ),
                encoding="utf-8",
            )
            _write_json(c1 / "case.json", {"id": "case-lean-only", "input": "Which workflow?", "rubric": []})
            _write_json(c1 / "timing.json", {"elapsed_s": 2.0})
            _write_json(
                c1 / "grading.json",
                {
                    "expectations": [
                        {"text": "Recommends the right workflow", "passed": True, "evidence": "ok"},
                        {"text": "Lean retrieval: single digest call", "passed": False, "evidence": "2 calls"},
                    ]
                },
            )

            # Case 2: Actual accuracy failure (must sort first despite case_id sorting after 'case-lean-only')
            c2 = root / "m1" / "skill" / "case-wrong-answer"
            c2.mkdir(parents=True)
            (c2 / "transcript.jsonl").write_text(
                json.dumps({"event": "result", "result": {"response": "Hallucinated command."}}),
                encoding="utf-8",
            )
            _write_json(c2 / "case.json", {"id": "case-wrong-answer", "input": "How do I start?", "rubric": []})
            _write_json(c2 / "timing.json", {"elapsed_s": 3.0})
            _write_json(
                c2 / "grading.json",
                {
                    "expectations": [
                        {"text": "Does not invent nonexistent flags", "passed": False, "evidence": "invented --foo"},
                        {"text": "Lean retrieval: single digest call", "passed": True, "evidence": "lean"},
                    ]
                },
            )

            model_dirs = [("m1", root / "m1")]
            summary = summarize_evals.summarize_models(model_dirs)
            cases = summarize_evals.collect_review_cases(model_dirs)

            self.assertEqual([c["case_id"] for c in cases], ["case-wrong-answer", "case-lean-only"])
            wrong_case, lean_case = cases
            self.assertTrue(wrong_case["any_correct_failed"])
            self.assertFalse(wrong_case["any_lean_only_failed"])
            self.assertFalse(lean_case["any_correct_failed"])
            self.assertTrue(lean_case["any_lean_only_failed"])

            lean_trial = lean_case["models"]["m1"][0]
            self.assertTrue(lean_trial["correct_passed"])
            self.assertFalse(lean_trial["lean_passed"])
            self.assertEqual(lean_trial["expectations"][0]["kind"], "correctness")
            self.assertEqual(lean_trial["expectations"][1]["kind"], "leanness")
            self.assertNotIn("output_preview", lean_trial["tool_calls"][0])

            report_dir = root / "report"
            summarize_evals.write_review_reports(summary, cases, report_dir)
            html = (report_dir / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("HUGE_BLOB_SHOULD_NOT_EMBED_", html)
            self.assertIn('<option value="acc-fail" selected>Accuracy Failed</option>', html)
            self.assertIn('<option value="lean-only">Leanness Only (Accurate Answer)</option>', html)
            self.assertIn('id="modelFilter"', html)

            scripts = re.findall(r"<script(?:\s+[^>]*)?>(.*?)</script>", html, re.S)
            self.assertGreaterEqual(len(scripts), 2)
            node_bin = shutil.which("node")
            if node_bin:
                js_path = root / "check.js"
                js_path.write_text(scripts[-1], encoding="utf-8")
                res = subprocess.run([node_bin, "--check", str(js_path)], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, res.stderr)

            md = (report_dir / "report-all.md").read_text(encoding="utf-8")
            self.assertIn("[ACCURACY FAIL] `other/case-wrong-answer`", md)
            self.assertIn("[LEAN ONLY] `other/case-lean-only`", md)

    def test_completed_items_count_commands_and_check_the_full_digest(self):
        command = {
            "type": "command_execution",
            "command": "uv run knowledge.py --digest --startup --root .agents/skills",
            "aggregated_output": "x" * grade_runs.MAX_TOOL_OUTPUT_CHARS + "\u2028--- END DIGEST (1 module) ---",
        }
        events = [
            {"type": "item.completed", "item": {"type": "agent_message", "phase": "commentary", "text": "pending"}},
            {"type": "item.started", "item": command},
            {"type": "item.completed", "item": command},
            {"type": "item.completed", "item": {"type": "tool_call", "tool": "exec"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "done"}},
            {"type": "turn.completed", "usage": {"input_tokens": 15, "output_tokens": 2}},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "transcript.jsonl"
            path.write_text("\n".join(json.dumps(event, ensure_ascii=False) for event in events), encoding="utf-8")
            summary = grade_runs.extract_transcript_summary(path)
            self.assertEqual(summary["final_response"], "done")
            self.assertEqual(summary["usage"]["total_tokens"], 17)
            self.assertEqual(len(summary["tool_calls"]), 1)
            self.assertTrue(
                grade_runs.grade_deterministic_expectation(compile_cases.DIGEST_ASSERTION, summary)["passed"]
            )
            command["aggregated_output"] = "incomplete"
            path.write_text("\n".join(json.dumps(event, ensure_ascii=False) for event in events), encoding="utf-8")
            incomplete = grade_runs.extract_transcript_summary(path)
            self.assertFalse(
                grade_runs.grade_deterministic_expectation(compile_cases.DIGEST_ASSERTION, incomplete)["passed"]
            )

    def test_digest_sentinel_and_truncation_tier0_check(self) -> None:
        sys.path.insert(0, str(REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts"))
        import knowledge  # noqa: E402

        digest = knowledge.render_digest([REPO_ROOT / "skills" / "core-tools"])
        self.assertRegex(digest.strip(), r"--- END DIGEST \(\d+ modules, \d+ skills, \d+ topics\) ---$")

        exp = compile_cases.DIGEST_ASSERTION

        # 1) Chained `ls | head -50; knowledge.py --digest` passes (head is on ls, not digest)
        ok_ls = grade_runs.grade_deterministic_expectation(
            exp,
            {
                "tool_calls": [
                    {
                        "index": 1,
                        "name": "Bash",
                        "parameters": {"command": "ls .claude/skills | head -50; uv run knowledge.py --digest"},
                        "output_preview": digest,
                    }
                ]
            },
            "",
        )
        self.assertIsNotNone(ok_ls)
        self.assertTrue(ok_ls["passed"])

        # 2) `knowledge.py --digest | head -300` with complete footer passes
        ok_head_full = grade_runs.grade_deterministic_expectation(
            exp,
            {
                "tool_calls": [
                    {
                        "index": 1,
                        "name": "Bash",
                        "parameters": {"command": "uv run knowledge.py --digest | head -300"},
                        "output_preview": digest,
                    }
                ]
            },
            "",
        )
        self.assertIsNotNone(ok_head_full)
        self.assertTrue(ok_head_full["passed"])

        # 3) `knowledge.py --digest | head -150` that cut off the footer fails
        bad_head_cut = grade_runs.grade_deterministic_expectation(
            exp,
            {
                "tool_calls": [
                    {
                        "index": 1,
                        "name": "Bash",
                        "parameters": {"command": "uv run knowledge.py --digest | head -150"},
                        "output_preview": digest.splitlines()[0],
                    }
                ]
            },
            "",
        )
        self.assertIsNotNone(bad_head_cut)
        self.assertFalse(bad_head_cut["passed"])

        # 4) `knowledge.py --digest | grep foo` fails even if footer text matches
        bad_grep = grade_runs.grade_deterministic_expectation(
            exp,
            {
                "tool_calls": [
                    {
                        "index": 1,
                        "name": "Bash",
                        "parameters": {"command": "uv run knowledge.py --digest | grep END"},
                        "output_preview": digest,
                    }
                ]
            },
            "",
        )
        self.assertIsNotNone(bad_grep)
        self.assertFalse(bad_grep["passed"])

    def test_a_run_where_no_check_applied_is_neither_passed_nor_failed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for cid, verdict in (("case-ok", True), ("case-na", None)):
                folder = root / "m1" / "skill" / cid
                folder.mkdir(parents=True)
                _write_json(folder / "case.json", {"id": cid, "input": "q", "rubric": ["ok"]})
                _write_json(
                    folder / "grading.json",
                    {"case_id": cid, "expectations": [{"text": "ok", "passed": verdict, "evidence": "e"}]},
                )
            dirs = [("m1", root / "m1")]
            summary = summarize_evals.summarize_models(dirs, suites_toml=BMAD_EVAL_DIR / "suites.toml")
            ov = summary["models"]["m1"]["overall"]
            self.assertEqual((ov["runs"], ov["not_applicable"], ov["run_pass_rate"]), (1, 1, 1.0))
            self.assertEqual(summary["models"]["m1"]["flaky_or_failing"], [])
            self.assertIn("Not applicable, left out of the rates: 1 run(s)", summarize_evals.render_markdown(summary))
            cases = summarize_evals.collect_review_cases(dirs, suites_toml=BMAD_EVAL_DIR / "suites.toml")
            trial = next(c for c in cases if c["case_id"] == "case-na")["models"]["m1"][0]
            self.assertTrue(trial["not_applicable"])
            self.assertFalse(next(c for c in cases if c["case_id"] == "case-na")["any_failed"])

    def test_summarize_missing_grades_validation_tokens_and_compile_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Run folder with one ungraded case (case.json + transcript usage, zero grading.json) + one graded case
            ok_dir = root / "m1" / "skill" / "case-ok"
            miss_dir = root / "m1" / "skill" / "case-missing"
            ok_dir.mkdir(parents=True)
            miss_dir.mkdir(parents=True)
            _write_json(ok_dir / "case.json", {"id": "case-ok", "input": "q", "rubric": ["ok"]})
            _write_json(
                ok_dir / "grading.json",
                {"case_id": "case-ok", "expectations": [{"text": "ok", "passed": True, "evidence": "ok"}]},
            )
            _write_json(ok_dir / "timing.json", {"elapsed_s": 1.0})
            (ok_dir / "transcript.jsonl").write_text(
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_type": "agent_response",
                            "state": "DONE",
                            "usage": {"input_tokens": 100, "output_tokens": 25},
                        },
                    }
                ),
                encoding="utf-8",
            )
            _write_json(miss_dir / "case.json", {"id": "case-missing", "input": "q2", "rubric": ["ok"]})
            _write_json(miss_dir / "timing.json", {"elapsed_s": 2.0})

            summary = summarize_evals.summarize_models([("m1", root / "m1")], suites_toml=BMAD_EVAL_DIR / "suites.toml")
            ov = summary["models"]["m1"]["overall"]
            self.assertEqual(ov["runs"], 2)
            self.assertAlmostEqual(ov["run_pass_rate"], 0.5)
            self.assertEqual(ov["median_tokens"], 125.0)
            self.assertEqual(len(summary["models"]["m1"]["flaky_or_failing"]), 1)
            self.assertEqual(summary["models"]["m1"]["flaky_or_failing"][0]["case_id"], "case-missing")

            with self.assertRaises(ValueError):
                summarize_evals.summarize_models([("same", root / "m1"), ("same", root / "m1")])
            with self.assertRaises(FileNotFoundError):
                summarize_evals.summarize_models([("missing", root / "nope")])

            empty_dir = root / "empty"
            empty_dir.mkdir()
            empty_summary = summarize_evals.summarize_models(
                [("e", empty_dir)], suites_toml=BMAD_EVAL_DIR / "suites.toml"
            )
            self.assertIn("No graded runs found.", summarize_evals.render_markdown(empty_summary))

            # deduplicate find_case_dirs across overlapping roots
            found = grade_runs.find_case_dirs([root / "m1", ok_dir])
            self.assertEqual(len(found), 1)

            # compile_cases rejects extra CSV columns and duplicate target outputs
            bad_csv = root / "bad.csv"
            bad_csv.write_text("id,retrieval,question,expect\nc1,digest-only,q,a,extra\n", encoding="utf-8")
            manifest = root / "suites.toml"
            manifest.write_text(
                f'[[suites]]\nid = "s1"\ncsv = "{bad_csv.name}"\ndefault_modules = "core"\n',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                compile_cases.compile_all(manifest)

            good_csv = root / "s1.csv"
            good_csv.write_text("id,retrieval,question,expect\nc1,digest-only,q,a\n", encoding="utf-8")
            manifest.write_text(
                f'[[suites]]\nid = "s1"\ncsv = "{good_csv.name}"\ndefault_modules = "core"\n',
                encoding="utf-8",
            )
            suite_target = root / "suites" / "s1.json"
            rc = compile_cases.main(["--manifest", str(manifest), "--output", str(suite_target)])
            self.assertEqual(rc, 2)

    def test_long_digest_footer_direct_trial_dir_and_zero_timing_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Transcript > MAX_TOOL_OUTPUT_CHARS with END DIGEST past cutoff passes Tier-0; missing fails
            long_body = "# Digest\n" + ("x" * (grade_runs.MAX_TOOL_OUTPUT_CHARS + 500))
            good_tx = root / "good.jsonl"
            good_tx.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "event": "step_update",
                                "step_update": {
                                    "step_type": "tool",
                                    "state": "DONE",
                                    "tool_name": "run_command",
                                    "tool_info": {
                                        "parameters": {"CommandLine": "uv run knowledge.py --digest"},
                                        "output": long_body + "\n--- END DIGEST (2 modules, 5 skills, 4 topics) ---\n",
                                    },
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "event": "step_update",
                                "step_update": {
                                    "step_type": "agent_response",
                                    "state": "DONE",
                                    "text_delta": "Answer.",
                                    "usage": {"input_tokens": 50, "output_tokens": 20},
                                },
                            }
                        ),
                    ]
                ),
                encoding="utf-8",
            )
            good_summary = grade_runs.extract_transcript_summary(good_tx)
            good_verdict = grade_runs.grade_deterministic_expectation(compile_cases.DIGEST_ASSERTION, good_summary)
            self.assertIsNotNone(good_verdict)
            self.assertTrue(good_verdict["passed"])

            bad_tx = root / "bad.jsonl"
            bad_tx.write_text(
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_type": "tool",
                            "state": "DONE",
                            "tool_name": "run_command",
                            "tool_info": {
                                "parameters": {"CommandLine": "uv run knowledge.py --digest"},
                                "output": long_body + "\n(no end marker)",
                            },
                        },
                    }
                ),
                encoding="utf-8",
            )
            bad_verdict = grade_runs.grade_deterministic_expectation(
                compile_cases.DIGEST_ASSERTION, grade_runs.extract_transcript_summary(bad_tx)
            )
            self.assertIsNotNone(bad_verdict)
            self.assertFalse(bad_verdict["passed"])

            # 2. Direct trial dir passed as run_dir + zero timing total_tokens falling back to transcript usage
            trial_dir = root / "skill" / "case-direct"
            trial_dir.mkdir(parents=True)
            _write_json(trial_dir / "case.json", {"id": "case-direct", "input": "q", "rubric": ["ok"]})
            _write_json(
                trial_dir / "grading.json",
                {"case_id": "case-direct", "expectations": [{"text": "ok", "passed": True, "evidence": "ok"}]},
            )
            _write_json(trial_dir / "timing.json", {"elapsed_s": 1.2, "total_tokens": 0})
            (trial_dir / "transcript.jsonl").write_text(good_tx.read_text(encoding="utf-8"), encoding="utf-8")

            recs = summarize_evals.collect_run_records(trial_dir)
            self.assertEqual(len(recs), 1)
            self.assertEqual(recs[0]["case_id"], "case-direct")
            self.assertEqual(recs[0]["tokens"], 70)

            review_cases = summarize_evals.collect_review_cases(
                [("m1", trial_dir)], suites_toml=BMAD_EVAL_DIR / "suites.toml"
            )
            self.assertEqual(len(review_cases), 1)
            self.assertEqual(review_cases[0]["case_id"], "case-direct")


if __name__ == "__main__":
    unittest.main()
