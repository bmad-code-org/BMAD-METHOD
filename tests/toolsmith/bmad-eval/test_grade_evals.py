"""Tests for grade_evals.py: Tier-0 checks, Tier-1->Tier-2 escalation, blind A/B --compare, and --calibrate."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
import grade_evals  # noqa: E402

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


class WorkspaceArtifactPreviewTest(unittest.TestCase):
    def test_5000_char_artifact_preserved_in_full_without_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            case_dir = Path(tmp) / "case"
            body = "HEADER-START\n" + ("section coaching line\n" * 240) + "FOOTER-END\n"
            self.assertGreater(len(body), 5000)
            write(case_dir / "cwd" / "doc-templates" / "template-review.md", body)
            write(case_dir / "cwd" / "SKILL.md", "# Skill\n" + ("rule\n" * 800) + "DELEGATE_END\n")
            write(case_dir / "cwd" / "customize.toml", "[menu]\n" + ("item = 'x'\n" * 280) + "QSR_END = true\n")

            artifacts = grade_evals.collect_workspace_artifacts(case_dir)
            by_path = {a["path"]: a for a in artifacts}
            self.assertEqual(by_path["doc-templates/template-review.md"]["preview"], body)
            self.assertIn("FOOTER-END", by_path["doc-templates/template-review.md"]["preview"])
            self.assertNotIn("[... truncated", by_path["doc-templates/template-review.md"]["preview"])
            self.assertIn("DELEGATE_END", by_path["SKILL.md"]["preview"])
            self.assertIn("QSR_END = true", by_path["customize.toml"]["preview"])

    def test_giant_file_preserves_head_and_tail_with_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            case_dir = Path(tmp) / "case"
            giant = "HEAD_MARKER\n" + ("x" * 30000) + "\nTAIL_MARKER\n"
            write(case_dir / "cwd" / "big-report.md", giant)

            artifacts = grade_evals.collect_workspace_artifacts(case_dir)
            self.assertEqual(len(artifacts), 1)
            preview = str(artifacts[0]["preview"])
            self.assertLessEqual(len(preview), grade_evals.MAX_ARTIFACT_PREVIEW_CHARS)
            self.assertTrue(preview.startswith("HEAD_MARKER\n"))
            self.assertTrue(preview.endswith("\nTAIL_MARKER\n"))
            self.assertRegex(preview, r"\[\.\.\. truncated \d+ chars \.\.\.\]")
            head_part, tail_part = preview.split("\n[... truncated ", 1)
            tail_body = tail_part.split(" ...]\n", 1)[1]
            # ~70% head / ~30% tail split
            ratio = len(head_part) / (len(head_part) + len(tail_body))
            self.assertAlmostEqual(ratio, 0.7, delta=0.05)

    def test_prioritizes_deliverables_over_binary_and_noise_and_respects_total_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            case_dir = Path(tmp) / "case"
            # Binary file (extension + NUL bytes)
            png_path = case_dir / "cwd" / "assets" / "logo.png"
            png_path.parent.mkdir(parents=True, exist_ok=True)
            png_path.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + b"\x00" * 500)
            # Extensionless binary file (detected via NUL byte)
            blob_path = case_dir / "cwd" / "a_blob"
            blob_path.write_bytes(b"ELF\x00\x01\x02\x03" * 200)
            # Noise / lockfile that sorts alphabetically before deliverable
            write(case_dir / "cwd" / "package-lock.json", "LOCK_HEAD\n" + ("L" * 12000) + "\nLOCK_TAIL")
            write(case_dir / "cwd" / "node_modules" / "pkg" / "index.js", "M" * 8000)
            # Giant deliverable + small deliverable
            write(case_dir / "cwd" / "a-giant.md", "G_HEAD\n" + ("G" * 20000) + "\nG_TAIL")
            small_body = "SMALL_HEAD\n" + ("S" * 1500) + "\nSMALL_TAIL"
            write(case_dir / "cwd" / "z-skill.md", small_body)

            artifacts = grade_evals.collect_workspace_artifacts(case_dir, max_file_chars=4000, max_total_chars=6000)
            paths = [a["path"] for a in artifacts]
            # Primary deliverables come before noise and binaries
            self.assertLess(paths.index("z-skill.md"), paths.index("package-lock.json"))
            self.assertLess(paths.index("package-lock.json"), paths.index("assets/logo.png"))

            by_path = {a["path"]: a for a in artifacts}
            # Small deliverable preserved in full despite giant sibling and lockfile
            self.assertEqual(by_path["z-skill.md"]["preview"], small_body)
            # Giant deliverable capped with head + tail
            self.assertTrue(str(by_path["a-giant.md"]["preview"]).startswith("G_HEAD\n"))
            self.assertTrue(str(by_path["a-giant.md"]["preview"]).endswith("\nG_TAIL"))
            # Binary files consume zero text budget and report metadata
            self.assertIn("<binary file,", str(by_path["assets/logo.png"]["preview"]))
            self.assertIn("<binary file,", str(by_path["a_blob"]["preview"]))
            # Remaining budget for noise is small, never exceeding total budget
            self.assertIn("[... truncated", str(by_path["package-lock.json"]["preview"]))

    def test_oversized_text_file_uses_head_tail_byte_sampling(self):
        with tempfile.TemporaryDirectory() as tmp:
            case_dir = Path(tmp) / "case"
            content = "START_BIG\n" + ("Z" * 10000) + "\nEND_BIG\n"
            write(case_dir / "cwd" / "huge.txt", content)
            with mock.patch.object(grade_evals, "MAX_TEXT_READ_BYTES", 2048):
                artifacts = grade_evals.collect_workspace_artifacts(case_dir, max_file_chars=1000)
            preview = str(artifacts[0]["preview"])
            self.assertLessEqual(len(preview), 1000)
            self.assertTrue(preview.startswith("START_BIG\n"))
            self.assertTrue(preview.endswith("\nEND_BIG\n"))
            self.assertRegex(preview, r"\[\.\.\. truncated ~\d+ bytes \.\.\.\]")

    def test_compare_and_grade_modes_preserve_5000_char_artifact_in_judge_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            body = "TOP_SECTION\n" + ("coaching detail line\n" * 240) + "BOTTOM_SENTINEL\n"
            self.assertGreater(len(body), 5000)
            dir_a = root / "run" / "skill"
            dir_b = root / "run" / "bare"
            make_attempt(dir_a / "c1", case_id="c1", rubric=["Contains bottom sentinel"], cwd_files={"doc.md": body})
            make_attempt(dir_b / "c1", case_id="c1", rubric=["Contains bottom sentinel"], cwd_files={"doc.md": "short"})

            grade_judge = make_judge_harness(
                root,
                "verify_full_grade",
                (
                    "import json, sys\n"
                    "prompt = sys.argv[1]\n"
                    "assert 'BOTTOM_SENTINEL' in prompt, 'bottom of 5000-char artifact was truncated!'\n"
                    "print(json.dumps({\n"
                    "  'expectations': [{'text': 'Contains bottom sentinel', 'evidence': 'BOTTOM_SENTINEL visible', 'confidence': 0.99, 'passed': True}]\n"
                    "}))\n"
                ),
            )
            res_a = run_grader(str(dir_a), "--judge-harness", str(grade_judge), "--quiet")
            self.assertEqual(res_a.returncode, 0, res_a.stderr)
            self.assertEqual(json.loads(res_a.stdout)["mean_pass_rate"], 1.0)

            cmp_judge = make_judge_harness(
                root,
                "verify_full_cmp",
                (
                    "import json, sys\n"
                    "prompt = sys.argv[1]\n"
                    "payload = json.loads(prompt.split('## Blind Comparison Payload\\n', 1)[1])\n"
                    "a_files = {f['path']: f['preview'] for f in payload['output_a']['workspace_files']}\n"
                    "b_files = {f['path']: f['preview'] for f in payload['output_b']['workspace_files']}\n"
                    "if 'BOTTOM_SENTINEL' in a_files.get('doc.md', ''):\n"
                    "    winner = 'A'\n"
                    "elif 'BOTTOM_SENTINEL' in b_files.get('doc.md', ''):\n"
                    "    winner = 'B'\n"
                    "else:\n"
                    "    raise AssertionError('BOTTOM_SENTINEL missing from compare payload')\n"
                    "print(json.dumps({'evidence_a': 'a', 'evidence_b': 'b', 'reasoning': 'found sentinel', 'winner': winner}))\n"
                ),
            )
            res_b = run_grader("--compare", str(dir_a), str(dir_b), "--judge-harness", str(cmp_judge), "--quiet")
            self.assertEqual(res_b.returncode, 0, res_b.stderr)
            self.assertEqual(json.loads(res_b.stdout)["summary"]["wins_a"], 1)


class JudgeGuidanceTests(unittest.TestCase):
    def test_auto_discovers_judge_md_beside_cases_for_grade_tier2_and_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            eval_dir = root / "evals" / "demo"
            cases_file = eval_dir / "cases.json"
            judge_md = eval_dir / "judge.md"
            write(
                cases_file,
                json.dumps([{"id": "c1", "input": "Moonshot this", "rubric": ["Breaks out of the incremental trap"]}]),
            )
            write(
                judge_md,
                "# Taste Calibration\n- FAIL (ask + 20% polish): SENTINEL_POLISH_BAD\n- PASS (true leap): SENTINEL_LEAP_GOOD\n",
            )
            dir_a = root / "run" / "skill"
            dir_b = root / "run" / "bare"
            make_attempt(dir_a / "c1", case_id="c1", response_text="Radical leap")
            make_attempt(dir_b / "c1", case_id="c1", response_text="Small tweak")

            tier1_judge = make_judge_harness(
                root,
                "t1_guidance",
                (
                    "import json, sys\n"
                    "prompt = sys.argv[1]\n"
                    "assert '## Skill-Specific Judge Guidance & Calibration Exemplars' in prompt\n"
                    "assert 'SENTINEL_POLISH_BAD' in prompt and 'SENTINEL_LEAP_GOOD' in prompt\n"
                    "print(json.dumps({\n"
                    "  'expectations': [{'text': 'Breaks out of the incremental trap', 'evidence': 'low conf', 'confidence': 0.6, 'passed': True}]\n"
                    "}))\n"
                ),
            )
            tier2_judge = make_judge_harness(
                root,
                "t2_guidance",
                (
                    "import json, sys\n"
                    "prompt = sys.argv[1]\n"
                    "assert 'SENTINEL_LEAP_GOOD' in prompt\n"
                    "print(json.dumps({\n"
                    "  'expectations': [{'text': 'Breaks out of the incremental trap', 'evidence': 'verified leap', 'confidence': 0.95, 'passed': True}]\n"
                    "}))\n"
                ),
            )
            res_grade = run_grader(
                str(dir_a),
                "--cases",
                str(cases_file),
                "--judge-harness",
                str(tier1_judge),
                "--tier2-judge-harness",
                str(tier2_judge),
                "--quiet",
            )
            self.assertEqual(res_grade.returncode, 0, res_grade.stderr)
            summary = json.loads(res_grade.stdout)
            self.assertEqual(summary["judge_guidance"], str(judge_md.resolve()))
            self.assertEqual(summary["escalated"], 1)
            grading_json = json.loads((dir_a / "c1" / "grading.json").read_text(encoding="utf-8"))
            self.assertEqual(grading_json["judge_guidance"], str(judge_md.resolve()))
            self.assertEqual(grading_json["expectations"][0]["tier"], "tier2")

            cmp_judge = make_judge_harness(
                root,
                "cmp_guidance",
                (
                    "import json, sys\n"
                    "prompt = sys.argv[1]\n"
                    "assert '## Skill-Specific Judge Guidance & Calibration Exemplars' in prompt\n"
                    "assert 'SENTINEL_POLISH_BAD' in prompt and 'SENTINEL_LEAP_GOOD' in prompt\n"
                    "payload = json.loads(prompt.split('## Blind Comparison Payload\\n', 1)[1])\n"
                    "winner = 'A' if 'Radical leap' in payload['output_a']['final_response'] else 'B'\n"
                    "print(json.dumps({'evidence_a': 'a', 'evidence_b': 'b', 'reasoning': 'calibrated', 'winner': winner}))\n"
                ),
            )
            res_cmp = run_grader(
                "--compare",
                str(dir_a),
                str(dir_b),
                "--cases",
                str(cases_file),
                "--judge-harness",
                str(cmp_judge),
                "--quiet",
            )
            self.assertEqual(res_cmp.returncode, 0, res_cmp.stderr)
            cmp_data = json.loads(res_cmp.stdout)
            self.assertEqual(cmp_data["judge_guidance"], str(judge_md.resolve()))
            self.assertEqual(cmp_data["summary"]["wins_a"], 1)

    def test_explicit_judge_guidance_overrides_auto_and_missing_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            eval_dir = root / "evals" / "demo"
            cases_file = eval_dir / "cases.json"
            write(cases_file, json.dumps([{"id": "c1", "input": "Prompt", "rubric": ["Good"]}]))
            write(eval_dir / "judge.md", "AUTO_GUIDANCE_SHOULD_NOT_LOAD")
            custom_md = root / "custom-taste.md"
            write(custom_md, "EXPLICIT_GUIDANCE_OVERRIDE")

            run_dir = root / "run" / "skill"
            make_attempt(run_dir / "c1", case_id="c1", response_text="Answer")
            judge = make_judge_harness(
                root,
                "check_override",
                (
                    "import json, sys\n"
                    "prompt = sys.argv[1]\n"
                    "assert 'EXPLICIT_GUIDANCE_OVERRIDE' in prompt\n"
                    "assert 'AUTO_GUIDANCE_SHOULD_NOT_LOAD' not in prompt\n"
                    "print(json.dumps({'expectations': [{'text': 'Good', 'evidence': 'ok', 'confidence': 0.9, 'passed': True}]}))\n"
                ),
            )
            res = run_grader(
                str(run_dir),
                "--cases",
                str(cases_file),
                "--judge-harness",
                str(judge),
                "--judge-guidance",
                str(custom_md),
                "--quiet",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(json.loads(res.stdout)["judge_guidance"], str(custom_md.resolve()))

            bad = run_grader(
                "--cases",
                str(cases_file),
                "--tier0-only",
                "--judge-guidance",
                str(root / "does-not-exist.md"),
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("judge guidance file not found", bad.stderr)


if __name__ == "__main__":
    unittest.main()
