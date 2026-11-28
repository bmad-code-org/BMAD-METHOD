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


if __name__ == "__main__":
    unittest.main()
