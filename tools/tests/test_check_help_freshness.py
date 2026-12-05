"""Unit tests for tools/check_help_freshness.py."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_help_freshness as freshness


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class HelpFreshnessTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        write(
            self.root / "skills" / "method" / "bmod-method" / "bmod.toml",
            '[bmod]\ncode = "method"\nversion = "1.0.0"\n',
        )
        write(
            self.root / "skills" / "method" / "bmod-method" / "help" / "routing.toml",
            '[module]\nrole = "Method"\n[[routes]]\nkind = "entry"\nwhen = "story"\nrecommend = "bmad-build"\n',
        )
        write(
            self.root / "skills" / "method" / "bmad-build" / "SKILL.md",
            "---\nname: bmad-build\ndescription: x\n---\n",
        )
        write(
            self.root / "skills" / "method" / "bmad-build" / "bmod.toml",
            '[skill]\nbmod = "bmod-method"\nsource = "github:x/y"\n\n[skill.help]\nwhen = "Build story"\n',
        )

    def test_prose_only_skill_edit_passes_without_help_or_eval_churn(self):
        problems = freshness.check_freshness(
            self.root,
            [
                ("M", "skills/method/bmad-build/SKILL.md"),
                ("M", "skills/method/bmad-build/references/details.md"),
            ],
        )
        self.assertEqual(problems, [])

    def test_minor_existing_template_edit_passes(self):
        problems = freshness.check_freshness(
            self.root,
            [("M", "skills/method/bmod-method/doc-templates/template-prd.md")],
        )
        self.assertEqual(problems, [])

    def test_adding_skill_without_help_and_evals_fails(self):
        write(
            self.root / "skills" / "method" / "bmad-new" / "bmod.toml",
            '[skill]\nbmod = "bmod-method"\n',
        )
        problems = freshness.check_freshness(
            self.root,
            [("A", "skills/method/bmad-new/SKILL.md"), ("A", "skills/method/bmad-new/bmod.toml")],
        )
        self.assertEqual(len(problems), 2)
        self.assertTrue(any("update owning help" in p for p in problems))
        self.assertTrue(any("cases.json" in p for p in problems))

    def test_adding_skill_with_skill_help_and_eval_cases_passes(self):
        write(
            self.root / "skills" / "method" / "bmad-new" / "bmod.toml",
            '[skill]\nbmod = "bmod-method"\n\n[skill.help]\nwhen = "Do new thing"\n',
        )
        problems = freshness.check_freshness(
            self.root,
            [
                ("A", "skills/method/bmad-new/SKILL.md"),
                ("A", "skills/method/bmad-new/bmod.toml"),
                ("M", "evals/core-tools/bmad/cases.json"),
            ],
        )
        self.assertEqual(problems, [])

    def test_adding_template_without_help_or_evals_fails_and_passes_when_updated(self):
        fail = freshness.check_freshness(
            self.root,
            [("A", "skills/method/bmod-method/doc-templates/template-new.md")],
        )
        self.assertEqual(len(fail), 2)

        ok = freshness.check_freshness(
            self.root,
            [
                ("A", "skills/method/bmod-method/doc-templates/template-new.md"),
                ("M", "skills/method/bmod-method/help/planning-skills.md"),
                ("M", "evals/core-tools/bmad/cases.json"),
            ],
        )
        self.assertEqual(ok, [])

    def test_removing_skill_accepts_retired_toml_plus_eval_cases(self):
        problems = freshness.check_freshness(
            self.root,
            [
                ("D", "skills/method/bmad-old/SKILL.md"),
                ("M", "skills/method/bmod-method/retired.toml"),
                ("M", "evals/core-tools/bmad/cases.json"),
            ],
        )
        self.assertEqual(problems, [])

    def test_routing_routes_change_requires_eval_cases(self):
        fail = freshness.check_freshness(
            self.root,
            [("M", "skills/method/bmod-method/help/routing.toml")],
            route_checker=lambda _p, _s: True,
        )
        self.assertEqual(len(fail), 1)
        self.assertIn("cases.json", fail[0])

        ok_no_routes = freshness.check_freshness(
            self.root,
            [("M", "skills/method/bmod-method/help/routing.toml")],
            route_checker=lambda _p, _s: False,
        )
        self.assertEqual(ok_no_routes, [])

    def test_cli_json_exit_codes(self):
        rc_fail = freshness.main(
            [
                "--repo-root",
                str(self.root),
                "--files",
                "A:skills/method/bmod-method/doc-templates/template-x.md",
                "--json",
            ]
        )
        self.assertEqual(rc_fail, 1)

        rc_pass = freshness.main(
            [
                "--repo-root",
                str(self.root),
                "--files",
                "M:skills/method/bmad-build/SKILL.md",
                "--json",
            ]
        )
        self.assertEqual(rc_pass, 0)

    def test_removing_skill_with_own_help_requires_module_help_or_retired(self):
        problems = freshness.check_freshness(
            self.root,
            [
                ("D", "skills/method/bmad-old/SKILL.md"),
                ("D", "skills/method/bmad-old/bmod.toml"),
                ("D", "skills/method/bmad-old/help/old.md"),
                ("M", "evals/core-tools/bmad/cases.json"),
            ],
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("update owning help", problems[0])

    def test_removing_skill_accepts_deleting_surviving_module_topic(self):
        problems = freshness.check_freshness(
            self.root,
            [
                ("D", "skills/method/bmad-old/SKILL.md"),
                ("D", "skills/method/bmad-old/bmod.toml"),
                ("D", "skills/method/bmod-method/help/old.md"),
                ("M", "evals/core-tools/bmad/cases.json"),
            ],
        )
        self.assertEqual(problems, [])

    def test_staged_added_manifest_reads_from_index_not_disk(self):
        import os
        import subprocess
        from unittest import mock

        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        git_env["GIT_CONFIG_GLOBAL"] = os.devnull
        git_env["GIT_CONFIG_NOSYSTEM"] = "1"
        base_cmd = ["git", "-C", str(self.root), "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]

        with mock.patch.dict(os.environ, git_env, clear=True):
            subprocess.run(["git", "init", "-q", str(self.root)], check=True)
            subprocess.run([*base_cmd, "config", "user.email", "t@local"], check=True)
            subprocess.run([*base_cmd, "config", "user.name", "T"], check=True)
            write(self.root / "evals" / "core-tools" / "bmad" / "cases.json", "[]\n")
            subprocess.run([*base_cmd, "add", "-A"], check=True)
            subprocess.run([*base_cmd, "commit", "--no-verify", "-qm", "base"], check=True)

            # Stage new skill WITHOUT [skill.help] + stage evals update
            write(self.root / "skills" / "method" / "bmad-new" / "SKILL.md", "---\nname: bmad-new\n---\n")
            bmod_new = self.root / "skills" / "method" / "bmad-new" / "bmod.toml"
            write(bmod_new, '[skill]\nbmod = "bmod-method"\n')
            write(self.root / "evals" / "core-tools" / "bmad" / "cases.json", "[{}]\n")
            subprocess.run([*base_cmd, "add", "-A"], check=True)

            # Modify bmod.toml on disk ONLY with [skill.help] (unstaged) -> --staged must still reject!
            bmod_new.write_text('[skill]\nbmod = "bmod-method"\n\n[skill.help]\nphase = "plan"\n', encoding="utf-8")
            self.assertEqual(freshness.main(["--repo-root", str(self.root), "--staged"]), 1)

            # Staging bmod.toml with [skill.help] -> --staged passes
            subprocess.run([*base_cmd, "add", str(bmod_new)], check=True)
            self.assertEqual(freshness.main(["--repo-root", str(self.root), "--staged"]), 0)

    def test_git_toml_route_and_skill_help_diffs_plus_working_tree(self):
        import os
        import subprocess
        from unittest import mock

        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        git_env["GIT_CONFIG_GLOBAL"] = os.devnull
        git_env["GIT_CONFIG_NOSYSTEM"] = "1"
        base_cmd = ["git", "-C", str(self.root), "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]

        with mock.patch.dict(os.environ, git_env, clear=True):
            subprocess.run(["git", "init", "-q", str(self.root)], check=True)
            subprocess.run([*base_cmd, "config", "user.email", "t@local"], check=True)
            subprocess.run([*base_cmd, "config", "user.name", "T"], check=True)
            write(self.root / "evals" / "core-tools" / "bmad" / "cases.json", "[]\n")
            subprocess.run([*base_cmd, "add", "-A"], check=True)
            subprocess.run([*base_cmd, "commit", "--no-verify", "-qm", "base"], check=True)
            subprocess.run([*base_cmd, "branch", "-M", "dev"], check=True)

            # Edit only [[slots]] in routing.toml in working tree -> should NOT trigger routes change
            routing = self.root / "skills" / "method" / "bmod-method" / "help" / "routing.toml"
            routing.write_text(
                routing.read_text(encoding="utf-8")
                + '\n[[slots]]\nmodule = "core"\nwhen = "slot"\nrecommend = "bmad"\n',
                encoding="utf-8",
            )
            self.assertFalse(
                freshness.routing_routes_changed(self.root, "skills/method/bmod-method/help/routing.toml", "dev", None)
            )
            self.assertEqual(freshness.main(["--repo-root", str(self.root), "--base-ref", "dev", "--working-tree"]), 0)

            # Edit a route's `why` -> MUST trigger even though ROUTE_LINE_RE wasn't matching why
            routing.write_text(
                '[module]\nrole = "Method"\n[[routes]]\nkind = "entry"\nwhen = "story"\nrecommend = "bmad-build"\nwhy = "Changed reason"\n',
                encoding="utf-8",
            )
            self.assertTrue(
                freshness.routing_routes_changed(self.root, "skills/method/bmod-method/help/routing.toml", "dev", None)
            )
            self.assertEqual(freshness.main(["--repo-root", str(self.root), "--base-ref", "dev", "--working-tree"]), 1)

            # Unchanged [skill.help] in modified bmod.toml must NOT satisfy template addition
            bmad_bmod = self.root / "skills" / "method" / "bmad-build" / "bmod.toml"
            bmad_bmod.write_text(
                bmad_bmod.read_text(encoding="utf-8") + '\n[extra]\nnote = "unrelated"\n', encoding="utf-8"
            )
            self.assertFalse(freshness.skill_help_changed(self.root, "skills/method/bmad-build/bmod.toml", "dev", None))

    def test_parse_git_name_status_z_handles_spaces_tabs_quotes_utf8_and_renames(self):
        raw = (
            'M\0skills/method/bmad-build/doc "with" spaces\tand café.md\0'
            "R100\0skills/method/bmad-old/SKILL.md\0skills/method/bmad-new/SKILL.md\0"
            "C090\0skills/method/a.md\0skills/method/b.md\0"
            "D\0skills/method/removed.md\0"
        )
        self.assertEqual(
            freshness._parse_git_name_status_z(raw),
            [
                ("M", 'skills/method/bmad-build/doc "with" spaces\tand café.md'),
                ("D", "skills/method/bmad-old/SKILL.md"),
                ("A", "skills/method/bmad-new/SKILL.md"),
                ("A", "skills/method/b.md"),
                ("D", "skills/method/removed.md"),
            ],
        )

    def test_git_diff_z_handles_spaces_and_non_ascii_filenames(self):
        import os
        import subprocess
        from unittest import mock

        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        git_env["GIT_CONFIG_GLOBAL"] = os.devnull
        git_env["GIT_CONFIG_NOSYSTEM"] = "1"
        base_cmd = ["git", "-C", str(self.root), "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]

        with mock.patch.dict(os.environ, git_env, clear=True):
            subprocess.run(["git", "init", "-q", str(self.root)], check=True)
            subprocess.run([*base_cmd, "config", "user.email", "t@local"], check=True)
            subprocess.run([*base_cmd, "config", "user.name", "T"], check=True)
            subprocess.run([*base_cmd, "add", "-A"], check=True)
            subprocess.run([*base_cmd, "commit", "--no-verify", "-qm", "base"], check=True)

            special_rel = "skills/method/bmod-method/doc-templates/template-café notes.md"
            write(self.root / special_rel, "# Template\n")
            subprocess.run([*base_cmd, "add", "-A"], check=True)
            entries = freshness._git_name_status(self.root, staged=True)
            self.assertIn(("A", special_rel), entries)


if __name__ == "__main__":
    unittest.main()
