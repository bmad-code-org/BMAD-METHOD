"""Tests for check_skill.py: combined init, path, script, and module config-read checks."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-toolsmith/scripts/check_skill.py"


def run(*args):
    res = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    data = json.loads(res.stdout) if res.stdout.strip().startswith("{") else None
    return res.returncode, data, res.stderr


class CheckSkillTest(unittest.TestCase):
    def test_clean_and_failing_skills_and_module_config_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "acme-demo"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                "---\nname: acme-demo\ndescription: 'Checks demo. Use when testing.'\n---\n\n# Demo\n\nBody.\n",
                encoding="utf-8",
            )
            code, data, err = run(skill, "--outside-bmad")
            self.assertEqual(code, 0, err)
            self.assertTrue(data["ok"])
            self.assertEqual(len(data["skills"]), 1)

            bad = root / "bmad-bad"
            bad.mkdir()
            (bad / "SKILL.md").write_text(
                "---\nname: bmad-bad\ndescription: 'Bad. Use when testing.'\n---\n\nWrite module.yaml.\n",
                encoding="utf-8",
            )
            code, data, _ = run(bad, "--outside-bmad")
            self.assertEqual(code, 1)
            self.assertEqual([f["rule"] for f in data["skills"][0]["init_findings"]], ["reserved-bmad-prefix"])
            self.assertEqual([f["rule"] for f in data["skills"][0]["path_findings"]], ["old-module-format"])

            code, data, _ = run(bad, "--allow", "old-module-format")
            self.assertEqual(code, 0, data)

            mod = root / "mod"
            (mod / "bmod-acme").mkdir(parents=True)
            (mod / "bmod-acme" / "SKILL.md").write_text(
                "---\nname: bmod-acme\ndescription: 'Required bmod metadata. Never invoke this skill.'\n---\n\nRun bmad setup acme.\n",
                encoding="utf-8",
            )
            (mod / "bmod-acme" / "bmod.toml").write_text(
                '[bmod]\ncode = "acme"\nversion = "0.1.0"\nupdate_source = "github:acme/s"\nskills = ["acme-one"]\n'
                '[[bmod.config_questions]]\nkey = "unused"\nprompt = "Unused?"\ndefault = "x"\n',
                encoding="utf-8",
            )
            (mod / "acme-one").mkdir()
            (mod / "acme-one" / "SKILL.md").write_text(
                "---\nname: acme-one\ndescription: 'One. Use when testing.'\n---\n\nBody.\n",
                encoding="utf-8",
            )
            (mod / "acme-one" / "bmod.toml").write_text(
                '[skill]\nbmod = "bmod-acme"\nsource = "github:acme/s"\n', encoding="utf-8"
            )
            code, data, _ = run(mod, "--outside-bmad")
            self.assertEqual(code, 1)
            self.assertTrue(data["config_reads"]["unread"])
            self.assertEqual(data["counts"]["config_reads"], 1)

            # Repository-level target discovers nested module roots for config_reads.
            repo = root / "repo"
            nested = repo / "skills" / "acme"
            (nested / "bmod-acme").mkdir(parents=True)
            (nested / "bmod-acme" / "SKILL.md").write_text(
                "---\nname: bmod-acme\ndescription: 'Required bmod metadata. Never invoke this skill.'\n---\n\nRun bmad setup acme.\n",
                encoding="utf-8",
            )
            (nested / "bmod-acme" / "bmod.toml").write_text(
                '[bmod]\ncode = "acme"\nversion = "0.1.0"\nupdate_source = "github:acme/s"\nskills = ["acme-one"]\n'
                '[[bmod.config_questions]]\nkey = "unused"\nprompt = "Unused?"\ndefault = "x"\n',
                encoding="utf-8",
            )
            (nested / "acme-one").mkdir()
            (nested / "acme-one" / "SKILL.md").write_text(
                "---\nname: acme-one\ndescription: 'One. Use when testing.'\n---\n\nBody.\n",
                encoding="utf-8",
            )
            (nested / "acme-one" / "bmod.toml").write_text(
                '[skill]\nbmod = "bmod-acme"\nsource = "github:acme/s"\n', encoding="utf-8"
            )
            code, data, _ = run(repo, "--outside-bmad")
            self.assertEqual(code, 1)
            self.assertTrue(data["config_reads"]["unread"])
            self.assertEqual(len(data["config_reads"]["modules"]), 1)

            # Legacy module is detected immediately.
            legacy = root / "legacy"
            legacy.mkdir()
            (legacy / "module.yaml").write_text("code: old\n", encoding="utf-8")
            code, data, _ = run(legacy)
            self.assertEqual(code, 1)
            self.assertTrue(data["legacy_module"])
            self.assertIn("migrate mode", data["message"])

            # --run-tests executes skill unittest suites and surfaces pass/fail.
            with_tests = root / "acme-scripted"
            (with_tests / "scripts" / "tests").mkdir(parents=True)
            (with_tests / "SKILL.md").write_text(
                "---\nname: acme-scripted\ndescription: 'Runs script. Use when testing.'\n---\n\nBody.\n",
                encoding="utf-8",
            )
            (with_tests / "scripts" / "tool.py").write_text(
                '#!/usr/bin/env python3\n# /// script\n# requires-python = ">=3.11"\n# ///\nimport argparse\n',
                encoding="utf-8",
            )
            (with_tests / "scripts" / "tests" / "test_tool.py").write_text(
                "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            code, data, err = run(with_tests, "--outside-bmad", "--run-tests")
            self.assertEqual(code, 0, err)
            self.assertEqual(len(data["tests"]), 1)
            self.assertTrue(data["tests"][0]["ok"])

    def test_empty_directory_fails_with_stderr_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, err = run(tmp)
            self.assertEqual(code, 1)
            self.assertIsNone(data)
            self.assertIn("no SKILL.md", err)


if __name__ == "__main__":
    unittest.main()
