"""Tests for format_notes.py."""

import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "skills/acme-changelog/scripts/format_notes.py"


class FormatNotesTest(unittest.TestCase):
    def test_script_has_parser_and_main(self):
        src = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("def parse_frontmatter", src)
        self.assertIn("def main", src)


if __name__ == "__main__":
    unittest.main()
