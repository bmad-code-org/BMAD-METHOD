"""Reproduce partial grades, stale inputs and incomplete pair evidence through the CLIs."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from test_aggregate_benchmark import run_agg
from test_convert_cases import run as convert
from test_grade_evals import grade_evals, make_attempt, make_judge_harness, run_grader
from test_run_evals import eval_common, make_project, run, run_evals, write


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

    def test_case_readers_reject_invalid_rows_and_ambiguous_attempt_paths(self):
        for row in (None, {"id": False}, {"id": " "}, self.case, dict(self.case, id="qa_1")):
            with self.subTest(row=row):
                write(self.cases, json.dumps([self.case, row]))
                for result in (
                    run(*self.args),
                    run_grader("--cases", str(self.cases), "--tier0-only"),
                    run_agg("--runs", str(self.root), "--cases", str(self.cases)),
                    convert(str(self.cases), "--to", "skill-creator", "--allow-lossy"),
                ):
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)

    def test_wrapped_cases_preserve_zero_and_padded_ids_across_stages(self):
        cases = [dict(self.case, id=cid, rubric=[]) for cid in (0, "00")]
        write(self.cases, json.dumps({"cases": cases}))
        root = self.start()
        grade = run_grader(str(root), "--cases", str(self.cases), "--tier0-only")
        self.assertEqual(grade.returncode, 0, grade.stderr)
        for cid in ("0", "00"):
            folder = root / "skill" / cid
            self.assertEqual(json.loads((folder / "grading.json").read_text())["case_id"], cid)
        export = convert(str(self.cases), "--to", "skill-creator", "--allow-lossy")
        self.assertEqual([c["id"] for c in json.loads(export.stdout)["evals"]], [0, "00"])
        write(self.cases, json.dumps([{"id": cid, "tier": "capability"} for cid in (0, "00")]))
        report = run_agg("--runs", str(root), "--cases", str(self.cases))
        self.assertEqual(report.returncode, 0, report.stderr)

    def test_calibration_needs_decided_grades_and_one_unambiguous_expectation(self):
        root = self.root / "records"
        for cid, verdicts in (("unknown", [None]), ("short", [True]), ("damaged", [True]), ("repeated", [True, False])):
            grade = {
                "case_id": cid,
                "expectations": [{"text": "Cites notes", "passed": v} for v in verdicts],
                "expected_count": 2 if cid == "short" else len(verdicts),
            }
            write(root / cid / "grading.json", json.dumps(grade))
        write(root / "damaged/timing.json", "{")
        labels = self.root / "labels.json"
        rows = [{"case_id": cid, "passed": True} for cid in ("unknown", "short", "damaged")]
        rows.append({"case_id": "repeated", "text": "Cites notes", "passed": True})
        rows.append({"case_id": "repeated", "index": 1, "passed": False})
        write(labels, json.dumps(rows))
        result = run_grader("--calibrate", str(root), "--labels", str(labels))
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["matched"], report["tn"]), (1, 1))
        self.assertEqual([row["label_index"] for row in report["unmatched"]], [0, 1, 2, 3])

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

    def test_reference_edits_exclude_old_verdicts_from_reports_and_calibration(self):
        checks = [{"type": "file_unchanged", "path": "made.txt", "fixture": "reference.txt"}]
        write(self.cases, json.dumps([dict(self.case, checks=checks, rubric=[])]))
        root = self.start()
        ref = self.root / "reference.txt"
        labels = self.root / "labels.json"
        write(labels, json.dumps([{"case_id": "QA 1", "index": 0, "passed": True}]))

        def grade():
            result = run_grader(str(root), "--tier0-only", "--project-root", str(self.root))
            self.assertEqual(result.returncode, 0, result.stderr)

        def scores():
            result = run_agg("--runs", str(root / "skill"))
            self.assertEqual(result.returncode, 0, result.stderr)
            summary = json.loads(result.stdout)["grading"]
            calibration = run_grader("--calibrate", str(root), "--labels", str(labels))
            if summary["unknown_runs"]:
                self.assertEqual(calibration.returncode, 2, calibration.stdout)
                return None
            self.assertEqual(calibration.returncode, 0, calibration.stderr)
            return summary["verified_passes"], json.loads(calibration.stdout)["accuracy"]

        write(ref, self.case["input"])
        grade()
        self.assertEqual(scores(), (1, 1.0))
        write(ref, "revised")
        self.assertIsNone(scores())
        grade()
        self.assertEqual(scores(), (0, 0.0))
        ref.unlink()
        self.assertIsNone(scores())

    def test_report_keeps_partial_failures_out_of_verified_totals(self):
        check = {"type": "file_exists", "path": "missing.md", "text": "Missing brief"}
        write(self.cases, json.dumps([dict(self.case, checks=[check], tier="regression")]))
        root = self.start()
        self.assertEqual(run_grader(str(root), "--tier0-only").returncode, 0)
        report = root / "report"

        def check_report(valid):
            res = run_agg("--runs", str(root / "skill"), "--report-dir", str(report))
            self.assertEqual(res.returncode, 0, res.stderr)
            g = json.loads(res.stdout)["grading"]
            self.assertEqual((g["graded_runs"], g["unknown_runs"], g["verified_passes"]), (0, 1, 0))
            self.assertEqual(g["assertions_total"], 0)
            self.assertEqual(g["tiers"]["regression_unknown"], ["QA 1"])
            self.assertEqual(g["tiers"]["regression_failures"], ["QA 1"] if valid else [])
            for filename in ["scoreboard.md", "index.html"]:
                text = (report / filename).read_text(encoding="utf-8")
                self.assertEqual("Missing brief" in text, valid)

        check_report(True)
        write(root / "skill/QA_1/cwd/made.txt", "changed evidence")
        check_report(False)

    def test_legacy_inputs_stay_out_of_both_judges_without_a_snapshot(self):
        folder = self.root / "trial"
        files = ["notes.md", {"from": "memo.md", "to": "renamed.md", "judge_source": True}]
        make_attempt(
            folder,
            case_id="legacy",
            files=files,
            cwd_files={"notes.md": "withheld", "renamed.md": "unknown", "out.md": "brief"},
        )
        for payload in (
            grade_evals._judge_files(grade_evals.collect_workspace_artifacts(folder)),
            grade_evals._anonymized_output(folder),
        ):
            self.assertEqual([f["path"] for f in payload["workspace_files"]], ["out.md"])
            self.assertEqual(payload["source_files"], [])

    def test_pooled_mutation_receipt_distinguishes_log_from_fixture_edits(self):
        script = (
            "from pathlib import Path\nimport sys\np=Path('notes.md')\n"
            "if sys.argv[1] == 'log': Path('log.txt').write_text('ok')\n"
            "if sys.argv[1] == 'edit': p.write_text('edited')\n"
            "if sys.argv[1] == 'delete': p.unlink()\n"
            "if sys.argv[1] == 'move':\n"
            "    import subprocess\n"
            "    subprocess.run(['git', 'mv', 'notes.md', 'moved.md'], check=True)\n"
        )
        write(self.harness, json.dumps({"command": [sys.executable, "-c", script, "{prompt}"]}))
        files = [{"from": "fixtures/notes.md", "to": "notes.md"}]
        checks = [
            {"type": "file_unchanged", "path": "notes.md"},
            {"type": "no_workspace_mutations"},
            {"type": "file_exists", "path": "notes.md"},
            {"type": "file_not_exists", "path": "notes.md"},
            {"type": "glob_not_exists", "pattern": "*.md"},
        ]
        expected = {
            "clean": [True, True, True, False, False],
            "log": [True, False, True, False, False],
            "edit": [False, False, True, False, False],
            "delete": [False, False, False, True, True],
            "move": [False, False, False, True, False, True, True],
        }
        move_checks = [{"type": "glob_not_exists", "pattern": "notes.*"}, {"type": "file_exists", "path": "moved.md"}]
        trials = [
            dict(id=k, input=k, files=files, checks=checks + (move_checks if k == "move" else [])) for k in expected
        ]
        write(self.cases, json.dumps(trials))
        root = self.start("--read-only", "--workers", "1")
        timing = json.loads((root / "skill/move/timing.json").read_text(encoding="utf-8"))
        self.assertEqual(timing["status"], "ok")
        self.assertCountEqual(timing["workspace_mutations"], ["notes.md", "moved.md"])
        self.assertEqual(timing["workspace_deletions"], ["notes.md"])
        # Neither the edited file nor the unrelated log should be judged against a later fixture revision.
        write(self.root / "fixtures/notes.md", "edited")
        self.assertEqual(run_grader(str(root), "--tier0-only", "--project-root", str(self.root)).returncode, 0)
        for key, want in expected.items():
            results = json.loads((root / "skill" / key / "grading.json").read_text(encoding="utf-8"))
            self.assertEqual([e["passed"] for e in results["expectations"]], want, key)

    def test_resume_binds_linked_inputs_in_each_staged_skill(self):
        variant = self.root / "skills/variant"
        companion = self.root / "skills/helper"
        for skill in [variant, companion]:
            write(skill / "SKILL.md", "Example")
        write(self.cases, json.dumps([dict(self.case, skills=["skills/helper"])]))
        for skill in (self.skill, variant, companion):
            shared = self.root / "shared" / skill.name
            write(shared / "step.md", "first")
            try:
                (skill / "references").symlink_to(shared, target_is_directory=True)
            except OSError:
                self.skipTest("directory symlinks unavailable")
            root = self.start("--mode", "variant", "--variant-path", str(variant))
            self.assertEqual(run("--resume", str(root)).returncode, 0)
            write(shared / "step.md", "second")
            result = run("--resume", str(root))
            self.assertEqual(result.returncode, 2, skill)
            self.assertIn("resume inputs differ", result.stderr)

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

    def test_preview_requires_the_original_source_and_receipt(self):
        entry = {"from": "fixtures/notes.md", "to": "memo.md", "judge_source": True}
        write(self.cases, json.dumps([dict(self.case, files=[entry])]))
        folder = self.start() / "skill/QA_1"

        def visible():
            normal = grade_evals.collect_workspace_artifacts(folder)
            blind = grade_evals._anonymized_output(folder)["source_files"]
            return (any(a.get("source") for a in normal), bool(blind))

        self.assertEqual(visible(), (True, True))
        write(folder / "case.json", json.dumps(dict(self.case, files=[{**entry, "from": "other.md"}])))
        self.assertEqual(visible(), (False, False))
        write(folder / "case.json", json.dumps(dict(self.case, files=[entry])))
        (folder / "sources.json").unlink()
        self.assertEqual(visible(), (False, False))

    def test_staging_rejects_aliases_before_any_trial(self):
        approved = {"from": "fixtures/notes.md", "to": "Notes.md", "judge_source": True}
        for a, b in (("Notes.md", "notes.md"), ("café.md", "cafe\u0301.md"), ("notes/file", "NOTES")):
            files = [dict(approved, to=a), {"from": "fixtures/notes.md", "to": b}]
            write(self.cases, json.dumps([dict(self.case, files=files)]))
            result = run(*self.args)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("lands at", result.stderr)

    def test_frozen_fixture_survives_source_change_across_arms(self):
        cache = self.root / "snapshot"
        files = ["fixtures/notes.md"]
        frozen = run_evals.resolve_fixtures(files, self.root, self.cases.parent, cache)
        run_evals.stage_fixtures(frozen, self.root / "control")
        write(self.root / files[0], "new contents")
        again = run_evals.resolve_fixtures(files, self.root, self.cases.parent, cache)
        run_evals.stage_fixtures(again, self.root / "candidate")
        for arm in ("control", "candidate"):
            self.assertEqual((self.root / arm / files[0]).read_text(), "fixture\n")

    def test_live_run_rejects_other_writers_before_archiving(self):
        root = self.start()
        attempt = root / "skill/QA_1"
        with eval_common.run_writer(root):
            for target in (root / "skill", attempt):
                result = run_grader(str(target), "--tier0-only")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("cannot lock run", result.stderr)
            self.assertFalse((attempt / "grading.json").exists())
            (attempt / "timing.json").unlink()
            result = run("--resume", str(root))
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("cannot lock run", result.stderr)
            self.assertFalse((root / ".history").exists())
        resumed = run("--resume", str(root))
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertEqual(json.loads(resumed.stdout)["rerun"], 1)

    def test_repeat_grading_and_comparison_share_the_run_lock(self):
        root = self.start("--runs", "2")
        case = root / "skill/QA_1"
        first = case / "run-1"
        with eval_common.run_writer(root):
            for args in (
                (str(first), "--tier0-only"),
                ("--compare", str(first), str(case / "run-2"), "--judge-harness", str(self.judge)),
            ):
                result = run_grader(*args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("cannot lock run", result.stderr)
        graded = run_grader(str(first), "--tier0-only")
        self.assertEqual(graded.returncode, 0, graded.stderr)
        self.assertTrue((first / "grading.json").is_file())
        self.assertFalse((case / "run-2/grading.json").exists())

    def test_standalone_capture_locks_its_own_directory(self):
        capture = self.root / "capture"
        make_attempt(capture, case_id="one", checks=self.case["checks"], cwd_files={"made.txt": "ok"})
        graded = run_grader(str(capture), "--tier0-only")
        self.assertEqual(graded.returncode, 0, graded.stderr)
        self.assertTrue((capture / ".run.lock").is_file())
        with eval_common.run_writer(capture):
            result = run_grader(str(capture), "--tier0-only", "--force")
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("cannot lock run", result.stderr)

    @unittest.skipIf(os.name == "nt", "Windows has no POSIX executable bits")
    def test_execution_bits_affect_resume_and_evidence(self):
        write(self.cases, json.dumps([dict(self.case, files=["fixtures/notes.md"], rubric=[])]))
        source = self.root / "fixtures/notes.md"
        source.chmod(0o755)
        root = self.start()
        source.chmod(0o644)
        self.assertEqual(run("--resume", str(root)).returncode, 2)
        folder = root / "skill/QA_1"
        (folder / "cwd/fixtures/notes.md").chmod(0o644)
        self.assertNotIn("fixtures/notes.md", [a["path"] for a in grade_evals.collect_workspace_artifacts(folder)])
        self.assertIsNone(run_evals.load_ok_timing(folder))

    def test_source_previews_share_the_deliverable_budget(self):
        folder = self.root / "trial"
        files = [{"from": "original.md", "to": "notes.md", "judge_source": True}]
        write(folder / "case.json", json.dumps({"files": files}))
        write(folder / "cwd/notes.md", "a" * 800)
        before = grade_evals.inventory(folder / "cwd")
        write(folder / "before.json", json.dumps(before))
        write(
            folder / "sources.json", json.dumps({"notes.md": eval_common.source_receipt(files[0], before["notes.md"])})
        )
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
