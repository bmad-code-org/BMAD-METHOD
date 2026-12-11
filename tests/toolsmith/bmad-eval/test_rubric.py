"""Shared rubrics: rubric.py opens and completes gradings, and run_evals.py merges rubric_from into a case."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_run_evals import make_project, run, write

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
RUBRIC_PY = SCRIPTS_DIR / "rubric.py"
RUBRIC = "rubric:\n  - Has a metric\n  - text: Lists non-goals\n    id: PRD-2\n    required: true\n"
CHECKS = ["Has a metric", "Lists non-goals"]


def rubric(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(RUBRIC_PY), *args], capture_output=True, text=True, encoding="utf-8")


class SessionGradingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def open(self) -> Path:
        write(self.root / "prd.yaml", RUBRIC)
        res = rubric("open", str(self.root / "prd.yaml"), "--output-dir", str(self.root / ".eval-results"))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.opened = json.loads(res.stdout)
        return Path(self.opened["run_dir"])

    def complete(self, run_dir: Path, *expectations: dict) -> tuple[int, dict]:
        write(run_dir / "grading.json", json.dumps({"expectations": list(expectations), "rubric_feedback": {}}))
        res = rubric("complete", str(run_dir))
        self.assertEqual(
            json.loads(res.stdout)["summary"], json.loads((run_dir / "grading.json").read_text())["summary"]
        )
        return res.returncode, json.loads((run_dir / "grading.json").read_text(encoding="utf-8"))

    def test_open_reads_sentences_and_entries_with_extra_fields(self):
        run_dir = self.open()
        self.assertEqual(self.opened["rubric"], CHECKS)
        digest = hashlib.sha256((self.root / "prd.yaml").read_bytes()).hexdigest()
        self.assertEqual(self.opened["rubric_from"], {"path": str(self.root / "prd.yaml"), "sha256": digest})
        self.assertEqual(json.loads((run_dir / "case.json").read_text())["rubric"], CHECKS)
        self.assertEqual((self.root / ".eval-results" / ".gitignore").read_text(), "*\n")

    def test_not_applicable_stays_out_of_the_pass_rate(self):
        code, grading = self.complete(
            self.open(), {"text": CHECKS[0], "passed": True}, {"text": CHECKS[1], "passed": None}
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            grading["summary"],
            {"passed": 1, "failed": 0, "not_applicable": 1, "ungraded": [], "total": 2, "pass_rate": 1.0},
        )
        self.assertEqual(grading["rubric_from"], self.opened["rubric_from"])
        self.assertIn("rubric_feedback", grading, "what the grader wrote is kept")

    def test_a_missing_verdict_is_ungraded_never_passed(self):
        run_dir = self.open()
        for entry in (
            [],
            [{"text": CHECKS[1]}],
            [{"text": CHECKS[1], "passed": "yes"}],
            [{"text": "other", "passed": True}],
        ):
            with self.subTest(entry=entry):
                code, grading = self.complete(run_dir, {"text": CHECKS[0], "passed": False}, *entry)
                self.assertEqual(code, 1)
                self.assertEqual(grading["summary"]["ungraded"], [CHECKS[1]])
                self.assertEqual((grading["summary"]["passed"], grading["summary"]["pass_rate"]), (0, 0.0))

    def test_no_pass_rate_when_nothing_applied(self):
        _, grading = self.complete(self.open(), *({"text": c, "passed": None} for c in CHECKS))
        self.assertIsNone(grading["summary"]["pass_rate"])

    def test_missing_or_malformed_files_are_clear_errors(self):
        bad = ("", "- a list\n", "rubric: text\n", "rubric: []\n", "rubric:\n  - id: X\n", "rubric: [unclosed\n")
        bad += ("rubric:\n  - Same check\n  - text: Same check\n",)
        for text in (None, *bad):
            with self.subTest(text=text):
                path = self.root / "bad.yaml"
                if text is not None:
                    write(path, text)
                res = rubric("open", str(path), "--output-dir", str(self.root / "out"))
                self.assertEqual(res.returncode, 2, res.stdout)
                self.assertIn(f"cannot read rubric {path}", res.stderr)
                self.assertFalse((self.root / "out").exists())
        self.assertEqual(rubric("complete", str(self.open())).returncode, 2, "no grading.json")


class RubricFromTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.skill, self.cases, self.harness = make_project(self.root)
        write(self.root / "_bmad" / "rubrics" / "prd.yaml", RUBRIC)

    def run_case(self, **case: object) -> subprocess.CompletedProcess:
        write(self.cases, json.dumps([{"id": "c", "input": "hello", "rubric": ["Own check"], **case}]))
        return run(
            "--cases", str(self.cases), "--skill-path", str(self.skill), "--output-dir", str(self.root / "out"),
            "--project-root", str(self.root), "--harness", str(self.harness), "--quiet",
        )  # fmt: skip

    def test_shared_checks_join_the_case_and_stay_out_of_the_workspace(self):
        res = self.run_case(rubric_from="_bmad/rubrics/prd.yaml")
        self.assertEqual(res.returncode, 0, res.stderr)
        summary = json.loads(res.stdout)
        folder = Path(summary["run_dir"]) / "skill" / "c"
        case = json.loads((folder / "case.json").read_text())
        self.assertEqual(case["rubric"], [*CHECKS, "Own check"])
        digest = hashlib.sha256((self.root / "_bmad/rubrics/prd.yaml").read_bytes()).hexdigest()
        self.assertEqual(case["rubric_from"], {"path": "_bmad/rubrics/prd.yaml", "sha256": digest})
        self.assertEqual(summary["results"][0]["rubric_from"], case["rubric_from"])
        seen = [f for f in (folder / "cwd").rglob("*") if f.is_file()]
        self.assertTrue(seen)
        self.assertFalse([f for f in seen if b"non-goals" in f.read_bytes()], "the rubric is never staged")

    def test_path_also_resolves_from_the_cases_folder(self):
        write(self.cases.parent / "near.yaml", RUBRIC)
        self.assertEqual(self.run_case(rubric_from="near.yaml").returncode, 0)

    def test_unusable_rubric_stops_the_run(self):
        write(self.root / "broken.yaml", "rubric: text\n")
        write(self.skill / "rubric.yaml", RUBRIC)
        write(self.skill / "evals" / "rubric.yaml", RUBRIC)
        for case, why in (
            ({"rubric_from": "nope.yaml"}, "not found"),
            ({"rubric_from": str(self.root / "broken.yaml")}, "must be a path relative"),
            ({"rubric_from": ""}, "must be a path relative"),
            ({"rubric_from": "broken.yaml"}, "cannot read rubric"),
            ({"rubric_from": "_bmad/rubrics/prd.yaml", "rubric": ["Has a metric "]}, "more than once"),
            ({"rubric_from": "skills/greet/rubric.yaml"}, "would read it"),
            ({"rubric_from": "_bmad/rubrics/prd.yaml", "files": ["_bmad/rubrics/prd.yaml"]}, "would read it"),
        ):
            with self.subTest(case=case):
                res = self.run_case(**case)
                self.assertEqual(res.returncode, 2)
                self.assertIn(why, res.stderr)
                self.assertFalse((self.root / "out").exists())
        self.assertEqual(
            self.run_case(rubric_from="skills/greet/evals/rubric.yaml").returncode, 0, "evals/ is unstaged"
        )

    def test_a_link_in_the_skill_to_the_rubric_stops_the_run(self):
        (self.skill / "assets").mkdir(exist_ok=True)
        (self.skill / "assets" / "prd.yaml").symlink_to(self.root / "_bmad" / "rubrics" / "prd.yaml")
        (self.skill / "shared").symlink_to(self.root / "_bmad" / "rubrics", target_is_directory=True)
        for link in ("assets/prd.yaml", "shared"):
            with self.subTest(link=link):
                res = self.run_case(rubric_from="_bmad/rubrics/prd.yaml")
                self.assertEqual(res.returncode, 2)
                self.assertIn("would read it", res.stderr)
                self.assertFalse((self.root / "out").exists())
                (self.skill / link).unlink()
        self.assertEqual(self.run_case(rubric_from="_bmad/rubrics/prd.yaml").returncode, 0)

    def test_a_case_without_it_is_recorded_as_written(self):
        res = self.run_case()
        summary = json.loads(res.stdout)
        case = json.loads((Path(summary["run_dir"]) / "skill" / "c" / "case.json").read_text())
        self.assertEqual(case, {"id": "c", "input": "hello", "rubric": ["Own check"]})
        self.assertNotIn("rubric_from", summary["results"][0])


if __name__ == "__main__":
    unittest.main()
