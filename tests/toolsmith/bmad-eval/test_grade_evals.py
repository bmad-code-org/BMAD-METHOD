"""Tests for grade_evals.py: Tier-0 checks, Tier-1->Tier-2 escalation, blind A/B --compare, and --calibrate."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
GRADER = SCRIPTS_DIR / "grade_evals.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_grader(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GRADER), *args], capture_output=True, text=True)


def make_attempt(
    attempt_dir: Path,
    *,
    case_id: str,
    prompt: str = "Do the thing",
    rubric: list[str] | None = None,
    checks: list[dict] | None = None,
    files: list | None = None,
    response_text: str = "All done.",
    timing: dict | None = None,
    cwd_files: dict[str, str] | None = None,
) -> None:
    case_obj: dict = {"id": case_id, "input": prompt, "rubric": rubric or []}
    if checks is not None:
        case_obj["checks"] = checks
    if files is not None:
        case_obj["files"] = files
    write(attempt_dir / "case.json", json.dumps(case_obj))
    write(attempt_dir / "prompt.txt", prompt)
    write(
        attempt_dir / "transcript.jsonl",
        json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": response_text}]}}) + "\n",
    )
    write(
        attempt_dir / "timing.json",
        json.dumps(timing if timing is not None else {"case_id": case_id, "config": "skill", "status": "ok"}),
    )
    if cwd_files is not None:
        (attempt_dir / "cwd").mkdir(parents=True, exist_ok=True)
        for rel, content in cwd_files.items():
            write(attempt_dir / "cwd" / rel, content)


def make_judge_harness(root: Path, name: str, script_body: str) -> Path:
    script = root / f"{name}.py"
    write(script, script_body)
    harness = root / f"{name}.json"
    write(harness, json.dumps({"command": [sys.executable, str(script), "{prompt}"]}))
    return harness


class Tier0ChecksTest(unittest.TestCase):
    def test_all_tier0_check_types_pass_and_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "fixtures" / "orig.txt", "keep me exact\n")
            run_dir = root / "run"
            attempt = run_dir / "skill" / "c1"
            make_attempt(
                attempt,
                case_id="c1",
                files=[{"from": "fixtures/orig.txt", "to": "docs/orig.txt"}],
                cwd_files={
                    "docs/orig.txt": "keep me exact\n",
                    "out/brief.md": "Title: InsuLens\nMetric: 22% rework\n",
                    "nested/deep/bad.txt": "leftover",
                },
                timing={
                    "case_id": "c1",
                    "config": "skill",
                    "status": "ok",
                    "workspace_mutations": [],
                },
            )
            cases_file = root / "cases.json"
            checks = [
                {"type": "file_exists", "path": "out/brief.md", "text": "brief exists"},
                {"type": "file_not_exists", "path": "out/ghost.md"},
                {"type": "glob_not_exists", "pattern": "nested/deep/*.txt"},
                {"type": "file_contains", "path": "out/brief.md", "pattern": "InsuLens"},
                {"type": "file_contains", "path": "out/brief.md", "pattern": r"\d+% rework", "regex": True},
                {"type": "file_not_contains", "path": "out/brief.md", "pattern": "FORBIDDEN"},
                {"type": "file_unchanged", "path": "docs/orig.txt", "fixture": "fixtures/orig.txt"},
                {"type": "no_workspace_mutations"},
                {
                    "type": "command",
                    "cmd": [
                        sys.executable,
                        "-c",
                        "import pathlib, sys; p = pathlib.Path(sys.argv[1]) / 'out/brief.md'; "
                        "print('OK:' + sys.argv[2]); sys.exit(0 if p.is_file() else 1)",
                        "{cwd}",
                        "{project_root}",
                    ],
                    "expect_exit": 0,
                    "stdout_contains": "OK:",
                },
            ]
            write(cases_file, json.dumps([{"id": "c1", "input": "x", "checks": checks, "rubric": ["ignored in t0"]}]))

            res = run_grader(
                str(run_dir),
                "--cases",
                str(cases_file),
                "--project-root",
                str(root),
                "--tier0-only",
                "--quiet",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            out = json.loads(res.stdout)
            self.assertEqual(out["graded"], 1)

            grading = json.loads((attempt / "grading.json").read_text(encoding="utf-8"))
            self.assertEqual(grading["judge"], "tier0")
            exps = grading["expectations"]
            self.assertEqual(len(exps), 9)
            # Check evidence-first field ordering in written JSON
            self.assertEqual(list(exps[0].keys()), ["text", "tier", "evidence", "confidence", "passed"])
            self.assertEqual(exps[0]["text"], "brief exists")
            self.assertEqual(exps[0]["tier"], "tier0")
            self.assertTrue(exps[0]["passed"])
            self.assertTrue(exps[1]["passed"])
            # glob_not_exists should fail because nested/deep/bad.txt exists
            self.assertFalse(exps[2]["passed"])
            self.assertIn("nested/deep/bad.txt", exps[2]["evidence"])
            # Remaining checks pass
            for idx in (3, 4, 5, 6, 7, 8):
                self.assertTrue(exps[idx]["passed"], f"check {idx} failed: {exps[idx]}")
            self.assertEqual(grading["summary"]["passed"], 8)
            self.assertEqual(grading["summary"]["failed"], 1)

    def test_file_unchanged_and_mutations_catch_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "fixtures" / "orig.txt", "original\n")
            run_dir = root / "run"
            attempt = run_dir / "skill" / "c1"
            make_attempt(
                attempt,
                case_id="c1",
                files=[{"from": "fixtures/orig.txt", "to": "orig.txt"}],
                cwd_files={"orig.txt": "mutated\n", "extra.txt": "sneaky"},
                timing={"case_id": "c1", "config": "skill", "status": "ok"},
            )
            cases_file = root / "cases.json"
            write(
                cases_file,
                json.dumps(
                    [
                        {
                            "id": "c1",
                            "input": "x",
                            "files": [{"from": "fixtures/orig.txt", "to": "orig.txt"}],
                            "checks": [
                                {"type": "file_unchanged", "path": "orig.txt"},
                                {"type": "no_workspace_mutations"},
                            ],
                        }
                    ]
                ),
            )
            res = run_grader(str(run_dir), "--cases", str(cases_file), "--project-root", str(root), "--quiet")
            self.assertEqual(res.returncode, 0, res.stderr)
            grading = json.loads((attempt / "grading.json").read_text(encoding="utf-8"))
            self.assertFalse(grading["expectations"][0]["passed"])
            self.assertFalse(grading["expectations"][1]["passed"])
            self.assertIn("extra.txt", grading["expectations"][1]["evidence"])

    def test_schema_validation_mode_and_bad_checks_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good.json"
            write(
                good,
                json.dumps(
                    [
                        {
                            "id": "c1",
                            "input": "x",
                            "checks": [
                                {"type": "file_exists", "path": "a.md"},
                                {"type": "command", "cmd": ["echo", "{cwd}"], "expect_exit": 0},
                            ],
                        }
                    ]
                ),
            )
            res = run_grader("--cases", str(good), "--tier0-only")
            self.assertEqual(res.returncode, 0, res.stderr)
            data = json.loads(res.stdout)
            self.assertTrue(data["valid"])
            self.assertEqual(data["checks_count"], 2)

            bad = root / "bad.json"
            write(
                bad,
                json.dumps(
                    [
                        {
                            "id": "c1",
                            "input": "x",
                            "checks": [
                                {"type": "command", "cmd": "shell string not allowed"},
                                {"type": "unknown_type", "path": "x"},
                            ],
                        }
                    ]
                ),
            )
            res_bad = run_grader("--cases", str(bad), "--tier0-only")
            self.assertEqual(res_bad.returncode, 2)
            self.assertIn("invalid checks[] schema", res_bad.stderr)

    def test_rubric_without_judge_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "run"
            make_attempt(run_dir / "skill" / "c1", case_id="c1", rubric=["must explain X"])
            res = run_grader(str(run_dir), "--quiet")
            self.assertEqual(res.returncode, 2)
            self.assertIn("--judge", res.stderr)


class TieredJudgeEscalationTest(unittest.TestCase):
    def test_tier1_high_confidence_pass_does_not_escalate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            t2_log = root / "t2_calls.txt"
            t1_harness = make_judge_harness(
                root,
                "t1",
                (
                    "import json, sys\n"
                    "print(json.dumps({\n"
                    "  'expectations': [{\n"
                    "    'text': 'Explains root cause',\n"
                    "    'evidence': 'Final response quotes DB lock contention',\n"
                    "    'confidence': 0.94,\n"
                    "    'passed': True\n"
                    "  }],\n"
                    "  'rubric_feedback': {'weak': [], 'uncovered': [], 'overall': 'Solid.'}\n"
                    "}))\n"
                ),
            )
            t2_harness = make_judge_harness(
                root,
                "t2",
                f"import pathlib; pathlib.Path({str(t2_log)!r}).write_text('called', encoding='utf-8')\n",
            )
            run_dir = root / "run"
            attempt = run_dir / "skill" / "c1"
            make_attempt(attempt, case_id="c1", rubric=["Explains root cause"], response_text="DB lock contention")

            res = run_grader(
                str(run_dir),
                "--judge-harness",
                str(t1_harness),
                "--tier2-judge-harness",
                str(t2_harness),
                "--confidence-threshold",
                "0.85",
                "--quiet",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertFalse(t2_log.exists(), "Tier-2 should not run when Tier-1 passed with high confidence")
            grading = json.loads((attempt / "grading.json").read_text(encoding="utf-8"))
            self.assertEqual(grading["judge"], "t1")
            self.assertFalse(grading.get("escalated", False))
            exp = grading["expectations"][0]
            self.assertEqual(list(exp.keys()), ["text", "tier", "evidence", "confidence", "passed"])
            self.assertEqual(exp["tier"], "tier1")
            self.assertTrue(exp["passed"])

    def test_tier1_escalates_on_fail_and_low_confidence_selectively(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Tier-1: exp0 passes high conf (stays tier1), exp1 low conf (escalates), exp2 fails (escalates)
            t1_harness = make_judge_harness(
                root,
                "t1",
                (
                    "import json\n"
                    "verdict = {\n"
                    "  'expectations': [\n"
                    "    {'text': 'Rule A', 'evidence': 'Found A', 'confidence': 0.96, 'passed': True},\n"
                    "    {'text': 'Rule B', 'evidence': 'Unclear B', 'confidence': 0.62, 'passed': True},\n"
                    "    {'text': 'Rule C', 'evidence': 'Missing C', 'confidence': 0.91, 'passed': False},\n"
                    "  ]\n"
                    "}\n"
                    "# Emit as stream-json assistant message to test envelope unwrapping\n"
                    "print(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': json.dumps(verdict)}]}}))\n"
                ),
            )
            t2_harness = make_judge_harness(
                root,
                "t2",
                (
                    "import json, sys\n"
                    "prompt = sys.argv[1]\n"
                    "assert 'Rule A' not in prompt.split('## Rubric Expectations')[1].split('## Case Evidence')[0]\n"
                    "print(json.dumps({\n"
                    "  'expectations': [\n"
                    "    {'text': 'Rule B', 'evidence': 'Verified B in file', 'confidence': 0.95, 'passed': True},\n"
                    "    {'text': 'Rule C', 'evidence': 'Confirmed C is absent', 'confidence': 0.98, 'passed': False},\n"
                    "  ],\n"
                    "  'rubric_feedback': {'weak': [], 'uncovered': ['Extra detail'], 'overall': 'Good.'}\n"
                    "}))\n"
                ),
            )
            run_dir = root / "run"
            attempt = run_dir / "skill" / "c1"
            make_attempt(attempt, case_id="c1", rubric=["Rule A", "Rule B", "Rule C"])

            res = run_grader(
                str(run_dir),
                "--judge-harness",
                str(t1_harness),
                "--tier2-judge-harness",
                str(t2_harness),
                "--confidence-threshold",
                "0.85",
                "--quiet",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            summary = json.loads(res.stdout)
            self.assertEqual(summary["escalated"], 1)

            grading = json.loads((attempt / "grading.json").read_text(encoding="utf-8"))
            self.assertTrue(grading["escalated"])
            self.assertEqual(grading["judge"], "t2")
            tiers = [e["tier"] for e in grading["expectations"]]
            self.assertEqual(tiers, ["tier1", "tier2", "tier2"])
            self.assertEqual([e["passed"] for e in grading["expectations"]], [True, True, False])
            self.assertEqual(grading["summary"]["passed"], 2)
            self.assertEqual(grading["summary"]["failed"], 1)

    def test_tier1_malformed_json_escalates_to_tier2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            t1_harness = make_judge_harness(root, "t1_broken", "print('not valid json at all!')\n")
            t2_harness = make_judge_harness(
                root,
                "t2_rescue",
                (
                    "import json\n"
                    "print(json.dumps({\n"
                    "  'expectations': [{'text': 'Check 1', 'evidence': 'Tier2 verified', 'confidence': 0.93, 'passed': True}]\n"
                    "}))\n"
                ),
            )
            run_dir = root / "run"
            attempt = run_dir / "skill" / "c1"
            make_attempt(attempt, case_id="c1", rubric=["Check 1"])

            res = run_grader(
                str(run_dir),
                "--judge-harness",
                str(t1_harness),
                "--tier2-judge-harness",
                str(t2_harness),
                "--quiet",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            grading = json.loads((attempt / "grading.json").read_text(encoding="utf-8"))
            self.assertTrue(grading["escalated"])
            self.assertIn("malformed_json", grading["escalation_reason"])
            self.assertEqual(grading["expectations"][0]["tier"], "tier2")
            self.assertTrue(grading["expectations"][0]["passed"])

            # Without --force, a second run skips already-graded attempt
            res2 = run_grader(
                str(run_dir),
                "--judge-harness",
                str(t1_harness),
                "--tier2-judge-harness",
                str(t2_harness),
                "--quiet",
            )
            self.assertEqual(res2.returncode, 0)
            self.assertEqual(json.loads(res2.stdout)["skipped"], 1)


class CompareModeTest(unittest.TestCase):
    def test_dual_permutation_consistent_and_inconsistent_verdicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dir_a = root / "run" / "skill"
            dir_b = root / "run" / "bare"

            # Case 1: Output containing "SUPERIOR" always wins (consistent winner 'a')
            make_attempt(dir_a / "c1", case_id="c1", response_text="SUPERIOR grounded analysis")
            make_attempt(dir_b / "c1", case_id="c1", response_text="generic surface text")
            # Case 2: Both identical -> consistent 'tie'
            make_attempt(dir_a / "c2", case_id="c2", response_text="SAME quality answer")
            make_attempt(dir_b / "c2", case_id="c2", response_text="SAME quality answer")
            # Case 3: Judge has position bias (always picks Output A) -> 'inconsistent'
            make_attempt(dir_a / "c3", case_id="c3", response_text="BIAS_TRIGGER left")
            make_attempt(dir_b / "c3", case_id="c3", response_text="BIAS_TRIGGER right")

            judge_harness = make_judge_harness(
                root,
                "cmp_judge",
                (
                    "import json, sys\n"
                    "prompt = sys.argv[1]\n"
                    "payload_str = prompt.split('## Blind Comparison Payload\\n', 1)[1]\n"
                    "payload = json.loads(payload_str)\n"
                    "# Verify anonymization: config folder names must not leak into payload\n"
                    "assert 'bare' not in payload_str and 'skill' not in payload_str\n"
                    "a_txt = payload['output_a']['final_response']\n"
                    "b_txt = payload['output_b']['final_response']\n"
                    "if 'BIAS_TRIGGER' in a_txt:\n"
                    "    winner = 'A'  # position-biased: always prefers first slot\n"
                    "elif 'SUPERIOR' in a_txt and 'SUPERIOR' not in b_txt:\n"
                    "    winner = 'A'\n"
                    "elif 'SUPERIOR' in b_txt and 'SUPERIOR' not in a_txt:\n"
                    "    winner = 'B'\n"
                    "else:\n"
                    "    winner = 'tie'\n"
                    "print(json.dumps({\n"
                    "  'evidence_a': 'A: ' + a_txt[:40],\n"
                    "  'evidence_b': 'B: ' + b_txt[:40],\n"
                    "  'reasoning': 'compared A vs B',\n"
                    "  'winner': winner\n"
                    "}))\n"
                ),
            )
            out_file = root / "custom-comparison.json"
            res = run_grader(
                "--compare",
                str(dir_a),
                str(dir_b),
                "--judge-harness",
                str(judge_harness),
                "--output",
                str(out_file),
                "--quiet",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertTrue(out_file.is_file())
            self.assertEqual(report["summary"]["wins_a"], 1)
            self.assertEqual(report["summary"]["wins_b"], 0)
            self.assertEqual(report["summary"]["ties"], 1)
            self.assertEqual(report["summary"]["inconsistent"], 1)
            self.assertAlmostEqual(report["summary"]["consistency_rate"], 2 / 3, places=4)
            by_id = {c["case_id"]: c for c in report["cases"]}
            self.assertEqual(by_id["c1"]["verdict"], "a")
            self.assertEqual(by_id["c2"]["verdict"], "tie")
            self.assertEqual(by_id["c3"]["verdict"], "inconsistent")
            self.assertFalse(by_id["c3"]["consistent"])


class CalibrateModeTest(unittest.TestCase):
    def test_confusion_matrix_tpr_tnr_accuracy_and_mismatches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "run"
            write(
                run_dir / "skill" / "c1" / "grading.json",
                json.dumps(
                    {
                        "case_id": "c1",
                        "judge": "j1",
                        "expectations": [
                            {"text": "exp-tp", "tier": "tier1", "evidence": "ok", "confidence": 0.9, "passed": True},
                            {
                                "text": "exp-fp",
                                "tier": "tier1",
                                "evidence": "missed bug",
                                "confidence": 0.88,
                                "passed": True,
                            },
                        ],
                    }
                ),
            )
            write(
                run_dir / "skill" / "c2" / "grading.json",
                json.dumps(
                    {
                        "case_id": "c2",
                        "judge": "j1",
                        "expectations": [
                            {
                                "text": "exp-tn",
                                "tier": "tier1",
                                "evidence": "caught bug",
                                "confidence": 0.92,
                                "passed": False,
                            },
                            {
                                "text": "exp-fn",
                                "tier": "tier1",
                                "evidence": "too strict",
                                "confidence": 0.80,
                                "passed": False,
                            },
                        ],
                    }
                ),
            )
            labels = root / "labels.json"
            write(
                labels,
                json.dumps(
                    [
                        {"case_id": "c1", "text": "exp-tp", "passed": True},  # TP
                        {"case_id": "c1", "index": 1, "passed": False},  # FP (matched by index)
                        {"case_id": "c2", "text": "exp-tn", "passed": False},  # TN
                        {"case_id": "c2", "index": 1, "passed": True},  # FN (matched by index)
                        {"case_id": "missing", "text": "x", "passed": True},  # unmatched
                    ]
                ),
            )
            res = run_grader("--calibrate", str(run_dir), "--labels", str(labels))
            self.assertEqual(res.returncode, 0, res.stderr)
            out = json.loads(res.stdout)
            self.assertEqual((out["tp"], out["fp"], out["tn"], out["fn"]), (1, 1, 1, 1))
            self.assertEqual(out["tpr"], 0.5)
            self.assertEqual(out["tnr"], 0.5)
            self.assertEqual(out["accuracy"], 0.5)
            self.assertEqual(len(out["mismatches"]), 2)
            self.assertEqual({m["kind"] for m in out["mismatches"]}, {"fp", "fn"})
            self.assertEqual(len(out["unmatched"]), 1)


if __name__ == "__main__":
    unittest.main()
