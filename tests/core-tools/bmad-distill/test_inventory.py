"""Exercise directory selection and sizing using the standalone CLI."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-distill/scripts/inventory.py"


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.inputs = self.root / "cases"
        self.inputs.mkdir()

    def test_nested_selection_duplicates_exclusions_and_unreadable(self):
        for name in (
            "_archived/task.md",
            "notes/summary.md",
            "raw.md",
            "call.md",
            "draft.log",
            ".source/backup.md",
            ".distill/state.md",
        ):
            path = self.inputs / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes("café\n".encode())
        (self.inputs / "bad.md").write_bytes(b"\xff")
        inv = self.root / "inventory.json"
        result = subprocess.run(
            [
                sys.executable,
                SCRIPT,
                self.inputs,
                self.inputs / "call.md",
                "--output",
                self.inputs / "notes",
                "--include",
                "*.md",
                "--exclude",
                "raw*",
                "--save",
                inv,
            ],
            capture_output=True,
            check=True,
        )
        self.assertEqual(json.loads(result.stdout)["text_bytes"], 12)
        actual = json.loads(inv.read_bytes())
        self.assertEqual([Path(item["path"]).name for item in actual["sources"]], ["call.md", "task.md"])
        self.assertEqual(actual["skipped"][0]["path"], str(self.inputs / "bad.md"))
        self.assertIn(str(self.inputs / "raw.md"), actual["excluded"])

    def test_measure_extracted_text_only(self):
        doc = self.inputs / "book.pdf"
        doc.write_bytes(b"%PDF" * 100)
        txt = self.root / "book.txt"
        txt.write_bytes(b"page 1\npage 2")
        (self.inputs / "media.wav").touch()
        cmd = [sys.executable, SCRIPT, self.inputs]
        initial = json.loads(subprocess.check_output(cmd))
        self.assertEqual((initial["text_bytes"], initial["pending_extraction"]), (0, 1))
        final = json.loads(subprocess.check_output([*cmd, "--text", doc, txt]))
        self.assertEqual(final["text_bytes"], 13)
        self.assertEqual(final["sources"][0]["lines"], 2)
        self.assertEqual(final["attachments"], [str(self.inputs / "media.wav")])
        self.assertNotEqual(subprocess.run([*cmd, "--exclude", "*.pdf"], capture_output=True).returncode, 0)

    def test_resume_remembers_filters_and_can_clear_them(self):
        (self.inputs / "selected.md").write_bytes(b"first")
        (self.inputs / "excluded.md").write_bytes(b"second")
        state = self.root / "state.json"
        state.write_bytes(
            json.dumps(
                {"selection": {"outputs": [], "origins": {}, "include": ["*.md"], "exclude": ["excluded.md"]}}
            ).encode()
        )
        cmd = [sys.executable, SCRIPT, self.inputs, "--resume", state]
        self.assertEqual(len(json.loads(subprocess.check_output(cmd))["sources"]), 1)
        self.assertEqual(len(json.loads(subprocess.check_output([*cmd, "--reset-filters"]))["sources"]), 2)
