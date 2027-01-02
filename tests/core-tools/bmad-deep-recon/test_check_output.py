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

    def test_requires_one_bare_object(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "transcript.jsonl"
            for raw in ("🔭 {}", "Done. {}", "```json\n{}\n```", "{} {}", "{} done", "[]", "null"):
                with self.subTest(response=raw), self.assertRaises(ValueError):
                    transcript.write_text(json.dumps({"type": "result", "result": raw}), encoding="utf-8")
                    closing_json(transcript)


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

    def test_blocked_run_returns_its_reason_without_paths(self):
        self.write_result(status="blocked", open_questions=["Permission to submit?"])
        check_output("blocked-json")
        self.write_result(status="blocked", open_questions=[])
        with self.assertRaisesRegex(ValueError, "missing blocker"):
            check_output("blocked-json")
        self.write_result(status="blocked", open_questions=["Permission?"], report=str(self.report))
        with self.assertRaisesRegex(ValueError, "unexpected output paths"):
            check_output("blocked-json")

    def test_relocated_report_path(self):
        for saved in (self.report, Path.cwd().parent / "other" / self.report):
            with self.subTest(saved=saved):
                self.write_result(status="complete", open_questions=[], report=str(saved))
                check_output("closing-json")
        self.write_result(status="complete", open_questions=[], report="wrong.html")
        with self.assertRaisesRegex(ValueError, "wrong report path"):
            check_output("closing-json")

    def test_code_requires_new_adjacent_note(self):
        note = self.report.with_suffix(".md")
        result = dict(status="complete", open_questions=[], report=str(self.report))
        self.write_result(**result)
        with self.assertRaisesRegex(ValueError, "missing note path"):
            check_output("code-json")
        self.write_result(**result, note=str(note))
        for content in (None, "   "):
            if content is not None:
                note.write_text(content, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing or empty note"):
                check_output("code-json")
        note.write_text("Findings", encoding="utf-8")
        check_output("code-json")
        with self.assertRaisesRegex(ValueError, "reused prior folder"):
            check_output("code-json", str(self.folder))
        self.write_result(**result, note="_bmad-output/research-old/brief.md")
        with self.assertRaisesRegex(ValueError, "wrong note path"):
            check_output("code-json")

    def test_relocated_code_paths_share_a_workspace(self):
        note = self.report.with_suffix(".md")
        note.write_text("Findings", encoding="utf-8")
        original = Path.cwd().parent / "original"
        other = Path.cwd().parent / "other"
        result = dict(status="complete", open_questions=[], report=str(original / self.report))
        self.write_result(**result, note=str(original / note))
        check_output("code-json")
        self.write_result(**result, note=str(other / note))
        with self.assertRaisesRegex(ValueError, "wrong note path"):
            check_output("code-json")

    def test_update_requires_distinct_nonempty_reports(self):
        with self.assertRaisesRegex(ValueError, "expected 2"):
            check_output("update")
        second = self.folder.parent / "research-example-2" / "research-example-2.html"
        second.parent.mkdir()
        second.touch()
        with self.assertRaisesRegex(ValueError, "empty report"):
            check_output("update")
        second.write_text("<html>Updated</html>", encoding="utf-8")
        self.report.with_suffix(".md").write_text("Original", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing adjacent note"):
            check_output("update")
        second.with_suffix(".md").write_text("Updated", encoding="utf-8")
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
