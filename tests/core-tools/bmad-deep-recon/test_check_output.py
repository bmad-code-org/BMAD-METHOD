"""Deterministic checks used by the Deep Recon eval grader."""

import json
import os
import sys
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "evals/core-tools/bmad-deep-recon"))

from check_output import check_output, check_repository, clone_fixture, closing_json  # noqa: E402


class ClosingJsonTest(unittest.TestCase):
    def test_result_formats_preserve_embedded_line_separators(self):
        expected = {"status": "complete", "open_questions": ["first\u2028second"]}
        raw = json.dumps(expected, ensure_ascii=False)
        events = [
            {"type": "result", "result": raw},
            {"event": "result", "result": {"response": raw}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": raw}},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "transcript.jsonl"
            for event in events:
                with self.subTest(event=event):
                    transcript.write_text(json.dumps(event, ensure_ascii=False) + "\n", encoding="utf-8")
                    self.assertEqual(closing_json(transcript), expected)


class ArtifactChecksTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cwd = root / "work"
        cwd.mkdir()
        self.enterContext(chdir(cwd))
        self.folder = Path("_bmad-output/research-example")
        self.folder.mkdir(parents=True)
        self.report = self.folder / "research-example.html"
        self.report.write_text("<html>Example</html>", encoding="utf-8")

    def write_result(self, **result):
        event = {"type": "result", "result": json.dumps(result)}
        Path("../transcript.jsonl").write_text(json.dumps(event) + "\n", encoding="utf-8")

    def test_relocated_report_path(self):
        for saved in (self.report, Path.cwd().parent / "other" / self.report):
            with self.subTest(saved=saved):
                self.write_result(status="complete", open_questions=[], report=str(saved))
                check_output("closing-json")
        self.write_result(status="complete", open_questions=[], report="wrong.html")
        with self.assertRaisesRegex(ValueError, "wrong report path"):
            check_output("closing-json")

    def test_update_requires_distinct_nonempty_reports(self):
        with self.assertRaisesRegex(ValueError, "expected 2"):
            check_output("update")
        second = self.folder.parent / "research-example-2" / "research-example-2.html"
        second.parent.mkdir()
        second.touch()
        with self.assertRaisesRegex(ValueError, "empty report"):
            check_output("update")
        second.write_text("<html>Updated</html>", encoding="utf-8")
        check_output("update")

    def test_fixture_checkouts_leave_the_callers_index_alone(self):
        index = Path.cwd() / "caller.index"
        with patch.dict(os.environ, GIT_INDEX_FILE=str(index)):
            clone_fixture("target-repo")
            check_repository()
        self.assertFalse(index.exists())

    def test_repository_detects_changes_to_fixture(self):
        clone_fixture("target-repo")
        check_repository()
        Path("target-repo/src/queue/worker.py").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "changed"):
            check_repository()
