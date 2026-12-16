"""Deterministic render tests for bmad-retrospective."""

from __future__ import annotations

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
RETRO_SKILL = REPO / "skills/method/bmad-retrospective"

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


class RetrospectiveRenderTests(unittest.TestCase):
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
        self.assertEqual(md_files, ["workflow.md"])
        self.assertFalse((snap / "references").exists())
        self.assertFalse((snap / "scripts").exists())
        text = (snap / "workflow.md").read_text(encoding="utf-8")
        self.assertIsNone(RENDER_EXPR_RE.search(text), "unrendered Jinja in workflow.md")
        self.assertNotIn("{skill-root}", text)
        self.assertNotIn("\n\n\n", text)
        self.assertNotIn("{date}", text)

    def test_default_render_is_self_contained_lean_and_strips_empty_blocks(self):
        workflow_path = rs.render(self.project, RETRO_SKILL)
        snap = workflow_path.parent
        self._assert_clean_snapshot(snap)

        workflow = workflow_path.read_text(encoding="utf-8")
        self.assertIn("# Retrospective", workflow)

        # Empty optional customization blocks compile completely out.
        self.assertNotIn("## On activation", workflow)
        self.assertNotIn("## On complete", workflow)
        self.assertNotIn("_None._", workflow)

    def test_partial_activation_overrides_strip_unused_subblocks(self):
        workflow_path = rs.render(
            self.project,
            RETRO_SKILL,
            assignments=['workflow.activation_steps_prepend=["Check CI status first."]'],
        )
        self._assert_clean_snapshot(workflow_path.parent)
        workflow = workflow_path.read_text(encoding="utf-8")

        self.assertIn("## On activation", workflow)
        self.assertIn("- Check CI status first.", workflow)
        self.assertNotIn("Hold as standing context", workflow)
        self.assertNotIn("Run in order before gathering evidence:", workflow)
        self.assertNotIn("## On complete", workflow)

    def test_custom_activation_facts_and_on_complete_render_into_snapshot(self):
        (self.project / "_bmad" / "custom" / "bmad-retrospective.toml").write_text(
            "[workflow]\n"
            'activation_steps_prepend = ["Check CI status first."]\n'
            'persistent_facts = ["Prefer ruff rules over prose rules."]\n'
            'activation_steps_append = ["Inspect .pre-commit-config.yaml."]\n'
            'on_complete = "Report ranked improvements in one bullet list."\n',
            encoding="utf-8",
        )
        workflow_path = rs.render(self.project, RETRO_SKILL)
        self._assert_clean_snapshot(workflow_path.parent)
        workflow = workflow_path.read_text(encoding="utf-8")

        self.assertIn("## On activation", workflow)
        self.assertIn("Check CI status first.", workflow)
        self.assertIn("Prefer ruff rules over prose rules.", workflow)
        self.assertIn("Inspect .pre-commit-config.yaml.", workflow)
        self.assertIn("## On complete", workflow)
        self.assertIn("Report ranked improvements in one bullet list.", workflow)

    def test_cli_invocation_prints_rendered_workflow(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(self.project / "_bmad/scripts/render_skill.py"),
                "--project-root",
                str(self.project),
                "--skill",
                str(RETRO_SKILL),
                "--require-version",
                "2",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("# Retrospective", proc.stdout)
        self.assertNotIn("HALT:", proc.stdout)


if __name__ == "__main__":
    unittest.main()
