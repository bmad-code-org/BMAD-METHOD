"""Deterministic render tests for bmad-code-review selector combinations and halts."""

from __future__ import annotations

import itertools
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BMAD_SCRIPTS = REPO / "skills/core-tools/bmad/scripts"
CONFIG_TEMPLATE = REPO / "skills/core-tools/bmad/assets/config.template.toml"
CODE_REVIEW_SKILL = REPO / "skills/method/bmad-code-review"
EVAL_OVERRIDE = REPO / "evals/method/bmad-code-review/files/code-review-noninteractive.toml"

SHARED_SCRIPTS = (
    "bmod_utils.py",
    "config_utils.py",
    "render_skill.py",
    "resolve_config.py",
    "resolve_customization.py",
    "setup_check.py",
)
RENDER_EXPR_RE = re.compile(r"\{\{\s*(?:config|workflow|agent)\.|\{\{\s*(?:rendered\(|initiative_folder)|\{%")

sys.path.insert(0, str(BMAD_SCRIPTS))
import render_skill as rs  # noqa: E402


class CodeReviewRenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name) / "project"
        bmad = self.project / "_bmad"
        (bmad / "scripts").mkdir(parents=True)
        (bmad / "custom").mkdir()
        for name in SHARED_SCRIPTS:
            shutil.copy2(BMAD_SCRIPTS / name, bmad / "scripts" / name)
        config_text = CONFIG_TEMPLATE.read_text(encoding="utf-8").replace("{directory_name}", self.project.name)
        (bmad / "config.toml").write_text(config_text, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _assert_clean_snapshot(self, snap: Path) -> None:
        md_files = sorted(p.relative_to(snap).as_posix() for p in snap.rglob("*.md"))
        self.assertEqual(md_files, ["references/review-lenses.md", "workflow.md"])
        for rel in md_files:
            text = (snap / rel).read_text(encoding="utf-8")
            self.assertIsNone(RENDER_EXPR_RE.search(text), f"unrendered Jinja in {rel}")
            self.assertNotIn("{skill-root}", text, f"unsubstituted {{skill-root}} in {rel}")
            self.assertNotIn("\n\n\n", text, f"collapsed triple newline in {rel}")
            self.assertNotIn("{date}", text, f"unexplained literal {{date}} placeholder in {rel}")

    def test_default_render_is_lean_and_strips_empty_optional_sections(self):
        workflow_path = rs.render(self.project, CODE_REVIEW_SKILL)
        snap = workflow_path.parent
        self._assert_clean_snapshot(snap)

        workflow = workflow_path.read_text(encoding="utf-8")
        lenses = (snap / "references" / "review-lenses.md").read_text(encoding="utf-8")
        lenses_posix = (snap / "references" / "review-lenses.md").as_posix()

        self.assertIn(lenses_posix, workflow)
        self.assertIn("{plan_file}", workflow)
        self.assertIn("## Code Review", workflow)
        self.assertIn("already exists on disk", workflow)
        self.assertIn("baseline_revision", workflow)
        self.assertIn("On every review, read root and touched-directory `AGENTS.md`", workflow)
        self.assertIn("git show <base>:REVIEW.md", workflow)
        self.assertIn("inline in one pass without launching subagents", workflow)

        # Superior review-lenses features present.
        self.assertIn("skeptical adversarial reviewer", lenses)
        self.assertIn("## Spec lenses", lenses)
        self.assertIn("## Standards lenses", lenses)
        self.assertIn("400 lines", lenses)
        self.assertIn("REVIEW.md", lenses)

        # Empty optional customization blocks compile completely out.
        self.assertNotIn("## On activation", workflow)
        self.assertNotIn("## On complete", workflow)
        self.assertNotIn("_None._", workflow)
        self.assertNotIn("## Extra project lenses", lenses)
        self.assertNotIn("Inspection-only run:", workflow)
        self.assertNotIn("Headless run:", workflow)
        self.assertNotIn("blind reviewer subagent", workflow)
        self.assertNotIn("second model family", workflow)

    def test_all_selector_combinations_render_expected_branches(self):
        reviews = ("quick", "thorough", "cross-model")
        presentations = ("interactive", "handoff")
        fixes_modes = ("prompt", "apply", "handoff", "report")

        for review, presentation, fixes in itertools.product(reviews, presentations, fixes_modes):
            with self.subTest(review=review, presentation=presentation, fixes=fixes):
                workflow_path = rs.render(
                    self.project,
                    CODE_REVIEW_SKILL,
                    assignments=[
                        f"workflow.review={review}",
                        f"workflow.presentation={presentation}",
                        f"workflow.fixes={fixes}",
                    ],
                )
                snap = workflow_path.parent
                self._assert_clean_snapshot(snap)
                workflow = workflow_path.read_text(encoding="utf-8")
                lenses_posix = (snap / "references" / "review-lenses.md").as_posix()
                self.assertIn(lenses_posix, workflow)

                # AGENTS.md and base-branch REVIEW.md are read on every review.
                self.assertIn("On every review, read root and touched-directory `AGENTS.md`", workflow)
                self.assertIn("git show <base>:REVIEW.md", workflow)

                # Review selector branch assertions.
                if review == "quick":
                    self.assertIn("inline in one pass without launching subagents", workflow)
                    self.assertNotIn("blind reviewer subagent", workflow)
                    self.assertNotIn("second model family", workflow)
                elif review == "thorough":
                    self.assertIn("blind reviewer subagent", workflow)
                    self.assertIn("`AGENTS.md`, and base-branch `REVIEW.md`", workflow)
                    self.assertNotIn("inline in one pass without launching subagents", workflow)
                    self.assertNotIn("second model family", workflow)
                else:
                    self.assertIn("blind reviewer subagent", workflow)
                    self.assertIn("second model family", workflow)
                    self.assertIn("`AGENTS.md`, and base-branch `REVIEW.md`", workflow)
                    self.assertNotIn("inline in one pass without launching subagents", workflow)

                # Presentation selector branch assertions.
                if presentation == "interactive":
                    self.assertNotIn("Headless run:", workflow)
                    self.assertIn("offer to chunk the review", workflow)
                    self.assertIn("walk through them with their options", workflow)
                else:
                    self.assertIn("Headless run:", workflow)
                    self.assertNotIn("offer to chunk the review", workflow)
                    self.assertIn("readers without file access have the full deliverable", workflow)

                # Fixes selector branch assertions + true read-only enforcement.
                if fixes == "handoff":
                    self.assertIn("Inspection-only run:", workflow)
                    self.assertIn("coding agent naming the base and head SHAs", workflow)
                    self.assertIn("Leave `{plan_file}` and all repository files untouched.", workflow)
                    self.assertNotIn("## Code Review", workflow)
                    self.assertNotIn("Apply every verified", workflow)
                elif fixes == "report":
                    self.assertIn("Inspection-only run:", workflow)
                    self.assertIn("Leave repository files (including `{plan_file}`) untouched and end", workflow)
                    self.assertIn("Leave `{plan_file}` and all repository files untouched.", workflow)
                    self.assertNotIn("## Code Review", workflow)
                    self.assertNotIn("coding agent naming the base and head SHAs", workflow)
                    self.assertNotIn("Apply every verified", workflow)
                elif fixes == "apply":
                    self.assertNotIn("Inspection-only run:", workflow)
                    self.assertIn("Apply every verified `patch` finding", workflow)
                    self.assertIn("## Code Review", workflow)
                    self.assertIn("already exists on disk", workflow)
                else:
                    self.assertNotIn("Inspection-only run:", workflow)
                    if presentation == "interactive":
                        self.assertIn("(1) apply all patches and re-verify", workflow)
                        self.assertIn("## Code Review", workflow)
                        self.assertIn("already exists on disk", workflow)
                        self.assertNotIn("no human is present to confirm patches", workflow)
                    else:
                        self.assertIn("no human is present to confirm patches", workflow)
                        self.assertIn("Leave `{plan_file}` and all repository files untouched.", workflow)
                        self.assertNotIn("## Code Review", workflow)
                        self.assertNotIn("(1) apply all patches and re-verify", workflow)

    def test_optional_customization_overrides_render_when_set(self):
        custom = self.project / "_bmad" / "custom" / "bmad-code-review.toml"
        custom.write_text(
            "[workflow]\n"
            'activation_steps_prepend = ["Run preflight check."]\n'
            'persistent_facts = ["All queries require tenant_id."]\n'
            'activation_steps_append = ["Load service map."]\n'
            'extra_review_lenses = ["Verify tenant isolation on every query."]\n'
            'on_complete = "Post summary to release channel."\n',
            encoding="utf-8",
        )
        workflow_path = rs.render(self.project, CODE_REVIEW_SKILL)
        snap = workflow_path.parent
        self._assert_clean_snapshot(snap)

        workflow = workflow_path.read_text(encoding="utf-8")
        lenses = (snap / "references" / "review-lenses.md").read_text(encoding="utf-8")

        self.assertIn("## On activation", workflow)
        self.assertIn("- Run preflight check.", workflow)
        self.assertIn("- All queries require tenant_id.", workflow)
        self.assertIn("- Load service map.", workflow)
        self.assertIn("## On complete", workflow)
        self.assertIn("Post summary to release channel.", workflow)

        self.assertIn("## Extra project lenses", lenses)
        self.assertIn("- Verify tenant isolation on every query.", lenses)

    def test_partial_activation_set_assignments_are_all_consumed(self):
        workflow_path = rs.render(
            self.project,
            CODE_REVIEW_SKILL,
            assignments=[
                'workflow.activation_steps_prepend=["Step A"]',
                "workflow.persistent_facts=[]",
                "workflow.activation_steps_append=[]",
                'workflow.extra_review_lenses=["Check auth boundaries."]',
                'workflow.on_complete="Finish cleanly."',
            ],
        )
        snap = workflow_path.parent
        self._assert_clean_snapshot(snap)
        workflow = workflow_path.read_text(encoding="utf-8")
        lenses = (snap / "references" / "review-lenses.md").read_text(encoding="utf-8")
        self.assertIn("- Step A", workflow)
        self.assertNotIn("Hold as standing context", workflow)
        self.assertIn("- Check auth boundaries.", lenses)
        self.assertIn("Finish cleanly.", workflow)

    def test_invalid_selectors_halt_deterministically(self):
        invalid_cases = (
            ("workflow.review=terse", "workflow.review must be quick, thorough, or cross-model, not terse"),
            (
                "workflow.review=fresh-context",
                "workflow.review must be quick, thorough, or cross-model, not fresh-context",
            ),
            ("workflow.presentation=ci", "workflow.presentation must be interactive or handoff, not ci"),
            ("workflow.fixes=auto", "workflow.fixes must be prompt, apply, handoff, or report, not auto"),
        )
        for assignment, expected in invalid_cases:
            with self.subTest(assignment=assignment):
                with self.assertRaisesRegex(rs.RenderError, re.escape(expected)):
                    rs.render(self.project, CODE_REVIEW_SKILL, assignments=[assignment])

                res = subprocess.run(
                    [
                        sys.executable,
                        str(self.project / "_bmad" / "scripts" / "render_skill.py"),
                        "--project-root",
                        str(self.project),
                        "--skill",
                        str(CODE_REVIEW_SKILL),
                        "--require-version",
                        "2",
                        "--set",
                        assignment,
                    ],
                    text=True,
                    encoding="utf-8",
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(res.returncode, 1)
                self.assertTrue(res.stdout.startswith("HALT:"), res.stdout)
                self.assertIn(expected, res.stdout)

    def test_legacy_boolean_interactive_override_halts_as_undeclared(self):
        custom = self.project / "_bmad" / "custom" / "bmad-code-review.toml"
        custom.write_text("[workflow]\ninteractive = false\n", encoding="utf-8")
        with self.assertRaisesRegex(rs.RenderError, "workflow.interactive"):
            rs.render(self.project, CODE_REVIEW_SKILL)

    def test_eval_noninteractive_override_fixture_renders_cleanly(self):
        self.assertTrue(EVAL_OVERRIDE.is_file())
        workflow_path = rs.render(self.project, CODE_REVIEW_SKILL, overrides=EVAL_OVERRIDE)
        snap = workflow_path.parent
        self._assert_clean_snapshot(snap)
        workflow = workflow_path.read_text(encoding="utf-8")
        self.assertIn("Headless run:", workflow)
        self.assertIn("Inspection-only run:", workflow)
        self.assertIn("inline in one pass without launching subagents", workflow)
        self.assertNotIn("## Code Review", workflow)

    def test_skill_md_command_dispatches_cleanly(self):
        skill_md = (CODE_REVIEW_SKILL / "SKILL.md").read_text(encoding="utf-8")
        fenced = re.search(r"```bash\n(.*?)```", skill_md, re.S)
        self.assertIsNotNone(fenced)
        command = (
            fenced.group(1)
            .strip()
            .replace("{project-root}", str(self.project))
            .replace("{skill-root}", str(CODE_REVIEW_SKILL))
        )
        self.assertNotIn("{", command)
        res = subprocess.run(
            command,
            cwd=self.project,
            shell=True,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("# Code Review", res.stdout)
        self.assertNotIn("HALT:", res.stdout)


if __name__ == "__main__":
    unittest.main()
