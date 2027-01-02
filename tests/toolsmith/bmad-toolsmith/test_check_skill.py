"""Tests for check_skill.py: unified init, path, script, config-read, manifest, and test-runner checks."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "skills/toolsmith/bmad-toolsmith/scripts/check_skill.py"
PREPASS_SCRIPT = REPO_ROOT / "skills/toolsmith/bmad-toolsmith/scripts/prepass.py"
BMAD_VALIDATOR = REPO_ROOT / "skills/core-tools/bmad/scripts/validate_manifests.py"
WAKE = REPO_ROOT / "skills/toolsmith/bmad-toolsmith/shapes/memory-agent/assets/wake-template.py"


def load_check_skill():
    spec = importlib.util.spec_from_file_location("toolsmith_check_skill", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = load_check_skill()


def run(*args, script=SCRIPT, cwd=None, env=None):
    res = subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        capture_output=True,
        text=True,
        cwd=cwd,
        env=env,
    )
    data = json.loads(res.stdout) if res.stdout.strip().startswith("{") else None
    return res.returncode, data, res.stderr


def write_files(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class CheckSkillTest(unittest.TestCase):
    def test_older_validator_cannot_certify_an_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "catalog" / "acme-one"
            write_files(skill, {"SKILL.md": "---\nname: acme-one\ndescription: 'One. Use when testing.'\n---\nBody.\n"})
            write_files(
                root,
                {"bmad/scripts/validate_manifests.py": "import argparse\nargparse.ArgumentParser().parse_args()\n"},
            )
            code, report, _ = run(skill, "--installed", "--root", root)
            self.assertEqual(code, 1)
            self.assertFalse(report["ready"])
            self.assertIn("update BMad core", report["bmod_validation"]["output"])

    def test_draft_is_not_ready_and_orphan_cannot_ship(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / "bmad-demo"
            write_files(
                folder,
                {"SKILL.md": "---\nname: bmad-demo\ndescription: '[TODO: add trigger]'\n---\n# TODO\n[TODO: finish]\n"},
            )
            rc, data, _ = run(folder, "--draft")
            self.assertEqual(rc, 0, data)
            self.assertFalse(data["ready"])
            self.assertEqual(run(folder)[0], 1)
            write_files(
                folder,
                {
                    "SKILL.md": "---\nname: bmad-demo\ndescription: 'Useful. Use when asked to bmad-demo.'\n---\n# Demo\n",
                    "bmod.toml": '[skill]\nbmod = "bmod-missing"\nsource = "github:abc/def"\n',
                },
            )
            self.assertEqual(run(folder)[0], 1)

    def test_no_discovered_or_only_skipped_tests_cannot_clear_the_gate(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / "bmad-demo"
            for content in (
                "def test_only_function():\n    assert False\n",
                "import unittest\nclass T(unittest.TestCase):\n    @unittest.skip('no dependency')\n    def test_skip(self): pass\n",
            ):
                write_files(folder, {"scripts/tests/test_demo.py": content})
                test = MOD.run_skill_tests(folder, None)
                self.assertFalse(test["ok"])
                self.assertEqual(test["executed"], 0)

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
            self.assertEqual(data["config_reads"]["records"][0]["code"], "acme")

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

    def test_failed_test_run_counts_skips_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "example"
            write_files(
                skill,
                {
                    "scripts/tests/test_example.py": (
                        "import unittest\nclass T(unittest.TestCase):\n"
                        "    def test_fail(self): self.fail('expected')\n"
                        "    @unittest.skip('unavailable')\n    def test_skipped(self): pass\n"
                    )
                },
            )
            result = MOD.run_skill_tests(skill, None)
            self.assertFalse(result["ok"])
            self.assertEqual((result["executed"], result["skipped"]), (1, 1))

    def test_empty_directory_and_usage_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, err = run(tmp)
            self.assertEqual(code, 1)
            self.assertIsNone(data)
            self.assertIn("no SKILL.md", err)

            code, _, _ = run(tmp, "--allow", "nope")
            self.assertEqual(code, 2)

            code, _, _ = run(tmp, "--any-name", "--outside-bmad")
            self.assertEqual(code, 2)

        code, _, _ = run("/nonexistent-toolsmith-dir")
        self.assertEqual(code, 2)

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
            standalone = root / "my-tool"
            standalone.mkdir()
            (standalone / "SKILL.md").write_text(
                "---\nname: my-tool\ndescription: 'Tool. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            code, data, err = run(standalone, "--outside-bmad")
            self.assertEqual(code, 0, err)
            self.assertIsNone(data["bmod_validation"])
            self.assertEqual(data["counts"]["bmod"], 0)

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
            rc, check, _ = run(agents, "--project-root", project, "--outside-bmad", "--installed")
            self.assertEqual(rc, 0, check)
            self.assertEqual(check["scope"], "installed")
            write_files(
                agents / "bmad-helper",
                {
                    "SKILL.md": "---\nname: bmad-helper\ndescription: 'Helper. Use when testing.'\n---\nTest the fixture.\n",
                    "scripts/helper.py": "print(1)",
                },
            )
            rc, check, _ = run(agents, "--outside-bmad", "--installed")
            self.assertEqual(rc, 0, check)
            self.assertIn("source policies", check["unchecked"])
            with (member / "bmod.toml").open("a") as stream:
                stream.write('required_skills = ["acme-absent"]\n')
            rc, check, _ = run(agents, "--installed")
            self.assertEqual(rc, 1, check)
            self.assertIn("acme-absent", check["bmod_validation"]["output"])
            (agents / "acme-absent").mkdir()
            self.assertEqual(run(agents, "--installed")[0], 1)
            write_files(
                agents / "acme-absent",
                {"SKILL.md": "---\nname: acme-absent\ndescription: 'Extra. Use when needed.'\n---\nBody.\n"},
            )
            self.assertEqual(run(agents, "--installed")[0], 0)
            self.assertEqual(data["counts"]["bmod"], 0)

    def test_only_partial_installs_defer_unused_questions_and_still_reject_unknown_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "skills"
            write_files(
                catalog / "bmod-acme",
                {
                    "SKILL.md": "---\nname: bmod-acme\ndescription: 'Required bmod metadata. Never invoke this skill.'\n---\nRun bmad setup acme.\n",
                    "help/routing.toml": '[module]\nrole = "Acme."\n',
                    "bmod.toml": (
                        '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/skills"\n'
                        'skills = ["acme-one", "acme-two"]\npre_install_message = ""\npost_install_message = ""\n'
                        '[[bmod.config_questions]]\nkey = "style"\nprompt = "Style?"\ndefault = "plain"\n'
                    ),
                },
            )

            def member(name, key=""):
                body = f"resolve_config.py --key modules.acme.{key}" if key else "Body."
                write_files(
                    catalog / name,
                    {
                        "SKILL.md": f"---\nname: {name}\ndescription: 'Demo. Use when needed.'\n---\n{body}\n",
                        "bmod.toml": '[skill]\nbmod = "bmod-acme"\nsource = "github:acme/skills"\n',
                    },
                )

            member("acme-one")
            code, data, _ = run(catalog, "--installed")
            self.assertEqual(code, 0, data)
            self.assertIn("acme-two", data["config_reads"]["records"][0]["absent_skills"])
            member("acme-one", "typo")
            self.assertTrue(run(catalog, "--installed")[1]["config_reads"]["unasked"])
            member("acme-one")
            member("acme-two")
            self.assertEqual(run(catalog, "--installed")[0], 1)
            member("acme-two", "style")
            self.assertEqual(run(catalog, "--installed")[0], 0)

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

    def test_conversion_runs_mirrored_tests_even_after_removing_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            caller = Path(tmp)
            mirror = caller / "mirror"
            skill = mirror / "skills/acme-one"
            (mirror / "_bmad").mkdir(parents=True)
            write_files(
                mirror,
                {
                    "skills/acme-one/SKILL.md": "---\nname: acme-one\ndescription: 'One. Use when testing.'\n---\nBody.\n",
                    "tests/acme-one/test_conversion.py": (
                        "import unittest\nfrom pathlib import Path\n"
                        "class T(unittest.TestCase):\n"
                        "    def test_contract(self):\n"
                        "        Path('visited').touch()\n"
                        "        self.fail('missing helper')\n"
                    ),
                },
            )
            rc, report, err = run(skill, "--project-root", mirror, "--outside-bmad", "--run-tests", cwd=caller)
            self.assertEqual(rc, 1, err)
            self.assertEqual(report["counts"]["tests_failed"], 1)
            self.assertIn("missing helper", report["tests"][0]["output"])
            self.assertTrue((mirror / "visited").is_file())
            self.assertFalse((caller / "visited").exists())

    def test_nested_legacy_module_and_pyproject_pythonpath_are_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy_repo = root / "legacy-repo"
            (legacy_repo / "mymod" / "mymod-setup").mkdir(parents=True)
            (legacy_repo / "mymod" / "module.yaml").write_text("code: mymod\n", encoding="utf-8")
            (legacy_repo / "mymod" / "mymod-setup" / "SKILL.md").write_text(
                "---\nname: mymod-setup\ndescription: 'Legacy setup.'\n---\n", encoding="utf-8"
            )
            code, data, _ = run(legacy_repo)
            self.assertEqual(code, 1)
            self.assertTrue(data["legacy_module"])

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

    def test_unified_prepass_fields_advisories_and_parity_with_prepass(self):
        long_line = " ".join(["Keep each instruction concrete and scoped."] * 25)
        repeated = "Every reviewer gets the canon, the standards, and its own lens file as absolute paths."
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            (repo / ".git").mkdir(parents=True)
            skill = repo / "skills" / "acme-unified"
            write_files(
                skill,
                {
                    "SKILL.md": (
                        "---\n"
                        "name: acme-unified\n"
                        "description: 'Runs unified checks. Use when testing unified output.'\n"
                        "---\n\n"
                        f"{repeated}\n\n"
                        f"{long_line}\n"
                    ),
                    "references/notes.md": f"{repeated}\n",
                    "customize.toml": '[workflow]\nunused = "x"\n',
                    "help/topic.md": "# Missing frontmatter\n",
                },
            )
            triggers = repo / "evals" / "acme-unified" / "triggers.json"
            triggers.parent.mkdir(parents=True)
            triggers.write_text(
                json.dumps(
                    [
                        {"query": "run unified check", "should_trigger": True},
                        {"query": "test unified output", "should_trigger": True},
                        {"query": "unrelated topic", "should_trigger": False},
                    ]
                ),
                encoding="utf-8",
            )

            code, data, err = run(skill, "--outside-bmad")
            self.assertEqual(code, 0, f"{err} {data}")
            self.assertTrue(data["ok"])
            self.assertEqual(data["counts"]["toml"], 0)
            self.assertEqual(data["counts"]["total"], 0)

            pre_code, pre_data, pre_err = run(skill, script=PREPASS_SCRIPT)
            self.assertEqual(pre_code, 0, pre_err)

            entry = data["skills"][0]
            shared_fields = (
                "shape_hint",
                "bmod_kind",
                "skill_md_tokens",
                "description_chars",
                "triggers",
                "toml_errors",
                "customize_findings",
                "help_findings",
                "long_paragraphs",
                "repeated_passages",
            )
            for field in shared_fields:
                self.assertEqual(entry[field], pre_data[field], field)
            self.assertEqual(entry["bmod_kind"], "none")
            self.assertGreater(entry["skill_md_tokens"], 0)
            self.assertEqual(entry["description_chars"], len("Runs unified checks. Use when testing unified output."))
            self.assertTrue(entry["triggers"]["exists"])
            self.assertEqual((entry["triggers"]["positive"], entry["triggers"]["negative"]), (2, 1))
            self.assertTrue(entry["customize_findings"])
            self.assertTrue(entry["help_findings"])
            self.assertTrue(entry["long_paragraphs"])
            self.assertTrue(entry["repeated_passages"])

    def test_malformed_routing_toml_fails_via_toml_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "acme-bad-toml"
            write_files(
                skill,
                {
                    "SKILL.md": "---\nname: acme-bad-toml\ndescription: 'Checks TOML. Use when testing.'\n---\n\nBody.\n",
                    "help/routing.toml": "[module\nbroken = true\n",
                },
            )
            code, data, err = run(skill, "--outside-bmad")
            self.assertEqual(code, 1, err)
            self.assertFalse(data["ok"])
            entry = data["skills"][0]
            self.assertEqual(entry["init_findings"], [])
            self.assertEqual([e["path"] for e in entry["toml_errors"]], ["help/routing.toml"])
            self.assertEqual(data["counts"]["toml"], 1)
            self.assertEqual(data["counts"]["total"], 1)

    def test_isolated_cli_failures_for_init_paths_scripts_and_bmod(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1) Only init_findings (missing "Use when" trigger phrase)
            init_only = root / "acme-init-only"
            write_files(
                init_only,
                {"SKILL.md": "---\nname: acme-init-only\ndescription: 'Does work.'\n---\n\nBody.\n"},
            )
            code, data, err = run(init_only, "--outside-bmad")
            self.assertEqual(code, 1, err)
            self.assertFalse(data["ok"])
            self.assertEqual(
                data["counts"],
                {
                    "init": 1,
                    "paths": 0,
                    "scripts": 0,
                    "toml": 0,
                    "config_reads": 0,
                    "bmod": 0,
                    "tests_failed": 0,
                    "invalid_customization": 0,
                    "total": 1,
                },
            )

            # 2) Only path_findings (broken internal file reference)
            path_only = root / "acme-path-only"
            write_files(
                path_only,
                {
                    "SKILL.md": "---\nname: acme-path-only\ndescription: 'Does work. Use when asked.'\n---\n\n"
                    "Read `references/missing.md`.\n"
                },
            )
            code, data, err = run(path_only, "--outside-bmad")
            self.assertEqual(code, 1, err)
            self.assertFalse(data["ok"])
            self.assertEqual(
                data["counts"],
                {
                    "init": 0,
                    "paths": 1,
                    "scripts": 0,
                    "toml": 0,
                    "config_reads": 0,
                    "bmod": 0,
                    "tests_failed": 0,
                    "invalid_customization": 0,
                    "total": 1,
                },
            )

            # 3) Only script_findings (missing PEP 723 header on a tested script)
            script_only = root / "acme-script-only"
            write_files(
                script_only,
                {
                    "SKILL.md": "---\nname: acme-script-only\ndescription: 'Does work. Use when asked.'\n---\n\nBody.\n",
                    "scripts/tool.py": "import argparse\nprint('ok')\n",
                    "scripts/tests/test_tool.py": "import unittest\n",
                },
            )
            code, data, err = run(script_only, "--outside-bmad")
            self.assertEqual(code, 1, err)
            self.assertFalse(data["ok"])
            self.assertEqual(
                data["counts"],
                {
                    "init": 0,
                    "paths": 0,
                    "scripts": 1,
                    "toml": 0,
                    "config_reads": 0,
                    "bmod": 0,
                    "tests_failed": 0,
                    "invalid_customization": 0,
                    "total": 1,
                },
            )

            # 4) Only broken bmod.toml (valid TOML member referencing a missing bmod record)
            bmod_only = root / "acme-bmod-only"
            write_files(
                bmod_only,
                {
                    "SKILL.md": "---\nname: acme-bmod-only\ndescription: 'Does work. Use when asked.'\n---\n\nBody.\n",
                    "bmod.toml": '[bmod]\ncode = "ac"\nversion = "not-semver"\n[skill]\n',
                },
            )
            code, data, err = run(bmod_only, "--outside-bmad")
            self.assertEqual(code, 1, err)
            self.assertFalse(data["ok"])
            self.assertEqual(data["counts"]["init"], 0)
            self.assertEqual(data["counts"]["paths"], 0)
            self.assertEqual(data["counts"]["scripts"], 0)
            self.assertEqual(data["counts"]["toml"], 0)
            self.assertEqual(data["counts"]["bmod"], 1)
            self.assertFalse(data["bmod_validation"]["ok"])

    def test_unknown_token_masks_fences_raw_and_comments_and_test_python_cmd_uses_uv_no_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Parent .venv OUTSIDE the repo must never be picked up by _test_python_cmd.
            outside_venv = root / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
            write_files(outside_venv.parent, {outside_venv.name: ""})

            repo = root / "repo"
            (repo / ".git").mkdir(parents=True)
            skill = repo / "skills" / "acme-masked"
            write_files(
                skill,
                {
                    "SKILL.md": (
                        "---\nname: acme-masked\ndescription: 'Tests masking. Use when testing.'\n---\n\n"
                        'Run `uv run "{project-root}/_bmad/scripts/resolve_customization.py"`.\n'
                        "Live token: `{workflow.declared}` and `{workflow.real_missing}`.\n"
                        '```toml\n# Example doc fence\nfoo = "{workflow.fenced_example}"\n```\n'
                        "{% raw %}{workflow.in_raw_block}{% endraw %}\n"
                        "{# {workflow.in_jinja_comment} #}\n"
                    ),
                    "customize.toml": '[workflow]\ndeclared = "ok"\n# {workflow.commented_toml}\n',
                    "scripts/dep.py": (
                        '#!/usr/bin/env python3\n# /// script\n# requires-python = ">=3.11"\n'
                        '# dependencies = ["pyyaml>=6.0.2,<7"]\n# ///\nimport argparse\n'
                    ),
                },
            )
            write_files(repo / "tests" / "acme-masked", {"test_dep.py": "import unittest\n"})
            code, data, err = run(skill, "--outside-bmad")
            self.assertEqual(code, 1, f"{err} {data}")
            unknown = [f for f in data["skills"][0]["customize_findings"] if f["rule"] == "unknown-token"]
            self.assertEqual(
                [(f["location"], f["detail"]) for f in unknown],
                [("SKILL.md:7", "workflow.real_missing is not declared")],
            )

            test_root = skill / "scripts" / "tests"
            with mock.patch("shutil.which", return_value="/usr/local/bin/uv"):
                cmd_uv = MOD._test_python_cmd(skill, test_root)
            self.assertEqual(cmd_uv[:5], ["/usr/local/bin/uv", "run", "--no-project", "--with", "pyyaml>=6.0.2,<7"])

            with mock.patch("shutil.which", return_value=None):
                cmd_no_uv = MOD._test_python_cmd(skill, test_root)
            self.assertEqual(cmd_no_uv[0], sys.executable, "must not walk past repo root to parent ~/.venv")


class InitCheckTest(unittest.TestCase):
    def write_skill(self, tmp, name, skill_md, bmod="[skill]\n", extra=None):
        skill = Path(tmp) / name
        skill.mkdir(parents=True, exist_ok=True)
        (skill / "SKILL.md").write_text(skill_md, encoding="utf-8")
        if bmod is not None:
            (skill / "bmod.toml").write_text(bmod, encoding="utf-8")
        write_files(skill, extra or {})
        return skill

    def init_rules(self, data):
        return sorted(f["rule"] for f in data["findings"])

    def test_good_skill_with_multiline_description_and_hidden_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-good",
                "---\nname: bmad-good\ndescription: >-\n  Does a thing.\n  Use when asked.\n---\n\nBody.\n",
                extra={".scratch.md": "- (note) [TODO: hidden files are not scanned]\n"},
            )
            data = MOD.check_init(skill)
            self.assertEqual(
                data,
                {
                    "ok": True,
                    "skill": "bmad-good",
                    "bmod": "ok",
                    "evals_dir": None,
                    "tests_dir": None,
                    "skill_path": None,
                    "findings": [],
                },
            )

    def test_block_description_measured_without_final_newline(self):
        with tempfile.TemporaryDirectory() as tmp:
            description = "Use when asked. " + "x" * 1008
            skill = self.write_skill(
                tmp, "bmad-block", f"---\nname: bmad-block\ndescription: |\n  {description}\n---\n\nBody.\n"
            )
            data = MOD.check_init(skill)
            self.assertEqual((len(description), data["ok"]), (1024, True), data)

    def test_every_init_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "my-skill",
                "---\nname: other-name\ndescription: '" + "x" * 1025 + "'\nversion: 1\n---\n\n   \n",
                bmod="[skill\nbroken",
                extra={"references/a.md": "[TODO: write]\n"},
            )
            data = MOD.check_init(skill)
            self.assertFalse(data["ok"])
            self.assertEqual(
                self.init_rules(data),
                [
                    "bmod-invalid",
                    "body-empty",
                    "description-length",
                    "description-trigger",
                    "frontmatter-keys",
                    "name-folder-mismatch",
                    "name-format",
                    "todo-left",
                ],
            )
            todo = next(f for f in data["findings"] if f["rule"] == "todo-left")
            self.assertEqual((todo["path"], todo["line"]), ("references/a.md", 1))

    def test_any_name_and_missing_pieces(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "acme-notes",
                "---\nname: acme-notes\ndescription: 'Notes. Use when writing.'\n---\n\nBody.\n",
                bmod=None,
            )
            data = MOD.check_init(skill)
            self.assertEqual(self.init_rules(data), ["name-format"])
            self.assertEqual(data["bmod"], "absent")
            self.assertTrue(MOD.check_init(skill, any_name=True)["ok"])

            empty = Path(tmp) / "bmad-empty"
            empty.mkdir()
            self.assertEqual(self.init_rules(MOD.check_init(empty)), ["skill-md-missing"])

            no_fm = self.write_skill(tmp, "bmad-nofm", "# Just a heading\n", bmod="[other]\n")
            data = MOD.check_init(no_fm)
            self.assertEqual(self.init_rules(data), ["bmod-tables", "frontmatter-missing"])
            self.assertEqual(data["bmod"], "invalid")

            listed = self.write_skill(
                tmp, "bmad-listed", "---\nname: bmad-listed\ndescription: [Use when asked]\n---\n\nBody.\n"
            )
            self.assertEqual(self.init_rules(MOD.check_init(listed)), ["frontmatter-missing"])

            num_dir = Path(tmp) / "bmad-num"
            num_dir.mkdir()
            (num_dir / "SKILL.md").write_text(
                "---\nname: 123\ndescription: 'A number. Use when asked.'\n---\n\nBody.\n", encoding="utf-8"
            )
            self.assertEqual(self.init_rules(MOD.check_init(num_dir, any_name=True)), ["frontmatter-missing"])

    def test_todo_markers_about_the_marker_do_not_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-good",
                "---\nname: bmad-good\ndescription: 'Does a thing. Use when asked.'\n---\n\n"
                "The template leaves a `[TODO:` marker; validation fails on any `[TODO:` left.\n"
                "```\n[TODO: shown in a fence]\n```\n"
                "Still to do: [TODO: real marker]\n",
                extra={
                    "scripts/gen.py": 'PLACEHOLDER = "[TODO: written by code]"\n# [TODO: a real note]\n',
                    "customize.toml": 'path = "[TODO: fill]"\n',
                },
            )
            data = MOD.check_init(skill)
            self.assertFalse(data["ok"])
            self.assertEqual(
                sorted((f["path"], f["line"]) for f in data["findings"] if f["rule"] == "todo-left"),
                [("SKILL.md", 10), ("customize.toml", 1), ("scripts/gen.py", 2)],
            )

    def test_customize_that_does_not_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-good",
                "---\nname: bmad-good\ndescription: 'Does a thing. Use when asked.'\n---\n\nBody.\n",
                extra={"customize.toml": '[workflow]\nok = "x"\nbroken = \n'},
            )
            data = MOD.check_init(skill)
            self.assertFalse(data["ok"])
            self.assertEqual(self.init_rules(data), ["customize-invalid"])
            self.assertEqual(data["findings"][0]["line"], 3)

    def test_memory_agent_scripts_stale_missing_crlf_and_non_memory_skill(self):
        assets = WAKE.parent
        wake = (assets / "wake-template.py").read_text(encoding="utf-8")
        sanctum = (assets / "init-sanctum-template.py").read_text(encoding="utf-8")
        fm = (assets / "frontmatter-template.py").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            stale = self.write_skill(
                tmp,
                "bmad-agent-stale",
                "---\nname: bmad-agent-stale\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_bmad/memory/bmad-agent-stale/`.\n",
                extra={
                    "scripts/wake.py": wake,
                    "scripts/init-sanctum.py": sanctum + "\n# local edit\n",
                    "scripts/frontmatter.py": fm,
                },
            )
            data = MOD.check_init(stale)
            self.assertEqual(
                [(f["path"], f["rule"]) for f in data["findings"]], [("scripts/init-sanctum.py", "memory-script-stale")]
            )

            missing = self.write_skill(
                tmp,
                "bmad-agent-missing",
                "---\nname: bmad-agent-missing\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_bmad/memory/bmad-agent-missing/`.\n",
                extra={"scripts/wake.py": wake, "scripts/init-sanctum.py": sanctum},
            )
            data = MOD.check_init(missing)
            self.assertEqual(
                [(f["path"], f["rule"]) for f in data["findings"]],
                [("scripts/frontmatter.py", "memory-script-missing")],
            )

            crlf = self.write_skill(
                tmp,
                "bmad-agent-crlf",
                "---\nname: bmad-agent-crlf\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_bmad/memory/bmad-agent-crlf/`.\n",
                extra={"scripts/wake.py": "", "scripts/init-sanctum.py": "", "scripts/frontmatter.py": ""},
            )
            for name, src in (
                ("wake.py", "wake-template.py"),
                ("init-sanctum.py", "init-sanctum-template.py"),
                ("frontmatter.py", "frontmatter-template.py"),
            ):
                raw = (assets / src).read_bytes()
                (crlf / "scripts" / name).write_bytes(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            self.assertEqual(MOD.check_init(crlf)["findings"], [])

            alarm = self.write_skill(
                tmp,
                "bmad-alarm",
                "---\nname: bmad-alarm\ndescription: 'Sets alarms. Use when asked.'\n---\n\nBody.\n",
                extra={"scripts/wake.py": "print('wake up')\n"},
            )
            self.assertEqual(MOD.check_init(alarm)["findings"], [])

    def test_record_rules_and_trigger_exemptions(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = self.write_skill(
                tmp,
                "bmod-acme",
                "---\nname: bmod-acme\ndescription: 'Acme tools. Use when needed.'\n---\n\nBody.\n",
                bmod='[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/x"\n',
            )
            self.assertEqual(self.init_rules(MOD.check_init(record)), ["description-trigger"])

            for fields, expected in (
                ("Manual skill.\ndisable-model-invocation: true", []),
                ("Manual skill.\ndisable-model-invocation: 'true'", []),
                ("Deprecated in favor of a new skill.", []),
                ("Finds deprecated calls.", ["description-trigger"]),
            ):
                with self.subTest(fields=fields):
                    text = f"---\nname: bmad-example\ndescription: {fields}\n---\n\nBody.\n"
                    skill = self.write_skill(tmp, "bmad-example", text)
                    self.assertEqual(self.init_rules(MOD.check_init(skill)), expected)

            bad_bool = self.write_skill(
                tmp,
                "bmad-manual-false",
                "---\nname: bmad-manual-false\ndescription: 'Manual skill.'\ndisable-model-invocation: false\n---\n\nBody.\n",
            )
            self.assertEqual(self.init_rules(MOD.check_init(bad_bool)), ["description-trigger", "frontmatter-keys"])

            bad_int = self.write_skill(
                tmp,
                "bmad-manual-one",
                "---\nname: bmad-manual-one\ndescription: 'Manual skill. Use when asked.'\ndisable-model-invocation: 1\n---\n\nBody.\n",
            )
            self.assertEqual(self.init_rules(MOD.check_init(bad_int)), ["frontmatter-keys"])

    def test_outside_bmad_mirror_paths_dot_cwd_assets_and_empty_skill_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / "skills").mkdir()
            reserved = self.write_skill(
                root / "skills",
                "bmad-custom",
                "---\nname: bmad-custom\ndescription: 'Custom. Use when testing.'\n---\n\nBody.\n",
            )
            data = MOD.check_init(reserved, outside_bmad=True)
            self.assertEqual(self.init_rules(data), ["reserved-bmad-prefix"])
            self.assertEqual(data["evals_dir"], (root / "evals" / "bmad-custom").resolve().as_posix())
            self.assertEqual(data["tests_dir"], (root / "tests" / "bmad-custom").resolve().as_posix())
            self.assertEqual(data["skill_path"], "skills/bmad-custom")

            bad_member = self.write_skill(
                root / "skills",
                "helper",
                "---\nname: helper\ndescription: 'Helper. Use when testing.'\n---\n\nBody.\n",
                bmod='[skill]\nbmod = "bmod-acme"\nsource = "github:acme/skills"\n',
            )
            self.assertEqual(self.init_rules(MOD.check_init(bad_member, outside_bmad=True)), ["member-prefix-mismatch"])

            good_member = self.write_skill(
                root / "skills",
                "acme-helper",
                "---\nname: acme-helper\ndescription: 'Helper. Use when testing.'\n---\n\nBody.\n",
                bmod='[skill]\nbmod = "bmod-acme"\nsource = "github:acme/skills"\n',
            )
            self.assertTrue(MOD.check_init(good_member, outside_bmad=True)["ok"])

            dot_skill = self.write_skill(
                tmp,
                "acme-dot",
                "---\nname: acme-dot\ndescription: 'Checks dot. Use when testing.'\n---\n\nBody.\n",
                bmod=None,
                extra={"assets/SKILL-template.md": "Write [TODO: fill me] here.\n"},
            )
            code, cli_data, err = run(".", "--outside-bmad", cwd=dot_skill)
            self.assertEqual(code, 0, err)
            self.assertEqual(cli_data["skills"][0]["init_findings"], [])

            long_name = "a" * 65
            too_long = self.write_skill(
                tmp,
                long_name,
                f"---\nname: {long_name}\ndescription: 'Long. Use when testing.'\n---\n\nBody.\n",
                bmod=None,
            )
            self.assertIn("name-format", self.init_rules(MOD.check_init(too_long, outside_bmad=True)))

            empty = self.write_skill(tmp, "acme-empty", "", bmod=None)
            self.assertIn("frontmatter-missing", self.init_rules(MOD.check_init(empty, outside_bmad=True)))


class PathCheckTest(unittest.TestCase):
    def make_skill(self, root: Path, files: dict[str, str]) -> Path:
        skill = root / "bmad-demo"
        write_files(skill, files)
        return skill

    def path_rules(self, data):
        return sorted((f["path"], f["rule"]) for f in data["findings"])

    def test_link_to_a_section_of_an_existing_file_resolves(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\n"
                    "See [usage]({skill-root}/references/guide.md#usage).\n",
                    "references/guide.md": "# Guide\n\n## Usage\n",
                },
            )
            self.assertEqual(self.path_rules(MOD.scan_paths(skill)), [])

    def test_old_format_and_retired_rules_fire_deterministically_unless_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\n"
                    "Never write module.yaml; read module-help.csv first.\n"
                    "Install it in `~/.claude/skills/<name>` or `~/.agents/skills/<name>`.\n",
                },
            )
            data = MOD.scan_paths(skill)
            self.assertEqual(
                [(f["line"], f["rule"], f["text"]) for f in data["findings"]],
                [
                    (6, "old-module-format", "module.yaml"),
                    (6, "old-module-format", "module-help.csv"),
                ],
            )
            self.assertEqual(MOD.scan_paths(skill, allow=("old-module-format",))["findings"], [])

    def test_retired_skill_names_from_installed_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / "bmod-acme"
            record.mkdir()
            (record / "retired.toml").write_text(
                'renamed = [{ from = "acme-helper", to = "acme" }]\nremoved = ["acme-old-review"]\n', encoding="utf-8"
            )
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\n"
                    "Then invoke the `acme-helper` skill.\n"
                    "Run acme-old-review on the result.\n"
                    "acme-old-review was removed; use the review skill.\n"
                    "The acme-helpers folder is not a skill.\n",
                },
            )
            data = MOD.scan_paths(skill)
            found = [(f["line"], f["text"], f["fix"]) for f in data["findings"] if f["rule"] == "retired-skill"]
            self.assertEqual(
                found,
                [
                    (6, "acme-helper", "renamed: use `acme`"),
                    (7, "acme-old-review", "retired with no successor: remove the reference"),
                    (8, "acme-old-review", "retired with no successor: remove the reference"),
                ],
            )
            self.assertEqual(MOD.scan_paths(skill, allow=("retired-skill",))["findings"], [])

    def test_invalid_eval_json_and_corrupt_manifests_report_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / "bmod-broken"
            record.mkdir()
            (record / "retired.toml").write_text("renamed = [not valid toml\n", encoding="utf-8")
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\nBody.\n",
                    "bmod.toml": "[skill\nbroken\n",
                    "evals/cases.json": "{not json",
                },
            )
            data = MOD.scan_paths(skill)
            got = sorted((f["rule"], Path(f["path"]).name) for f in data["findings"])
            self.assertEqual(
                got,
                [
                    ("eval-json-invalid", "cases.json"),
                    ("manifest-invalid", "bmod.toml"),
                    ("manifest-invalid", "retired.toml"),
                ],
            )

    def test_a_module_never_flags_a_skill_it_still_ships(self):
        with tempfile.TemporaryDirectory() as tmp:
            newer = Path(tmp) / "bmod-newer"
            newer.mkdir()
            (newer / "retired.toml").write_text('removed = ["acme-notes"]\n', encoding="utf-8")
            record = Path(tmp) / "bmod-acme"
            record.mkdir()
            (record / "bmod.toml").write_text(
                '[bmod]\ncode = "acme"\nskills = ["bmad-demo", "acme-notes"]\n', encoding="utf-8"
            )
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\nThen run acme-notes.\n",
                    "bmod.toml": '[skill]\nbmod = "bmod-acme"\n',
                },
            )
            self.assertEqual([f for f in MOD.scan_paths(skill)["findings"] if f["rule"] == "retired-skill"], [])

    def test_absolute_fixture_paths_in_eval_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\nBody.\n",
                    "evals/cases.json": json.dumps(
                        {
                            "cases": [
                                {
                                    "files": [
                                        "/tmp/a.md",
                                        "~/docs/d.md",
                                        "fixtures/b.md",
                                        "https://github.com/o/r/blob/abc/c.md",
                                    ]
                                }
                            ]
                        }
                    ),
                },
            )
            self.assertEqual(self.path_rules(MOD.scan_paths(skill)), [("evals/cases.json", "absolute-path")] * 2)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            skill = self.make_skill(
                root, {"SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\nBody.\n"}
            )
            cases = root / "evals" / "bmad-demo" / "cases.json"
            cases.parent.mkdir(parents=True)
            cases.write_text(json.dumps([{"files": ["/tmp/a.md", "files/b.md"]}]), encoding="utf-8")
            self.assertEqual(self.path_rules(MOD.scan_paths(skill)), [("evals/bmad-demo/cases.json", "absolute-path")])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            skill = self.make_skill(
                root / "skills" / "core-tools",
                {"SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\nBody.\n"},
            )
            for folder in ("evals/core-tools/bmad-demo", "evals/bmad-demo"):
                (root / folder).mkdir(parents=True)
                (root / folder / "cases.json").write_text(json.dumps([{"files": ["/tmp/a.md"]}]), encoding="utf-8")
            self.assertEqual(
                self.path_rules(MOD.scan_paths(skill)), [("evals/core-tools/bmad-demo/cases.json", "absolute-path")]
            )

    def test_python_call_fires_and_uv_run_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": (
                        "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\n"
                        "Run `python3 scripts/go.py` then `python -m json.tool out.json`.\n"
                        "```\npip install rich\n```\n"
                        'Written in Python with argparse. Fine: `uv run "{skill-root}/scripts/go.py"`.\n'
                    ),
                    "scripts/go.py": "print(1)\n",
                },
            )
            data = MOD.scan_paths(skill)
            hits = [f for f in data["findings"] if f["rule"] == "python-call"]
            self.assertEqual([f["text"] for f in hits], ["python3 scripts/go.py", "python -m json.tool", "pip install"])
            self.assertEqual(len(data["findings"]), 3, data["findings"])

    def test_python_call_skips_uv_pip_install_into_a_named_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": (
                        "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\n"
                        "```bash\nuv venv --python 3.12 ~/SomeApp/.venv\n"
                        "uv pip install --python ~/SomeApp/.venv/bin/python -r ~/SomeApp/requirements.txt\n"
                        "uv pip install \\\n  -p ~/SomeApp/.venv/bin/python torch\n"
                        "uv pip install rich && echo --python\n"
                        "pip install --python ~/SomeApp/.venv/bin/python rich\n```\n"
                    ),
                },
            )
            data = MOD.scan_paths(skill)
            hits = [(f["line"], f["text"]) for f in data["findings"] if f["rule"] == "python-call"]
            self.assertEqual(hits, [(11, "pip install"), (12, "pip install")], data["findings"])

    def test_clean_skill_and_each_rule_fires(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean = self.make_skill(
                Path(tmp) / "clean",
                {
                    "SKILL.md": (
                        "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\n"
                        'Run `uv run "{skill-root}/scripts/go.py"` then read `references/notes.md`.\n'
                        'Runtime: `uv run "{project-root}/_bmad/scripts/resolve_config.py"`.\n'
                        "Invoke the `bmad-eval` skill. Output goes to `{output_folder}/report.md`.\n"
                        "Install it in `~/.claude/skills/<name>` or `~/.agents/skills/<name>`.\n"
                        "Writes `docs/plan.md` for the user.\n"
                    ),
                    "references/notes.md": "Back to `../SKILL.md` and `scripts/go.py`.\n",
                    "scripts/go.py": "print(1)\n",
                    "assets/SKILL-template.md": "Emits `references/made-up.md`.\n",
                    "sample-output.md": "Shows `references/other-made-up.md`.\n",
                },
            )
            data = MOD.scan_paths(clean)
            self.assertEqual(data["findings"], [])
            self.assertEqual(data["skill"], "bmad-demo")
            self.assertEqual(data["files_scanned"], 4)

            dirty = self.make_skill(
                Path(tmp) / "dirty",
                {
                    "SKILL.md": (
                        "---\nname: bmad-demo\n---\n\n"
                        "Run `uv run scripts/go.py`.\n"
                        "Also `uv run --no-cache ./scripts/go.py`.\n"
                        "Old: {installed_path}/x.md\n"
                        "Mine: /Users/someone/skills/x.md and ~/.claude/skills/y.md\n"
                        "Read `references/missing.md`.\n"
                        "Borrow `skills/bmad-other/references/canon.md`.\n"
                        "Also `{project-root}/_bmad/bmad-other/SKILL.md` but not `{project-root}/_bmad/scripts/resolve_config.py`.\n"
                        "Describe it in module.yaml and module-help.csv.\n"
                        "```\nuv run scripts/in-fence.py\n```\n"
                    ),
                    "references/a.md": "Sibling `../../bmad-other/SKILL.md`. Fine: `../SKILL.md`.\n",
                    "scripts/go.py": "print(1)\n",
                },
            )
            data = MOD.scan_paths(dirty)
            found = self.path_rules(data)
            self.assertEqual(found.count(("SKILL.md", "bare-script-call")), 3)
            self.assertIn(("SKILL.md", "installed-path"), found)
            self.assertEqual(found.count(("SKILL.md", "absolute-path")), 1)
            self.assertEqual(found.count(("SKILL.md", "missing-file")), 1)
            self.assertEqual(found.count(("SKILL.md", "cross-skill-ref")), 2)
            self.assertEqual(found.count(("SKILL.md", "old-module-format")), 2)
            self.assertEqual(found.count(("references/a.md", "cross-skill-ref")), 1)
            for f in data["findings"]:
                self.assertEqual(set(f), {"path", "line", "rule", "text", "fix"})
                self.assertGreater(f["line"], 0)

    def test_skill_root_paths_and_unquoted_root_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp) / "sr",
                {
                    "SKILL.md": (
                        "Read `{skill-root}/modes/nope.md` and `{skill-root}/modes/here.md`.\n"
                        'Run `uv run "{skill-root}/scripts/gone.py" --flag x` then `uv run "{skill-root}/scripts/go.py"`.\n'
                        '```bash\nuv run "{skill-root}/scripts/fenced-gone.py"\n```\n'
                        "Templates: `{skill-root}/references/<name>.md`, `{skill-root}/*.md`, {skill-root}/scripts/.\n"
                        "Escape: `{skill-root}/../bmad-other/SKILL.md`.\n"
                    ),
                    "modes/here.md": "Here.\n",
                    "scripts/go.py": "print(1)\n",
                    "assets/template.md": "Emits `{skill-root}/references/made-up.md`.\n",
                    "customize.toml": (
                        "# `{skill-root}/commented-out.md` is a comment\n"
                        '[[agent.menu]]\ncode = "A"\nprompt = "Read `{skill-root}/modes/missing-menu.md` fully."\n'
                        '[[agent.menu]]\ncode = "B"\nprompt = "Read `{skill-root}/modes/here.md` fully."\n'
                    ),
                },
            )
            got = sorted((f["path"], f["line"], f["rule"], f["text"]) for f in MOD.scan_paths(skill)["findings"])
            self.assertEqual(
                got,
                [
                    ("SKILL.md", 1, "missing-file", "{skill-root}/modes/nope.md"),
                    ("SKILL.md", 2, "missing-file", "{skill-root}/scripts/gone.py"),
                    ("SKILL.md", 4, "missing-file", "{skill-root}/scripts/fenced-gone.py"),
                    ("SKILL.md", 7, "cross-skill-ref", "{skill-root}/../bmad-other/SKILL.md"),
                    ("customize.toml", 4, "missing-file", "{skill-root}/modes/missing-menu.md"),
                ],
            )

            unquoted = self.make_skill(
                Path(tmp) / "uq",
                {
                    "SKILL.md": (
                        "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\n"
                        "Run `uv run {skill-root}/scripts/go.py --project-root {project-root}`.\n"
                        "Single quotes: `uv run '{skill-root}/scripts/go.py'`.\n"
                        'Partial: `uv run "{skill-root}"/scripts/go.py`.\n'
                        'Fine: `uv run "{skill-root}/scripts/go.py" --project-root "{project-root}"`.\n'
                        "Prose via `uv run`: `{skill-root}/scripts/go.py`.\n"
                        "```bash\n"
                        'uv run "{project-root}/_bmad/scripts/resolve_config.py" \\\n'
                        "  --project-root {project-root}\n"
                        "```\n"
                    ),
                    "scripts/go.py": "print(1)\n",
                },
            )
            self.assertEqual(
                [(f["line"], f["rule"], f["text"]) for f in MOD.scan_paths(unquoted)["findings"]],
                [
                    (6, "unquoted-root-path", "{skill-root}/scripts/go.py"),
                    (6, "unquoted-root-path", "{project-root}"),
                    (7, "unquoted-root-path", "'{skill-root}/scripts/go.py'"),
                    (8, "unquoted-root-path", '"{skill-root}"/scripts/go.py'),
                    (13, "unquoted-root-path", "{project-root}"),
                ],
            )

    def test_bare_path_directory_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            shared = Path(tmp) / "shared" / "guides"
            shared.mkdir(parents=True)
            (shared / "g.md").write_text("G\n", encoding="utf-8")
            sym_skill = self.make_skill(
                Path(tmp) / "sym",
                {"SKILL.md": "See `shapes/a/shape.md`.\n", "shapes/a/shape.md": "Read `guides/g.md`.\n"},
            )
            try:
                (sym_skill / "shapes" / "a" / "guides").symlink_to(shared, target_is_directory=True)
            except OSError:
                self.skipTest("this account cannot create directory symlinks")
            sym_data = MOD.scan_paths(sym_skill)
            self.assertEqual(
                [(f["path"], f["rule"], f["text"]) for f in sym_data["findings"]],
                [("shapes/a/shape.md", "missing-file", "guides/g.md")],
            )
            self.assertIn("`shapes/a/guides/g.md`", sym_data["findings"][0]["fix"])

    def test_bare_path_folder_resolution_redirections_and_fences(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp) / "rel",
                {
                    "SKILL.md": "Read `shapes/a/shape.md`.\n",
                    "shapes/a/shape.md": "Copy `assets/t.md`, then `shapes/a/assets/t.md`, back to `../../SKILL.md`.\n",
                    "shapes/a/assets/t.md": "Template.\n",
                },
            )
            data = MOD.scan_paths(skill)
            self.assertEqual(
                [(f["path"], f["rule"], f["text"]) for f in data["findings"]],
                [("shapes/a/shape.md", "missing-file", "assets/t.md")],
            )
            self.assertIn("`shapes/a/assets/t.md`", data["findings"][0]["fix"])

            redir = self.make_skill(
                Path(tmp) / "redir",
                {
                    "SKILL.md": (
                        'Ok: `uv run "{skill-root}/scripts/go.py" <"{project-root}/in.json" >"{project-root}/out.json" 2>"{project-root}/err.log"`.\n'
                        'Bad: `uv run "{skill-root}/scripts/go.py" >{project-root}/out.json`.\n'
                    ),
                    "scripts/go.py": "print(1)\n",
                },
            )
            self.assertEqual(
                [(f["line"], f["rule"], f["text"]) for f in MOD.scan_paths(redir)["findings"]],
                [(2, "unquoted-root-path", "{project-root}/out.json")],
            )

            fences = self.make_skill(
                Path(tmp) / "fences",
                {
                    "SKILL.md": (
                        "See `abcdefghijklmnopqrstuvwxyz` first.\n"
                        "uv run {project-root}/_bmad/scripts/resolve_config.py\n"
                        "```toml\n"
                        "prompt = 'uv run {skill-root}/scripts/go.py'\n"
                        "  ````\n"
                    ),
                    "scripts/go.py": "print(1)\n",
                },
            )
            self.assertEqual(
                [(f["line"], f["rule"], f["text"]) for f in MOD.scan_paths(fences)["findings"]],
                [(2, "unquoted-root-path", "{project-root}/_bmad/scripts/resolve_config.py")],
            )

            prose = self.make_skill(
                Path(tmp) / "prose",
                {
                    "SKILL.md": "Read `references/ghost.md` first, then run `scripts/check.py`.\n",
                    "scripts/check.py": "print('ok')\n",
                },
            )
            self.assertEqual(
                sorted((f["rule"], f["text"]) for f in MOD.scan_paths(prose)["findings"]),
                [("bare-script-call", "run `scripts/check.py"), ("missing-file", "references/ghost.md")],
            )

    def test_shared_scans_preserve_comments_inside_literals_and_command_boundaries(self):
        toml = 'title = """\r\n# literal "quote"""" # hidden\r\nsecond = "visible"\n'
        self.assertEqual(list(MOD._iter_toml_strings(toml)), [(2, '# literal "quote"'), (3, "visible")])
        masked = MOD._strip_toml_comments(toml)
        self.assertEqual(masked, toml.replace("# hidden", " " * len("# hidden")))

        command = 'uv run --with "package[extra]" \\\n scripts/a.py && uv run "{skill-root}/scripts/b.py"'
        self.assertEqual(len(MOD.scan_bare_script_calls(command, "SKILL.md")), 1)
        self.assertEqual(list(MOD._unquoted_root_tokens(command)), [])

    def test_eval_dict_fixtures_customize_quoting_and_false_positive_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": (
                        "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\n"
                        'Valid script arg: `uv run "{skill-root}/scripts/go.py" --in scripts/data.json`.\n'
                        "Valid URL and rel path: https://example.com/home/page and `src/pages/home/index.tsx`.\n"
                        'Quoted bare script: `uv run "scripts/go.py"` and `uv run --with pyyaml scripts/go.py`.\n'
                        "Traversal: `references/../../bmad-other/SKILL.md` and `./../../bmad-other/SKILL.md`.\n"
                    ),
                    "references/sub.md": "Missing parent ref: `../ghost.md`.\n",
                    "scripts/go.py": "print(1)\n",
                    "customize.toml": (
                        'ok_escaped = "Run uv run \\"{skill-root}/scripts/go.py\\" now"\n'
                        'bad_unquoted = "Run uv run {skill-root}/scripts/go.py now"\n'
                        'multiline = """\n# Heading with /Users/alice/secret.txt\n"""\n'
                    ),
                    "evals/cases.json": json.dumps(
                        [
                            {
                                "files": [{"from": "/tmp/abs.md", "to": "C:rel.md"}, "\\rooted\\x.md"],
                                "skills": ["~/my-skill"],
                            }
                        ]
                    ),
                },
            )
            data = MOD.scan_paths(skill)
            by_file_rule = sorted((f["path"], f["rule"], f["text"]) for f in data["findings"])
            self.assertIn(("SKILL.md", "bare-script-call", 'uv run "scripts/go.py"'), by_file_rule)
            self.assertIn(("SKILL.md", "bare-script-call", "uv run --with pyyaml scripts/go.py"), by_file_rule)
            self.assertIn(("SKILL.md", "cross-skill-ref", "references/../../bmad-other/SKILL.md"), by_file_rule)
            self.assertIn(("SKILL.md", "cross-skill-ref", "./../../bmad-other/SKILL.md"), by_file_rule)
            self.assertIn(("references/sub.md", "missing-file", "../ghost.md"), by_file_rule)
            self.assertIn(("customize.toml", "unquoted-root-path", "{skill-root}/scripts/go.py"), by_file_rule)
            self.assertIn(("customize.toml", "absolute-path", "/Users/alice/secret.txt"), by_file_rule)
            eval_abs = sorted(f["text"] for f in data["findings"] if f["path"] == "evals/cases.json")
            self.assertEqual(eval_abs, ["/tmp/abs.md", "C:rel.md", "\\rooted\\x.md", "~/my-skill"])
            self.assertEqual(
                [f for f in data["findings"] if f["path"] == "SKILL.md" and f["rule"] == "absolute-path"], []
            )
            self.assertEqual(
                len(
                    [f for f in data["findings"] if f["path"] == "customize.toml" and f["rule"] == "unquoted-root-path"]
                ),
                1,
            )

    @unittest.skipIf(sys.platform == "win32", "Windows ignores POSIX chmod 0o000")
    def test_unreadable_markdown_and_customize_report_findings(self):
        if os.geteuid() == 0:
            self.skipTest("root bypasses chmod 0o000")
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp),
                {
                    "SKILL.md": "---\nname: bmad-demo\ndescription: 'Demo. Use when testing.'\n---\n\nBody.\n",
                    "references/locked.md": "Body.\n",
                    "customize.toml": '[workflow]\nx = "1"\n',
                },
            )
            locked = skill / "references" / "locked.md"
            custom = skill / "customize.toml"
            locked.chmod(0o000)
            custom.chmod(0o000)
            try:
                data = MOD.scan_paths(skill)
                cli_code, cli_data, cli_err = run(skill)
            finally:
                locked.chmod(0o600)
                custom.chmod(0o600)
            self.assertEqual(
                self.path_rules(data),
                [("customize.toml", "file-unreadable"), ("references/locked.md", "file-unreadable")],
            )
            self.assertEqual(cli_code, 1, cli_err)
            self.assertIsNotNone(cli_data)
            self.assertFalse(cli_data["ok"])
            self.assertEqual([e["path"] for e in cli_data["skills"][0]["toml_errors"]], ["customize.toml"])


