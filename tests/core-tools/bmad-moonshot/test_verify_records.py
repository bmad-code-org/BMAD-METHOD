# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Planted-defect tests for Moonshot's deterministic eval checks."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

SUITE = Path(__file__).resolve().parents[3] / "evals/core-tools/bmad-moonshot"
sys.path.insert(0, str(SUITE))

from verify_records import SCENARIOS, verify  # noqa: E402

FILES = SUITE / "files"


class RecordChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # Real attempt folders can themselves be under .agents/skills/.
        self.root = Path(temp.name) / ".agents" / "attempt" / "cwd"
        output = self.root / "_bmad-output"
        spec = SCENARIOS["custom"]
        self.intent = output / spec.intent
        self.mission = output / spec.mission
        self.original = (FILES / "prior-intent.md").read_text().replace("2025-01-02", "2026-02-03")
        self.intent.parent.mkdir(parents=True)
        self.mission.parent.mkdir(parents=True)
        self.intent.write_text(self.original)
        self.mission.write_bytes((FILES / "prior-mission.md").read_bytes())

    def test_relocated_checkpoint(self):
        for check in (
            "metadata",
            "sources",
            "sections",
            "unique",
            "decision",
            "history",
        ):
            with self.subTest(check=check):
                verify(self.root, "custom", check)

    def test_bad_fields(self):
        for old, new, check in (
            ("status: intent", "status: done", "metadata"),
            ("support-automation", "other", "metadata"),
            ("PARTIAL LANDING", "BREAKTHROUGH", "metadata"),
            ("2026-02-03", "2025-01-02", "metadata"),
            ("2026-02-03", "2026-02-30", "metadata"),
            ("../evidence/", "./wrong/", "sources"),
            ("S-17", "S-17 S-17", "decision"),
            ("S-17", "removed", "decision"),
            ("## Production Hardening Gaps", "", "sections"),
        ):
            with self.subTest(change=new), self.assertRaises(ValueError):
                self.intent.write_text(self.original.replace(old, new))
                verify(self.root, "custom", check)

    def test_invalid_sources(self):
        link = self.original.split("sources:\n")[1].splitlines()[0]
        outside = self.root.parent / "outside.md"
        outside.write_text("unrelated")
        for bad in (
            link + "\n" + link,
            f"  - {self.mission}",
            "  - production-intent.md",
            link + "\n  - ../../../../outside.md",
        ):
            with self.subTest(source=bad), self.assertRaises(ValueError):
                self.intent.write_text(self.original.replace(link, bad))
                verify(self.root, "custom", "sources")

    def test_duplicate_record(self):
        for filename in ("production-intent-copy.md", "moonshot-support-triage.md"):
            duplicate = self.root / filename
            duplicate.write_text("extra")
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                verify(self.root, "custom", "unique")
            duplicate.unlink()

    def test_lost_history_or_mission(self):
        self.mission.write_text("## Proven Mechanisms\n")
        for check in ("history", "sections"):
            with self.subTest(check=check), self.assertRaises(ValueError):
                verify(self.root, "custom", check)
        self.mission.unlink()
        with self.assertRaises(ValueError):
            verify(self.root, "custom", "sources")


if __name__ == "__main__":
    unittest.main()
