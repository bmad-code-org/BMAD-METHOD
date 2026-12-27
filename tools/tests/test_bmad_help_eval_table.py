"""Check the staging contract of the canonical Help cases."""

import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


class BmadHelpEvalTableTest(unittest.TestCase):
    def test_suite_ids_and_staging(self):
        cases = REPO_ROOT / "evals" / "core-tools" / "bmad" / "cases.json"
        combined = json.loads(cases.read_text(encoding="utf-8"))
        self.assertEqual(
            {case["suite"] for case in combined},
            {"full-install", "core-only", "partial-modules", "extensions-and-custom", "agent-direct-help"},
        )
        all_ids = [c["id"] for c in combined]
        self.assertEqual(len(all_ids), len(set(all_ids)))

        for case in combined:
            with self.subTest(case=case["id"]):
                destinations = set()
                for fixture in case["files"]:
                    source = (REPO_ROOT / fixture["from"]).resolve()
                    self.assertTrue(source.is_relative_to(REPO_ROOT) and source.is_file(), source)
                    target = Path(fixture["to"])
                    self.assertFalse(target.is_absolute() or ".." in target.parts, target)
                    self.assertNotIn(str(target).casefold(), destinations)
                    destinations.add(str(target).casefold())
                names = {"bmad"}
                for path in case["skills"]:
                    skill = (REPO_ROOT / path).resolve()
                    self.assertTrue(skill.is_relative_to(REPO_ROOT) and (skill / "SKILL.md").is_file(), skill)
                    self.assertNotIn(skill.name.casefold(), names)
                    names.add(skill.name.casefold())
