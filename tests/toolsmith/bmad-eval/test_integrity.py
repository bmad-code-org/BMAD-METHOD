"""Reproduce partial grades, stale inputs and incomplete pair evidence through the CLIs."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from test_aggregate_benchmark import run_agg
from test_grade_evals import grade_evals, make_judge_harness, run_grader
from test_run_evals import make_project, run, write


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.skill, self.cases, self.harness = make_project(self.root)
        self.case = {
            "id": "QA 1",
            "input": "brief",
            "tier": "capability",
            "checks": [{"type": "file_exists", "path": "made.txt"}],
            "rubric": ["Readable"],
        }
        self.args = (
            "--cases",
            str(self.cases),
            "--skill-path",
            str(self.skill),
            "--project-root",
            str(self.root),
            "--harness",
            str(self.harness),
            "--quiet",
        )
        self.judge = make_judge_harness(
            self.root,
            "judge",
            "print('" + json.dumps({"expectations": [{"passed": False, "evidence": "missing"}]}) + "')",
        )
        write(self.cases, json.dumps([self.case]))

    def start(self, *args):
        res = run(*self.args, *args)
        self.assertEqual(res.returncode, 0, res.stderr)
        return Path(json.loads(res.stdout)["run_dir"])

    def test_partial_grade_then_full_and_changed_guidance(self):
        root = self.start()
        folder = root / "skill/QA_1"
        self.assertEqual(run_grader(str(root), "--tier0-only").returncode, 0)
        self.assertTrue(json.loads((folder / "grading.json").read_text(encoding="utf-8"))["partial"])

        def full():
            result = run_grader(str(root), "--judge-harness", str(self.judge))
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)["graded"]

        self.assertEqual(full(), 1)
        self.assertEqual(full(), 0)
        write(self.cases.parent / "judge.md", "specific guidance")
        self.assertEqual(full(), 1)
        self.assertEqual(len(list((folder / "grades").glob("*.json"))), 2)
        self.assertEqual(json.loads((folder / "grading.json").read_text(encoding="utf-8"))["summary"]["failed"], 1)

    def test_file_unchanged_uses_captured_fixture_even_after_source_edits(self):
        files = [{"from": "fixtures/notes.md", "to": "notes.md"}, {"from": "original.txt", "to": "made.txt"}]
        checks = [
            {"type": "file_unchanged", "path": "notes.md"},
            {"type": "file_unchanged", "path": "made.txt", "fixture": "original.txt"},
        ]
        write(self.root / "original.txt", "original")
        write(self.cases, json.dumps([dict(self.case, files=files, checks=checks, rubric=[])]))
        root = self.start()
        (self.root / "fixtures/notes.md").unlink()
        write(self.root / "original.txt", self.case["input"])
        graded = run_grader(str(root), "--tier0-only")
        self.assertEqual(graded.returncode, 0, graded.stderr)
        result = json.loads((root / "skill/QA_1/grading.json").read_text(encoding="utf-8"))
        self.assertEqual([e["passed"] for e in result["expectations"]], [True, False])

    def test_external_reference_edits_invalidate_grades(self):
        checks = [{"type": "file_unchanged", "path": "made.txt", "fixture": "reference.txt"}]
        write(self.cases, json.dumps([dict(self.case, checks=checks, rubric=[])]))
        root = self.start()
        for content, expected in [(self.case["input"], True), ("revised", False)]:
            write(self.root / "reference.txt", content)
            graded = run_grader(str(root), "--tier0-only", "--project-root", str(self.root))
            self.assertEqual(graded.returncode, 0, graded.stderr)
            result = json.loads((root / "skill/QA_1/grading.json").read_text(encoding="utf-8"))
            self.assertIs(result["expectations"][0]["passed"], expected)

    def test_only_approved_unchanged_notes_are_judge_sources(self):
        files = [
            {"from": "fixtures/notes.md", "to": "memo.md", "judge_source": True},
            {"from": "fixtures/notes.md", "to": "made.txt", "judge_source": True},
            "private.md",
        ]
        write(self.root / "private.md", "withheld")
        write(self.cases, json.dumps([dict(self.case, files=files)]))
        folder = self.start() / "skill/QA_1"
        artifacts = grade_evals.collect_workspace_artifacts(folder)
        prompt = grade_evals.build_judge_prompt(
            case_id="QA 1",
            run_status="ok",
            prompt_input="brief",
            rubric=self.case["rubric"],
            summary={},
            artifacts=artifacts,
            grader_contract="",
        )
        for payload in (json.loads(prompt.split("## Case Evidence\n")[-1]), grade_evals._anonymized_output(folder)):
            self.assertEqual([(f["path"], f["preview"]) for f in payload["source_files"]], [("memo.md", "fixture\n")])
            outputs = [f["path"] for f in payload["workspace_files"]]
            self.assertIn("made.txt", outputs)
            self.assertNotIn("memo.md", outputs)
            self.assertNotIn("withheld", json.dumps(payload))

    def test_source_previews_share_the_deliverable_budget(self):
        folder = self.root / "trial"
        files = [{"from": "original.md", "to": "notes.md", "judge_source": True}]
        write(folder / "case.json", json.dumps({"files": files}))
        write(folder / "cwd/notes.md", "a" * 800)
        write(folder / "before.json", json.dumps(grade_evals.inventory(folder / "cwd")))
        write(folder / "cwd/out.md", "b" * 800)
        previews = grade_evals.collect_workspace_artifacts(folder, max_total_chars=500)
        self.assertEqual({f["path"] for f in previews}, {"notes.md", "out.md"})
        self.assertTrue(all("truncated" in f["preview"] for f in previews))
        self.assertLessEqual(sum(len(f["preview"]) for f in previews), 500)

    def test_source_preview_requires_explicit_consent_and_captured_workspace(self):
        entry = {"from": "fixtures/notes.md", "to": "memo.md", "judge_source": True}
        for change, args in [
            ({"judge_source": "yes"}, []),
            ({"to": "_bmad/custom/demo.toml"}, []),
            ({"to": ".agents/private.md"}, []),
            ({}, ["--read-only"]),
        ]:
            write(self.cases, json.dumps([dict(self.case, files=[dict(entry, **change)])]))
            result = run(*self.args, *args)
            self.assertEqual(result.returncode, 2, result.stdout)
            self.assertIn("judge_source", result.stderr)

    def test_missing_rep_and_changed_evidence_block_certification(self):
        self.case["rubric"] = []
        write(self.cases, json.dumps([self.case]))
        root = self.start("--runs", "3")
        self.assertEqual(run_grader(str(root), "--tier0-only").returncode, 0)
        write(root / "skill/QA_1/run-2/cwd/made.txt", "different")
        (root / "skill/QA_1/run-3/timing.json").unlink()
        res = run_agg("--runs", str(root / "skill"), "--report-dir", str(root / "report"))
        self.assertEqual(res.returncode, 0, res.stderr)
        g = json.loads(res.stdout)["grading"]
        self.assertEqual((g["planned_runs"], g["graded_runs"], g["unknown_runs"]), (3, 1, 2))
        self.assertIsNone(g["pass_pow_k"])
        self.assertFalse(g["tiers"]["saturated_capabilities"])

    def test_invalid_selection_collision_stale_resume(self):
        self.assertEqual(run(*self.args, "--case-ids", "typo").returncode, 2)
        root = self.start()
        self.assertEqual(run("--resume", str(root)).returncode, 0)
        write(self.cases, json.dumps([dict(self.case, input="changed")]))
        self.assertEqual(run("--resume", str(root)).returncode, 2)
        write(self.cases, json.dumps([self.case, dict(self.case, id="QA_1")]))
        self.assertEqual(run(*self.args).returncode, 2)

    def test_verifier_cannot_create_the_deliverable(self):
        root = self.root / "attempt"
        (root / "cwd").mkdir(parents=True)

        def check(spec):
            return grade_evals.run_tier0_check(
                spec, case_dir=root, case_data={}, timing={"status": "ok"}, project_root=None, cases_dir=None
            )["passed"]

        self.assertTrue(
            check(
                {"type": "command", "cmd": [sys.executable, "-c", "from pathlib import Path; Path('marker').touch()"]}
            )
        )
        self.assertFalse((root / "cwd/marker").exists())
        (root / "cwd").rmdir()
        self.assertFalse(check({"type": "no_workspace_mutations"}))
        self.assertFalse(check({"type": "file_not_exists", "path": "marker"}))

    def test_allowed_reports_do_not_permit_overwrites_or_nested_writes(self):
        root = self.root / "attempt"
        report = root / "cwd/reports/a.md"
        write(report, "result")
        write(root / "before.json", "{}")
        spec = {"type": "no_workspace_mutations", "allow_outputs": ["reports/*.md"]}

        def check():
            return grade_evals.run_tier0_check(
                spec, case_dir=root, case_data={}, timing={"status": "ok"}, project_root=None, cases_dir=None
            )["passed"]

        self.assertTrue(check())
        write(root / "cwd/reports/other/note.md", "extra")
        self.assertFalse(check())
        (root / "cwd/reports/other/note.md").unlink()
        write(root / "before.json", json.dumps(grade_evals.inventory(root / "cwd")))
        write(report, "overwritten")
        self.assertFalse(check())
        report.unlink()
        self.assertFalse(check())
        self.assertTrue(grade_evals.validate_check_spec(dict(spec, allow_outputs=["../outside"])))

    def test_tampered_trial_is_replaced_on_resume(self):
        root = self.start()
        (root / "skill/QA_1/transcript.jsonl").unlink()
        self.assertNotEqual(run_grader(str(root), "--tier0-only").returncode, 0)
        resumed = run("--resume", str(root))
        self.assertEqual(json.loads(resumed.stdout)["rerun"], 1)
        self.assertTrue((root / "skill/QA_1/transcript.jsonl").is_file())

    def test_blind_comparison_excludes_inputs_and_requires_two_citations(self):
        write(self.root / "rule.toml", "private = true")
        write(self.cases, json.dumps([dict(self.case, files=[{"from": "rule.toml", "to": "_bmad/custom/greet.toml"}])]))
        root = self.start()
        payload = grade_evals._anonymized_output(root / "skill/QA_1")
        self.assertNotIn("private = true", json.dumps(payload))
        with self.assertRaises(ValueError):
            grade_evals._parse_compare_json('{"winner":"A","reasoning":"ok"}')
