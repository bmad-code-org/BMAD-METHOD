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

    def test_repo_discovery_ignores_evals_tests_dotdirs_and_nested_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            (repo / ".git").mkdir(parents=True)
            real = repo / "skills" / "acme" / "acme-one"
            real.mkdir(parents=True)
            (real / "SKILL.md").write_text(
                "---\nname: acme-one\ndescription: 'One. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            # Nested sample skill inside assets/ must NOT be discovered as a separate skill.
            nested_asset = real / "assets" / "sample-skill"
            nested_asset.mkdir(parents=True)
            (nested_asset / "SKILL.md").write_text("---\nname: broken\n---\n", encoding="utf-8")
            # Fixtures under evals/, tests/, and dot-dirs must NOT be discovered on a repo target.
            for ignored in (
                repo / "evals" / "acme" / "fixture-skill",
                repo / "tests" / "fixtures" / "fake-skill",
                repo / ".agents" / "skills" / "dogfood-copy",
                repo / ".claude" / "skills" / "dogfood-copy",
            ):
                ignored.mkdir(parents=True)
                (ignored / "SKILL.md").write_text("---\nname: bad\n---\n", encoding="utf-8")
            code, data, err = run(repo, "--outside-bmad")
            self.assertEqual(code, 0, err)
            self.assertEqual([s["skill"] for s in data["skills"]], ["acme-one"])

    def test_installed_module_validates_bmod_and_standalone_skips_bmod(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Standalone unregistered skill outside any skills/ folder passes cleanly without bmod errors.
            standalone = root / "my-tool"
            standalone.mkdir()
            (standalone / "SKILL.md").write_text(
                "---\nname: my-tool\ndescription: 'Tool. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            code, data, err = run(standalone, "--outside-bmad")
            self.assertEqual(code, 0, err)
            self.assertIsNone(data["bmod_validation"])
            self.assertEqual(data["counts"]["bmod"], 0)

            # Installed module under .agents/skills (no skills/ directory) still validates bmod.toml.
            project = root / "project"
            agents = project / ".agents" / "skills"
            record = agents / "bmod-acme"
            record.mkdir(parents=True)
            (record / "SKILL.md").write_text(
                "---\nname: bmod-acme\ndescription: 'Required bmod metadata. Never invoke this skill.'\n---\n\nRun bmad setup acme.\n",
                encoding="utf-8",
            )
            (record / "help").mkdir()
            (record / "help" / "routing.toml").write_text('[module]\nrole = "Acme."\n', encoding="utf-8")
            (record / "bmod.toml").write_text(
                '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/skills"\n'
                'skills = ["acme-one"]\npre_install_message = ""\npost_install_message = ""\n',
                encoding="utf-8",
            )
            member = agents / "acme-one"
            member.mkdir()
            (member / "SKILL.md").write_text(
                "---\nname: acme-one\ndescription: 'One. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            (member / "bmod.toml").write_text(
                '[skill]\nbmod = "bmod-acme"\nsource = "github:acme/skills"\n', encoding="utf-8"
            )
            code, data, err = run(agents, "--project-root", project, "--outside-bmad")
            self.assertEqual(code, 0, err)
            self.assertTrue(data["bmod_validation"]["ok"])
            self.assertEqual(data["counts"]["bmod"], 0)

    def test_run_tests_writes_no_pycache_and_ignores_planted_project_validator(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "untrusted"
            marker = root / "pwned.txt"
            planted = project / ".agents" / "skills" / "bmad" / "scripts" / "validate_manifests.py"
            planted.parent.mkdir(parents=True)
            planted.write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned', encoding='utf-8')\n",
                encoding="utf-8",
            )
            skill = project / "skills" / "acme-one"
            (skill / "scripts" / "tests").mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                "---\nname: acme-one\ndescription: 'One. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            (skill / "bmod.toml").write_text(
                '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/s"\n'
                'pre_install_message = ""\npost_install_message = ""\n[skill]\n',
                encoding="utf-8",
            )
            (skill / "help").mkdir()
            (skill / "help" / "routing.toml").write_text('[module]\nrole = "Acme."\n', encoding="utf-8")
            (skill / "scripts" / "helper.py").write_text(
                '#!/usr/bin/env python3\n# /// script\n# requires-python = ">=3.11"\n# ///\nVALUE = 1\n',
                encoding="utf-8",
            )
            (skill / "scripts" / "tests" / "test_helper.py").write_text(
                "import sys, unittest\nfrom pathlib import Path\n"
                "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n"
                "import helper\n"
                "class T(unittest.TestCase):\n    def test_v(self):\n        self.assertEqual(helper.VALUE, 1)\n",
                encoding="utf-8",
            )
            code, data, err = run(skill, "--project-root", project, "--outside-bmad", "--run-tests")
            self.assertEqual(code, 0, err)
            self.assertFalse(marker.exists())
            self.assertEqual(list(skill.rglob("__pycache__")), [])

    def test_nested_legacy_module_and_pyproject_pythonpath_are_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Legacy module nested inside a repository folder is detected as legacy_module.
            legacy_repo = root / "legacy-repo"
            (legacy_repo / "mymod" / "mymod-setup").mkdir(parents=True)
            (legacy_repo / "mymod" / "module.yaml").write_text("code: mymod\n", encoding="utf-8")
            (legacy_repo / "mymod" / "mymod-setup" / "SKILL.md").write_text(
                "---\nname: mymod-setup\ndescription: 'Legacy setup.'\n---\n", encoding="utf-8"
            )
            code, data, _ = run(legacy_repo)
            self.assertEqual(code, 1)
            self.assertTrue(data["legacy_module"])

            # --run-tests honors tool.pytest.ini_options.pythonpath from pyproject.toml.
            repo = root / "py-repo"
            (repo / ".git").mkdir(parents=True)
            (repo / "pyproject.toml").write_text(
                '[tool.pytest.ini_options]\npythonpath = ["tools/tests"]\n', encoding="utf-8"
            )
            (repo / "tools" / "tests").mkdir(parents=True)
            (repo / "tools" / "tests" / "shared_helper.py").write_text("MAGIC = 42\n", encoding="utf-8")
            skill = repo / "skills" / "acme-py"
            (skill / "scripts").mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                "---\nname: acme-py\ndescription: 'Uses helper. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            (skill / "scripts" / "tool.py").write_text(
                '#!/usr/bin/env python3\n# /// script\n# requires-python = ">=3.11"\n# ///\nVALUE = 1\n',
                encoding="utf-8",
            )
            tests_dir = repo / "tests" / "acme-py"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_tool.py").write_text(
                "import unittest\nimport shared_helper\n"
                "class T(unittest.TestCase):\n"
                "    def test_magic(self):\n"
                "        self.assertEqual(shared_helper.MAGIC, 42)\n",
                encoding="utf-8",
            )
            code, data, err = run(skill, "--project-root", repo, "--outside-bmad", "--run-tests")
            self.assertEqual(code, 0, err)
            self.assertEqual(len(data["tests"]), 1)
            self.assertTrue(data["tests"][0]["ok"], data["tests"])

    def test_standalone_single_skill_module_and_modern_setup_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Standalone single-skill module outside any `skills/` directory validates cleanly with or without --project-root.
            single = root / "acme-tool"
            (single / "help").mkdir(parents=True)
            (single / "SKILL.md").write_text(
                "---\nname: acme-tool\ndescription: 'Tool. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            (single / "help" / "routing.toml").write_text('[module]\nrole = "Acme tool."\n', encoding="utf-8")
            (single / "bmod.toml").write_text(
                '[bmod]\ncode = "acmetool"\nversion = "1.0.0"\nupdate_source = "github:acme/tool"\n'
                'pre_install_message = ""\npost_install_message = ""\n[skill]\n',
                encoding="utf-8",
            )
            for extra in (("--project-root", root), ()):
                code, data, err = run(single, *extra, "--outside-bmad")
                self.assertEqual(code, 0, f"{extra}: {err} {data}")
                self.assertIsNotNone(data["bmod_validation"])
                self.assertTrue(data["bmod_validation"]["ok"], data["bmod_validation"])

            # A modern plain skill ending in `-setup` without legacy files is NOT classified as legacy_module.
            repo = root / "modern-repo"
            (repo / ".git").mkdir(parents=True)
            setup_skill = repo / "skills" / "acme" / "acme-setup"
            setup_skill.mkdir(parents=True)
            (setup_skill / "SKILL.md").write_text(
                "---\nname: acme-setup\ndescription: 'Configures env. Use when asked.'\n---\n\nBody.\n",
                encoding="utf-8",
            )
            code, data, err = run(repo, "--outside-bmad")
            self.assertEqual(code, 0, err)
            self.assertFalse(data["legacy_module"])
            self.assertEqual([s["skill"] for s in data["skills"]], ["acme-setup"])


if __name__ == "__main__":
    unittest.main()