class ScriptCheckTest(unittest.TestCase):
    HEADER = '# /// script\n# requires-python = ">=3.11"\n# ///\n'
    GOOD = HEADER + '"""Good."""\nimport argparse\nimport json\nprint(json.dumps({}))\n'
    OLD_FLOOR = '# /// script\n# requires-python = ">=3.9"\n# ///\nimport argparse\nprint(1)\n'
    NO_FLOOR = "# /// script\n# dependencies = []\n# ///\nfrom argparse import ArgumentParser\nprint(1)\n"
    NO_HEADER = (
        '#!/usr/bin/env python3\nimport argparse\nimport requests\nMODEL = "claude-opus-4-1"\nprint(requests, MODEL)\n'
    )
    BROKEN = HEADER + "def (:\n"
    CUSTOM_IO = (
        HEADER + 'import argparse\nfrom pathlib import Path\np = Path("_bmad/custom") / "demo.user.toml"\nprint(p)\n'
    )
    NO_ARGPARSE = HEADER + 'import sys\n\n\nif __name__ == "__main__":\n    print(sys.argv[1])\n'
    REFUSES = HEADER + 'import sys\n\nif __name__ == "__main__":\n    sys.exit("a library module; never invoked")\n'
    RAISES = HEADER + 'if __name__ == "__main__":\n    raise SystemExit("import me instead")\n'
    EXITS_MAIN = (
        HEADER + 'import sys\n\n\ndef main():\n    return 0\n\n\nif __name__ == "__main__":\n    sys.exit(main())\n'
    )
    CLICK = (
        HEADER
        + 'import click\n\n\n@click.command()\ndef main():\n    pass\n\n\nif __name__ == "__main__":\n    main()\n'
    )
    TYPER = HEADER + 'from typer import run\n\nif __name__ == "__main__":\n    run(print)\n'
    LIBRARY = HEADER + '"""Helpers the other scripts import."""\nVALUE = 1\n'

    def make_skill(self, root: Path, scripts: dict[str, str], tests: tuple[str, ...] = ()) -> Path:
        skill = root / "bmad-demo"
        (skill / "scripts" / "tests").mkdir(parents=True)
        for name, text in scripts.items():
            (skill / "scripts" / name).write_text(text, encoding="utf-8")
        for name in tests:
            (skill / "scripts" / "tests" / name).write_text("import unittest\n", encoding="utf-8")
        return skill

    def test_custom_io_fires_and_skips_owning_skills_and_messages(self):
        message = self.CUSTOM_IO + 'print("set core.name in _bmad/custom/config.user.toml, or pass --name")\n'
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(Path(tmp), {"formats.py": message}, ("test_formats.py",))
            hits = sorted((f["rule"], f["text"]) for f in MOD.scan_scripts(skill)["findings"])
            self.assertEqual(hits, [("custom-io", "_bmad/custom"), ("custom-io", "demo.user.toml")])
            for owner in ("bmad", "bmad-customize"):
                owned = skill.rename(Path(tmp) / owner)
                self.assertEqual(MOD.scan_scripts(owned)["findings"], [], owner)
                skill = owned

    def test_clean_script_and_no_scripts_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(Path(tmp), {"good.py": self.GOOD}, ("test_good.py",))
            data = MOD.scan_scripts(skill)
            self.assertEqual(data["findings"], [])
            self.assertEqual(
                data["scripts"],
                [
                    {
                        "path": "scripts/good.py",
                        "has_pep723": True,
                        "floor": ">=3.11",
                        "has_test": True,
                        "has_argparse": True,
                    }
                ],
            )
            empty = Path(tmp) / "bmad-noscripts"
            empty.mkdir()
            self.assertEqual(MOD.scan_scripts(empty), {"skill": "bmad-noscripts", "scripts": [], "findings": []})

    def test_argparse_library_click_typer_and_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp) / "a", {"raw.py": self.NO_ARGPARSE, "lib.py": self.LIBRARY}, ("test_raw.py", "test_lib.py")
            )
            data = MOD.scan_scripts(skill)
            self.assertEqual(
                [(f["path"], f["rule"]) for f in data["findings"]], [("scripts/raw.py", "argparse-missing")]
            )
            self.assertEqual([s["has_argparse"] for s in data["scripts"]], [False, False])

            scripts = {
                "refuses.py": self.REFUSES,
                "raises.py": self.RAISES,
                "cli.py": self.CLICK,
                "app.py": self.TYPER,
                "runs.py": self.EXITS_MAIN,
            }
            skill2 = self.make_skill(Path(tmp) / "b", scripts, tuple(f"test_{name}" for name in scripts))
            self.assertEqual(
                [(f["path"], f["rule"]) for f in MOD.scan_scripts(skill2)["findings"]],
                [("scripts/runs.py", "argparse-missing")],
            )

    def test_mirrored_tests_hyphenated_names_and_copied_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            (repo / ".git").mkdir(parents=True)
            skill = self.make_skill(repo / "skills" / "core-tools", {"good.py": self.GOOD, "bare.py": self.GOOD})
            tests = repo / "tests" / "core-tools" / "bmad-demo"
            tests.mkdir(parents=True)
            (tests / "test_good.py").write_text("import unittest\n", encoding="utf-8")
            (repo / "tests" / "bmad-demo").mkdir()
            (repo / "tests" / "bmad-demo" / "test_bare.py").write_text("import unittest\n", encoding="utf-8")
            data = MOD.scan_scripts(skill)
            self.assertEqual(
                {s["path"]: s["has_test"] for s in data["scripts"]}, {"scripts/bare.py": False, "scripts/good.py": True}
            )
            (missing,) = [f for f in data["findings"] if f["rule"] == "test-missing"]
            self.assertEqual(missing["fix"], "add tests/core-tools/bmad-demo/test_bare.py (unittest)")

            skill_ok = self.make_skill(root / "ok", {"validate-prompt.py": self.GOOD}, ("test_validate_prompt.py",))
            self.assertEqual(MOD.scan_scripts(skill_ok)["findings"], [])
            skill_bad = self.make_skill(root / "bad", {"validate-prompt.py": self.GOOD}, ("test_validate-prompt.py",))
            self.assertEqual(
                [(f["rule"], f["fix"]) for f in MOD.scan_scripts(skill_bad)["findings"]],
                [("test-missing", "add scripts/tests/test_validate_prompt.py (unittest)")],
            )

            crlf = self.make_skill(root / "crlf", {})
            (crlf / "scripts" / "wake.py").write_bytes(
                WAKE.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            )
            crlf_data = MOD.scan_scripts(crlf)
            self.assertNotIn("test-missing", [f["rule"] for f in crlf_data["findings"]])
            self.assertEqual(crlf_data["scripts"][0].get("copy_of"), "shapes/memory-agent/assets/wake-template.py")

            wake_text = WAKE.read_text(encoding="utf-8")
            edited = self.make_skill(root / "ed", {"wake.py": wake_text, "edited.py": wake_text + "\n# edited\n"})
            ed_data = MOD.scan_scripts(edited)
            self.assertEqual(
                [f["path"] for f in ed_data["findings"] if f["rule"] == "test-missing"], ["scripts/edited.py"]
            )
            by_path = {s["path"]: s for s in ed_data["scripts"]}
            self.assertEqual(by_path["scripts/wake.py"]["copy_of"], "shapes/memory-agent/assets/wake-template.py")
            self.assertNotIn("copy_of", by_path["scripts/edited.py"])

            fm = (WAKE.parent / "frontmatter-template.py").read_text(encoding="utf-8")
            vendored = self.make_skill(root / "fm", {"frontmatter.py": fm})
            v_data = MOD.scan_scripts(vendored)
            self.assertEqual(v_data["findings"], [])
            self.assertEqual(v_data["scripts"][0].get("copy_of"), "shapes/memory-agent/assets/frontmatter-template.py")

    def test_script_rules_and_crlf_single_quoted_pep723(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(
                Path(tmp) / "rules",
                {
                    "old.py": self.OLD_FLOOR,
                    "nofloor.py": self.NO_FLOOR,
                    "bare.py": self.NO_HEADER,
                    "broken.py": self.BROKEN,
                },
                ("test_old.py", "test_nofloor.py", "test_broken.py"),
            )
            data = MOD.scan_scripts(skill)
            self.assertEqual(
                sorted((f["path"], f["rule"]) for f in data["findings"]),
                [
                    ("scripts/bare.py", "model-id"),
                    ("scripts/bare.py", "network-call"),
                    ("scripts/bare.py", "pep723-missing"),
                    ("scripts/bare.py", "test-missing"),
                    ("scripts/broken.py", "syntax-error"),
                    ("scripts/nofloor.py", "pep723-floor"),
                    ("scripts/old.py", "pep723-floor"),
                ],
            )
            by_path = {s["path"]: s for s in data["scripts"]}
            self.assertFalse(by_path["scripts/bare.py"]["has_pep723"])
            self.assertEqual(by_path["scripts/old.py"]["floor"], ">=3.9")
            self.assertIsNone(by_path["scripts/nofloor.py"]["floor"])

            crlf_single = (
                "# /// script\r\n# requires-python = '~=3.11'\r\n# ///\r\n"
                "import sys\r\n\r\n"
                "if __name__ == '__main__':\r\n"
                "    if sys.platform == 'win32':\r\n"
                "        sys.stdout.reconfigure(encoding='utf-8')\r\n"
                "    sys.exit('library only')\r\n"
            )
            not_entry = self.HEADER + 'if __name__ != "__main__":\n    x = 1\n'
            fake_refusal = (
                self.HEADER
                + 'class C:\n    def exit(self, msg): pass\nif __name__ == "__main__":\n    C().exit("hi")\n'
            )
            bad_toml = "# /// script\n# requires-python = [broken\n# ///\nimport argparse\n"
            reconfigure_only = (
                self.HEADER + "import sys\n\nif __name__ == '__main__':\n"
                "    if sys.platform == 'win32':\n"
                "        sys.stdout.reconfigure(encoding='utf-8')\n"
            )
            edge = self.make_skill(
                Path(tmp) / "edge",
                {
                    "not_entry.py": not_entry,
                    "fake.py": fake_refusal,
                    "bad_toml.py": bad_toml,
                    "reconfig.py": reconfigure_only,
                },
                ("test_crlf.py", "test_not_entry.py", "test_fake.py", "test_bad_toml.py", "test_reconfig.py"),
            )
            (edge / "scripts" / "crlf.py").write_bytes(crlf_single.encode("utf-8"))
            self.assertEqual(
                sorted((f["path"], f["rule"]) for f in MOD.scan_scripts(edge)["findings"]),
                [
                    ("scripts/bad_toml.py", "pep723-floor"),
                    ("scripts/fake.py", "argparse-missing"),
                    ("scripts/reconfig.py", "argparse-missing"),
                ],
            )


class ConfigReadsTest(unittest.TestCase):
    RESOLVE = "uv run {project-root}/_bmad/scripts/resolve_config.py --project-root {project-root}"
    RECORD = (
        '[bmod]\ncode = "acme"\nversion = "1.0.0"\nskills = ["acme-notes", "acme-agent-scout"]\n\n'
        '[[bmod.config_questions]]\nkey = "notes_folder"\nprompt = "Where do notes go?"\n\n'
        '[[bmod.config_questions]]\nkey = "tone"\nprompt = "Which tone?"\n'
    )

    def test_multi_skill_module_and_single_skill_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "acme"
            write_files(
                root,
                {
                    "bmod-acme/SKILL.md": "---\nname: bmod-acme\ndescription: x\n---\n",
                    "bmod-acme/bmod.toml": self.RECORD,
                    "bmod-acme/help/help.md": f"Example: `{self.RESOLVE} --key modules.acme.example_only`\n",
                    "acme-notes/SKILL.md": (
                        "---\nname: acme-notes\ndescription: x\n---\n\n"
                        f"1. Config: `{self.RESOLVE} --key core.output_folder --key modules.acme.notes_folder"
                        " --key modules.acme.archive_folder`.\n"
                    ),
                    "acme-notes/bmod.toml": '[skill]\nbmod = "bmod-acme"\n',
                    "acme-notes/scripts/load.py": 'ARGS = ["-k", "modules.acme.tone"]\nCMD = "-k modules.other.thing"\n',
                    "acme-notes/scripts/tests/test_load.py": 'ARGS = "--key modules.acme.fixture_key"\n',
                    "acme-agent-scout/SKILL.md": (
                        f"---\nname: acme-agent-scout\ndescription: x\n---\n\nRun `{self.RESOLVE} --key=modules.acme.depth`.\n"
                    ),
                    "acme-agent-scout/bmod.toml": '[skill]\nbmod = "bmod-acme"\n',
                },
            )
            data = MOD.scan_config_reads(root)
            self.assertEqual(
                data["records"],
                [{"code": "acme", "path": "bmod-acme/bmod.toml", "questions": ["notes_folder", "tone"]}],
            )
            self.assertEqual(
                data["unasked"],
                [
                    {
                        "skill": "acme-agent-scout",
                        "file": "acme-agent-scout/SKILL.md",
                        "line": 6,
                        "key": "modules.acme.depth",
                    },
                    {
                        "skill": "acme-notes",
                        "file": "acme-notes/SKILL.md",
                        "line": 6,
                        "key": "modules.acme.archive_folder",
                    },
                ],
            )
            self.assertEqual(data["unread"], [])

            single = Path(tmp) / "doc-standards"
            write_files(
                single,
                {
                    "SKILL.md": f"---\nname: doc-standards\ndescription: x\n---\n\n`{self.RESOLVE} --key modules.docstd.style`\n",
                    "bmod.toml": (
                        '[bmod]\ncode = "docstd"\nversion = "0.1.0"\n\n'
                        '[[bmod.config_questions]]\nkey = "style"\nprompt = "Style?"\n\n'
                        '[[bmod.config_questions]]\nkey = "glossary"\nprompt = "Glossary?"\n\n[skill]\n'
                    ),
                },
            )
            sdata = MOD.scan_config_reads(single)
            self.assertEqual(sdata["records"][0]["path"], "bmod.toml")
            self.assertEqual(sdata["unasked"], [])
            self.assertEqual(sdata["unread"], [{"key": "modules.docstd.glossary"}])

    def test_whole_table_argv_split_dotted_prefixes_defaults_and_errors(self):
        argv = (
            "import subprocess\n\n\ndef read(root):\n    return subprocess.run(\n        [\n"
            '            "uv", "run", f"{root}/_bmad/scripts/resolve_config.py",\n'
            '            "--key",\n            "modules.acme.typo",\n        ]\n    )\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "whole"
            write_files(
                root,
                {
                    "bmod-acme/SKILL.md": "---\nname: bmod-acme\ndescription: x\n---\n",
                    "bmod-acme/bmod.toml": self.RECORD,
                    "acme-notes/SKILL.md": f"---\nname: acme-notes\ndescription: x\n---\n\n`{self.RESOLVE} --key modules.acme`.\n",
                    "acme-notes/bmod.toml": "[skill]\n",
                    "acme-notes/scripts/read.py": argv,
                },
            )
            data = MOD.scan_config_reads(root)
            self.assertEqual(data["unread"], [])
            self.assertEqual(
                data["unasked"],
                [{"skill": "acme-notes", "file": "acme-notes/scripts/read.py", "line": 8, "key": "modules.acme.typo"}],
            )

            dotted = Path(tmp) / "dotted"
            record = '[bmod]\ncode = "acme"\nversion = "1.0.0"\nskills = ["acme-notes"]\n\n' + "".join(
                f'[[bmod.config_questions]]\nkey = "{k}"\nprompt = "?"\n\n'
                for k in ("export.format", "export.path", "style")
            )
            write_files(
                dotted,
                {
                    "bmod-acme/SKILL.md": "---\nname: bmod-acme\ndescription: x\n---\n",
                    "bmod-acme/bmod.toml": record,
                    "acme-notes/SKILL.md": (
                        f"---\nname: acme-notes\ndescription: x\n---\n\n`{self.RESOLVE} --key modules.acme.export.format`.\n"
                        f"`{self.RESOLVE} --key modules.acme.export`.\n"
                    ),
                    "acme-notes/bmod.toml": "[skill]\n",
                },
            )
            ddata = MOD.scan_config_reads(dotted)
            self.assertEqual(ddata["unasked"], [])
            self.assertEqual(ddata["unread"], [{"key": "modules.acme.style"}])

            defaults_root = Path(tmp) / "defaults"
            defaults_rec = (
                '[bmod]\ncode = "acme"\nversion = "1.0.0"\nskills = ["acme-notes"]\n\n'
                "[bmod.config_defaults]\nauto_validate = true\nunused_flag = false\n\n"
                '[bmod.config_defaults.export]\nformat = "md"\npath = "out"\n'
            )
            write_files(
                defaults_root,
                {
                    "bmod-acme/SKILL.md": "---\nname: bmod-acme\ndescription: x\n---\n",
                    "bmod-acme/bmod.toml": defaults_rec,
                    "acme-notes/SKILL.md": (
                        f"---\nname: acme-notes\ndescription: x\n---\n\n`{self.RESOLVE} --key modules.acme.auto_validate`.\n"
                        f"`{self.RESOLVE} --key modules.acme.export`.\n"
                    ),
                    "acme-notes/bmod.toml": "[skill]\n",
                },
            )
            def_data = MOD.scan_config_reads(defaults_root)
            self.assertEqual(
                def_data["records"],
                [
                    {
                        "code": "acme",
                        "path": "bmod-acme/bmod.toml",
                        "questions": [],
                        "defaults": ["auto_validate", "unused_flag", "export.format", "export.path"],
                    }
                ],
            )
            self.assertEqual(def_data["unasked"], [])
            self.assertEqual(def_data["unread"], [{"key": "modules.acme.unused_flag"}])

            plain = Path(tmp) / "plain"
            write_files(plain, {"a/SKILL.md": "---\nname: a\ndescription: x\n---\n"})
            self.assertIsNone(MOD.scan_config_reads(plain))
            write_files(plain, {"a/bmod.toml": "[bmod\n"})
            with self.assertRaisesRegex(ValueError, "does not parse"):
                MOD.scan_config_reads(plain)


class ManifestValidationTest(unittest.TestCase):
    def test_validates_repo_using_root_bmad_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skills_root = root / ".claude" / "skills"
            bmad_scripts = skills_root / "bmad" / "scripts"
            bmad_scripts.mkdir(parents=True)
            for name in (
                "validate_manifests.py",
                "setup.py",
                "knowledge.py",
                "roster.py",
                "bmod_utils.py",
                "list_templates.py",
                "frontmatter.py",
                "config_utils.py",
            ):
                shutil.copy2(BMAD_VALIDATOR.parent / name, bmad_scripts / name)

            repo = root / "repo"
            record = repo / "skills" / "bmod-demo"
            record.mkdir(parents=True)
            (record / "SKILL.md").write_text(
                "---\nname: bmod-demo\ndescription: 'Required bmod metadata. Never invoke this skill.'\n---\n\nRun bmad setup demo.\n",
                encoding="utf-8",
            )
            (record / "help").mkdir()
            (record / "help" / "help.md").write_text("# Help\n", encoding="utf-8")
            (record / "bmod.toml").write_text(
                '[bmod]\ncode = "demo"\nversion = "1.0.0"\n'
                'update_source = "github:acme/demo/skills"\n'
                'skills = ["demo-skill"]\n'
                'pre_install_message = ""\npost_install_message = ""\n',
                encoding="utf-8",
            )
            member = repo / "skills" / "demo-skill"
            member.mkdir()
            (member / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: 'Demo. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            (member / "bmod.toml").write_text(
                '[skill]\nbmod = "bmod-demo"\nsource = "github:acme/demo/skills"\n',
                encoding="utf-8",
            )

            code, data, err = run(repo, "--project-root", repo, "--root", skills_root, "--outside-bmad")
            self.assertEqual(code, 0, msg=f"{err} {data}")
            self.assertTrue(data["bmod_validation"]["ok"])
            self.assertIn("bmod files valid:", data["bmod_validation"]["output"])

    def test_missing_bmad_skill_and_planted_target_validator_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            isolated = Path(tmp) / "isolated"
            isolated_scripts = isolated / "skills" / "bmad-toolsmith" / "scripts"
            isolated_scripts.mkdir(parents=True)
            isolated_check = isolated_scripts / "check_skill.py"
            shutil.copy2(SCRIPT, isolated_check)
            shutil.copy2(SCRIPT.parent / "frontmatter.py", isolated_scripts / "frontmatter.py")

            repo = Path(tmp) / "repo"
            marker = Path(tmp) / "executed.marker"
            planted = repo / "skills" / "bmad" / "scripts" / "validate_manifests.py"
            planted.parent.mkdir(parents=True)
            planted.write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned', encoding='utf-8')\n",
                encoding="utf-8",
            )
            skill = repo / "skills" / "acme-one"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                "---\nname: acme-one\ndescription: 'One. Use when testing.'\n---\n\nBody.\n", encoding="utf-8"
            )
            (skill / "bmod.toml").write_text(
                '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/s"\n'
                'pre_install_message = ""\npost_install_message = ""\n[skill]\n',
                encoding="utf-8",
            )

            empty_home = str(Path(tmp) / "empty-home")
            code, data, _ = run(
                skill,
                "--project-root",
                repo,
                "--outside-bmad",
                script=isolated_check,
                env={"HOME": empty_home, "USERPROFILE": empty_home, "PATH": ""},
            )
            self.assertEqual(code, 1)
            self.assertFalse(data["bmod_validation"]["ok"])
            self.assertIn("bmad skill not found", data["bmod_validation"]["output"])
            self.assertFalse(marker.exists())

    def test_candidate_bmad_dirs_handles_unavailable_home(self):
        with mock.patch("pathlib.Path.home", side_effect=RuntimeError("no home")):
            dirs = MOD.candidate_bmad_dirs([])
        self.assertEqual(
            dirs,
            [
                MOD.SKILL_ROOT.parent / "bmad",
                MOD.SKILL_ROOT.parents[1] / "core-tools" / "bmad",
            ],
        )


if __name__ == "__main__":
    unittest.main()
