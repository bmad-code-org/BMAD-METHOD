"""Tests for init_skill.py: scaffolding each shape and checking skills for the frontmatter and bmod rules."""

import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-toolsmith/scripts/init_skill.py"
FRONTMATTER = SCRIPT.parents[3] / "core-tools" / "bmad" / "scripts" / "frontmatter.py"
sys.path.insert(0, str(FRONTMATTER.parent))
import frontmatter  # noqa: E402

GOOD_DESCRIPTION = "Counts things in a folder. Use when the user asks how big a skill is."


def run(*args, script=SCRIPT):
    res = subprocess.run([sys.executable, str(script), *[str(a) for a in args]], capture_output=True, text=True)
    data = json.loads(res.stdout) if res.stdout.strip().startswith("{") else None
    return res.returncode, data, res.stderr


def rules(data):
    return sorted(f["rule"] for f in data["findings"])


class CreateTest(unittest.TestCase):
    def test_plain_skill_with_dirs_and_skill_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, err = run(
                "--name",
                "bmad-demo",
                "--dest",
                tmp,
                "--shape",
                "plain-skill",
                "--dirs",
                "references,scripts",
                "--bmod",
                "bmod-example",
                "--source",
                "github:acme/example/skills",
                "--description",
                GOOD_DESCRIPTION,
            )
            self.assertEqual(code, 0, err)
            skill = Path(tmp) / "bmad-demo"
            self.assertEqual(data["created"], ["SKILL.md", "bmod.toml", "references/", "scripts/"])
            self.assertEqual(data["shape"], "plain-skill")
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\nname: bmad-demo\ndescription: "))
            self.assertIn("# bmad-demo", text)
            bmod = tomllib.loads((skill / "bmod.toml").read_text(encoding="utf-8"))
            self.assertEqual(bmod, {"skill": {"bmod": "bmod-example", "source": "github:acme/example/skills"}})
            self.assertTrue((skill / "references").is_dir())
            # The new skill passes its own check.
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0, data)
            self.assertEqual(data["bmod"], "ok")

    def test_a_multiline_description_is_written_and_read_back_whole(self):
        description = "Counts things --- carefully.\nUse when the user asks: how big is it?"
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run(
                "--name", "bmad-demo", "--dest", tmp, "--shape", "plain-skill", "--description", description
            )
            self.assertEqual(code, 0, err)
            fields, body = frontmatter.split((Path(tmp) / "bmad-demo" / "SKILL.md").read_text(encoding="utf-8"))
            self.assertEqual(frontmatter.load(fields), {"name": "bmad-demo", "description": description})
            self.assertEqual(body, "\n# bmad-demo\n")
            code, data, _ = run("--check", Path(tmp) / "bmad-demo")
            self.assertEqual(code, 0, data)

    def test_uses_vendored_frontmatter_without_bmad_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills = Path(tmp) / "skills"
            shutil.copytree(SCRIPT.parents[1], skills / "bmad-toolsmith")
            script = skills / "bmad-toolsmith" / "scripts" / "init_skill.py"
            code, data, err = run("--name", "bmad-demo", "--dest", tmp, "--shape", "plain-skill", script=script)
            self.assertEqual(code, 0, err)
            self.assertTrue(data["ok"])
            self.assertTrue((Path(tmp) / "bmad-demo" / "SKILL.md").is_file())

    def test_doc_templates_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, err = run(
                "--name",
                "acme-agent-vic",
                "--dest",
                tmp,
                "--shape",
                "agent",
                "--dirs",
                "doc-templates",
                "--description",
                GOOD_DESCRIPTION,
            )
            self.assertEqual(code, 0, err)
            self.assertIn("doc-templates/", data["created"])
            self.assertTrue((Path(tmp) / "acme-agent-vic" / "doc-templates").is_dir())

    def test_no_bmod_without_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "bmad-demo"
            code, data, err = run(
                "--name", "bmad-demo", "--dest", tmp, "--shape", "plain-skill", "--description", GOOD_DESCRIPTION
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(data["created"], ["SKILL.md"])
            self.assertFalse((target / "bmod.toml").exists())
            code, data, _ = run("--check", target)
            self.assertEqual(code, 0, data)
            self.assertEqual(data["bmod"], "absent")

    def test_placeholder_description_fails_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = run("--name", "bmad-demo", "--dest", tmp, "--shape", "script-utility")
            self.assertEqual(code, 0)
            code, data, _ = run("--check", Path(tmp) / "bmad-demo")
            self.assertEqual(code, 1)
            # The placeholder carries "Use when", so only the TODO marker fails the check.
            self.assertEqual(rules(data), ["todo-left"])

    def test_single_skill_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = run(
                "--name",
                "bmad-changelog",
                "--dest",
                tmp,
                "--shape",
                "single-skill-module",
                "--source",
                "github:acme/changelog",
                "--description",
                GOOD_DESCRIPTION,
            )
            self.assertEqual(code, 0)
            bmod = tomllib.loads((Path(tmp) / "bmad-changelog" / "bmod.toml").read_text(encoding="utf-8"))
            self.assertEqual(
                bmod["bmod"], {"code": "changelog", "version": "0.1.0", "update_source": "github:acme/changelog"}
            )
            self.assertEqual(bmod["skill"], {})
            code, data, _ = run("--check", Path(tmp) / "bmad-changelog")
            self.assertEqual(code, 0, data)

    def test_multi_skill_module_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = run(
                "--name",
                "bmod-acme",
                "--dest",
                tmp,
                "--shape",
                "multi-skill-module",
                "--source",
                "github:acme/x/skills",
            )
            self.assertEqual(code, 0)
            skill = Path(tmp) / "bmod-acme"
            bmod = tomllib.loads((skill / "bmod.toml").read_text(encoding="utf-8"))
            self.assertEqual(
                bmod,
                {"bmod": {"code": "acme", "version": "0.1.0", "update_source": "github:acme/x/skills", "skills": []}},
            )
            self.assertIn(
                "Required bmod metadata. Never invoke this skill.", (skill / "SKILL.md").read_text(encoding="utf-8")
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0, data)
            code, _, _ = run("--name", "bmad-acme", "--dest", tmp, "--shape", "multi-skill-module")
            self.assertEqual(code, 1)

    def test_refuses_bad_name_existing_folder_and_unknown_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, _ = run("--name", "Bad_Name", "--dest", tmp, "--shape", "plain-skill")
            self.assertEqual(code, 1)
            self.assertFalse(data["ok"])
            (Path(tmp) / "bmad-taken").mkdir()
            code, _, _ = run("--name", "bmad-taken", "--dest", tmp, "--shape", "plain-skill")
            self.assertEqual(code, 1)
            code, _, _ = run("--name", "bmad-new", "--dest", tmp, "--shape", "plain-skill", "--dirs", "steps")
            self.assertEqual(code, 1)
            code, _, _ = run("--name", "bmad-new", "--dest", tmp)
            self.assertEqual(code, 2)


class CheckTest(unittest.TestCase):
    def write_skill(self, tmp, name, skill_md, bmod="[skill]\n", extra=None):
        skill = Path(tmp) / name
        skill.mkdir()
        (skill / "SKILL.md").write_text(skill_md, encoding="utf-8")
        if bmod is not None:
            (skill / "bmod.toml").write_text(bmod, encoding="utf-8")
        for rel, text in (extra or {}).items():
            path = skill / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return skill

    def test_good_skill_with_multiline_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-good",
                "---\nname: bmad-good\ndescription: >-\n  Does a thing.\n  Use when asked.\n---\n\nBody.\n",
                extra={".scratch.md": "- (note) [TODO: hidden files are not scanned]\n"},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0, data)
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

    def test_a_block_description_is_measured_without_its_final_newline(self):
        with tempfile.TemporaryDirectory() as tmp:
            description = "Use when asked. " + "x" * 1008
            skill = self.write_skill(
                tmp, "bmad-block", f"---\nname: bmad-block\ndescription: |\n  {description}\n---\n\nBody.\n"
            )
            code, data, _ = run("--check", skill)
            self.assertEqual((len(description), code), (1024, 0), data)

    def test_every_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "my-skill",
                "---\nname: other-name\ndescription: '" + "x" * 1025 + "'\nversion: 1\n---\n\n   \n",
                bmod="[skill\nbroken",
                extra={"references/a.md": "[TODO: write]\n"},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(
                rules(data),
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
            code, data, _ = run("--check", skill)
            self.assertEqual(rules(data), ["name-format"])
            self.assertEqual(data["bmod"], "absent")
            code, data, _ = run("--check", skill, "--any-name")
            self.assertEqual(code, 0, data)
            empty = Path(tmp) / "bmad-empty"
            empty.mkdir()
            code, data, _ = run("--check", empty)
            self.assertEqual(rules(data), ["skill-md-missing"])
            no_fm = self.write_skill(tmp, "bmad-nofm", "# Just a heading\n", bmod="[other]\n")
            code, data, _ = run("--check", no_fm)
            self.assertEqual(rules(data), ["bmod-tables", "frontmatter-missing"])
            self.assertEqual(data["bmod"], "invalid")
            listed = self.write_skill(
                tmp, "bmad-listed", "---\nname: bmad-listed\ndescription: [Use when asked]\n---\n\nBody.\n"
            )
            code, data, _ = run("--check", listed)
            self.assertEqual(rules(data), ["frontmatter-missing"])
            numeric = "---\nname: 123\ndescription: 'A number. Use when asked.'\n---\n\nBody.\n"
            (Path(tmp) / "bmad-num").mkdir()
            (Path(tmp) / "bmad-num" / "SKILL.md").write_text(numeric, encoding="utf-8")
            code, data, _ = run("--check", Path(tmp) / "bmad-num", "--any-name")
            self.assertEqual(rules(data), ["frontmatter-missing"])

    def test_todo_markers_about_the_marker_do_not_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-good",
                "---\nname: bmad-good\ndescription: 'Does a thing. Use when asked.'\n---\n\n"
                "The scaffold leaves a `[TODO:` marker; `--check` fails on any `[TODO:` left.\n"
                "```\n[TODO: shown in a fence]\n```\n"
                "Still to do: [TODO: real marker]\n",
                extra={
                    "scripts/gen.py": 'PLACEHOLDER = "[TODO: written by code]"\n# [TODO: a real note]\n',
                    "customize.toml": 'path = "[TODO: fill]"\n',
                },
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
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
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(rules(data), ["customize-invalid"])
            self.assertEqual(data["findings"][0]["line"], 3)

    def test_memory_script_that_differs_from_the_shape_template(self):
        assets = SCRIPT.parents[1] / "shapes" / "memory-agent" / "assets"
        wake = (assets / "wake-template.py").read_text(encoding="utf-8")
        sanctum = (assets / "init-sanctum-template.py").read_text(encoding="utf-8")
        fm = (assets / "frontmatter-template.py").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-agent-mem",
                "---\nname: bmad-agent-mem\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_bmad/memory/bmad-agent-mem/`.\n",
                extra={
                    "scripts/wake.py": wake,
                    "scripts/init-sanctum.py": sanctum + "\n# local edit\n",
                    "scripts/frontmatter.py": fm,
                },
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(
                [(f["path"], f["rule"]) for f in data["findings"]], [("scripts/init-sanctum.py", "memory-script-stale")]
            )

    def test_missing_memory_script_is_reported(self):
        assets = SCRIPT.parents[1] / "shapes" / "memory-agent" / "assets"
        wake = (assets / "wake-template.py").read_text(encoding="utf-8")
        sanctum = (assets / "init-sanctum-template.py").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-agent-mem",
                "---\nname: bmad-agent-mem\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_bmad/memory/bmad-agent-mem/`.\n",
                extra={"scripts/wake.py": wake, "scripts/init-sanctum.py": sanctum},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(
                [(f["path"], f["rule"]) for f in data["findings"]],
                [("scripts/frontmatter.py", "memory-script-missing")],
            )

    def test_memory_script_with_crlf_line_endings_is_not_stale(self):
        assets = SCRIPT.parents[1] / "shapes" / "memory-agent" / "assets"
        wake = (assets / "wake-template.py").read_bytes()
        sanctum = (assets / "init-sanctum-template.py").read_bytes()
        fm = (assets / "frontmatter-template.py").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-agent-mem",
                "---\nname: bmad-agent-mem\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_bmad/memory/bmad-agent-mem/`.\n",
                extra={"scripts/wake.py": "", "scripts/init-sanctum.py": "", "scripts/frontmatter.py": ""},
            )
            for name, raw in (("wake.py", wake), ("init-sanctum.py", sanctum), ("frontmatter.py", fm)):
                (skill / "scripts" / name).write_bytes(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0)
            self.assertEqual(rules(data), [])

    def test_wake_script_in_a_skill_that_is_not_a_memory_agent_is_left_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "bmad-alarm",
                "---\nname: bmad-alarm\ndescription: 'Sets alarms. Use when asked.'\n---\n\nBody.\n",
                extra={"scripts/wake.py": "print('wake up')\n"},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0)
            self.assertEqual(rules(data), [])

    def test_record_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = self.write_skill(
                tmp,
                "bmod-acme",
                "---\nname: bmod-acme\ndescription: 'Acme tools. Use when needed.'\n---\n\nBody.\n",
                bmod='[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/x"\n',
            )
            code, data, _ = run("--check", record)
            self.assertEqual(rules(data), ["description-trigger"])

    def test_disable_model_invocation_true_needs_no_trigger_and_invalid_values_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            manual = self.write_skill(
                tmp,
                "bmad-manual",
                "---\nname: bmad-manual\ndescription: 'Manual skill.'\ndisable-model-invocation: true\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", manual)
            self.assertEqual(code, 0, data)
            self.assertEqual(data["findings"], [])

            quoted = self.write_skill(
                tmp,
                "bmad-manual-quoted",
                "---\nname: bmad-manual-quoted\ndescription: 'Manual skill.'\ndisable-model-invocation: 'true'\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", quoted)
            self.assertEqual(code, 0, data)
            self.assertEqual(data["findings"], [])

            bad_bool = self.write_skill(
                tmp,
                "bmad-manual-false",
                "---\nname: bmad-manual-false\ndescription: 'Manual skill.'\ndisable-model-invocation: false\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", bad_bool)
            self.assertEqual(code, 1)
            self.assertEqual(rules(data), ["description-trigger", "frontmatter-keys"])

            bad_int = self.write_skill(
                tmp,
                "bmad-manual-one",
                "---\nname: bmad-manual-one\ndescription: 'Manual skill. Use when asked.'\ndisable-model-invocation: 1\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", bad_int)
            self.assertEqual(code, 1)
            self.assertEqual(rules(data), ["frontmatter-keys"])

    def test_outside_bmad_rejects_bmad_prefix_and_checks_member_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / "skills").mkdir()
            reserved = self.write_skill(
                root / "skills",
                "bmad-custom",
                "---\nname: bmad-custom\ndescription: 'Custom. Use when testing.'\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", reserved, "--outside-bmad")
            self.assertEqual(code, 1)
            self.assertEqual(rules(data), ["reserved-bmad-prefix"])
            self.assertEqual(data["evals_dir"], (root / "evals" / "bmad-custom").resolve().as_posix())
            self.assertEqual(data["tests_dir"], (root / "tests" / "bmad-custom").resolve().as_posix())
            self.assertEqual(data["skill_path"], "skills/bmad-custom")

            bad_member = self.write_skill(
                root / "skills",
                "helper",
                "---\nname: helper\ndescription: 'Helper. Use when testing.'\n---\n\nBody.\n",
                bmod='[skill]\nbmod = "bmod-acme"\nsource = "github:acme/skills"\n',
            )
            code, data, _ = run("--check", bad_member, "--outside-bmad")
            self.assertEqual(code, 1)
            self.assertEqual(rules(data), ["member-prefix-mismatch"])

            good_member = self.write_skill(
                root / "skills",
                "acme-helper",
                "---\nname: acme-helper\ndescription: 'Helper. Use when testing.'\n---\n\nBody.\n",
                bmod='[skill]\nbmod = "bmod-acme"\nsource = "github:acme/skills"\n',
            )
            code, data, _ = run("--check", good_member, "--outside-bmad")
            self.assertEqual(code, 0, data)

    def test_create_emits_single_quoted_description_escaping_apostrophes(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, err = run(
                "--name",
                "acme-quote-test",
                "--dest",
                tmp,
                "--shape",
                "plain-skill",
                "--description",
                "Audits team's SQL: checks locks. Use when asked.",
            )
            self.assertEqual(code, 0, err)
            text = (Path(tmp) / "acme-quote-test" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("description: 'Audits team''s SQL: checks locks. Use when asked.'\n", text)
            check_code, check_data, _ = run("--check", Path(tmp) / "acme-quote-test", "--outside-bmad")
            self.assertEqual(check_code, 0, check_data)

    def test_check_dot_name_limit_assets_todos_and_mutually_exclusive_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "acme-dot",
                "---\nname: acme-dot\ndescription: 'Checks dot. Use when testing.'\n---\n\nBody.\n",
                extra={"assets/SKILL-template.md": "Write [TODO: fill me] here.\n"},
            )
            here = subprocess.run(
                [sys.executable, str(SCRIPT), "--check", ".", "--outside-bmad"],
                capture_output=True,
                text=True,
                cwd=skill,
            )
            self.assertEqual(here.returncode, 0, here.stdout)
            self.assertEqual(json.loads(here.stdout)["findings"], [])

            long_name = "a" * 65
            too_long = self.write_skill(
                tmp,
                long_name,
                f"---\nname: {long_name}\ndescription: 'Long. Use when testing.'\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", too_long, "--outside-bmad")
            self.assertEqual(code, 1)
            self.assertIn("name-format", rules(data))

            # YAML-ambiguous names round-trip as strings via frontmatter.dump.
            code, _, err = run(
                "--name",
                "true",
                "--dest",
                tmp,
                "--shape",
                "plain-skill",
                "--any-name",
                "--description",
                "Handles bools. Use when testing.",
            )
            self.assertEqual(code, 0, err)
            code, data, _ = run("--check", Path(tmp) / "true", "--any-name")
            self.assertEqual(code, 0, data)

            # --any-name and --outside-bmad are mutually exclusive.
            res = subprocess.run(
                [sys.executable, str(SCRIPT), "--check", str(skill), "--any-name", "--outside-bmad"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 2)

            # A zero-byte SKILL.md must fail with frontmatter-missing, never pass ok: true.
            empty = self.write_skill(tmp, "acme-empty", "")
            code, data, _ = run("--check", empty, "--outside-bmad")
            self.assertEqual(code, 1)
            self.assertIn("frontmatter-missing", rules(data))


if __name__ == "__main__":
    unittest.main()
