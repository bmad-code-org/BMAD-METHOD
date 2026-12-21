"""Deterministic render tests for bmad-distill."""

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
DISTILL_SKILL = REPO / "skills/core-tools/bmad-distill"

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


class DistillRenderTests(unittest.TestCase):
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

    def _assert_clean_snapshot(self, snap: Path) -> dict[str, str]:
        rendered: dict[str, str] = {}
        for path in sorted(snap.rglob("*.md")):
            rel = path.relative_to(snap).as_posix()
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(RENDER_EXPR_RE.search(text), f"unrendered Jinja in {rel}")
            self.assertNotIn("{skill-root}", text, f"unexpanded skill-root in {rel}")
            self.assertNotIn("\n\n\n", text, f"triple newline in {rel}")
            rendered[rel] = text
        return rendered

    def _run_cli(self, *extra_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(self.project / "_bmad/scripts/render_skill.py"),
                "--project-root",
                str(self.project),
                "--skill",
                str(DISTILL_SKILL),
                "--require-version",
                "2",
                *extra_args,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def test_workflow_icon_overrides(self):
        override = self.project / "_bmad/custom/bmad-distill.user.toml"
        for icon in ("👩🏾‍🔬💡", "[Notes]", ""):
            with self.subTest(icon=icon):
                override.write_text(f'[workflow]\nicon = "{icon}"\n', encoding="utf-8")
                text = rs.render(self.project, DISTILL_SKILL).read_text(encoding="utf-8")
                self.assertNotIn("⚗️", text)
                if icon:
                    self.assertIn(icon, text)

    def test_default_auto_render_includes_all_routes_and_strips_empty_blocks(self):
        workflow_path = rs.render(self.project, DISTILL_SKILL)
        rendered = self._assert_clean_snapshot(workflow_path.parent)

        self.assertIn("workflow.md", rendered)
        self.assertIn("references/single-source.md", rendered)
        self.assertIn("references/direct.md", rendered)
        self.assertIn("references/multi-source.md", rendered)
        self.assertIn("references/source-note.md", rendered)
        self.assertIn("references/distill.md", rendered)
        self.assertIn("references/review.md", rendered)

        workflow = rendered["workflow.md"]
        self.assertIn("# BMad Distill", workflow)
        self.assertIn("## Choose a workflow", workflow)
        self.assertIn("references/single-source.md", workflow)
        self.assertIn("references/multi-source.md", workflow)
        self.assertIn("references/direct.md", workflow)
        self.assertIn("_bmad-output/distill-sources", workflow)
        self.assertIn("_bmad-output/notes", workflow)
        self.assertIn("200 kB", workflow)
        self.assertIn("## On complete", workflow)
        self.assertNotIn("## Before starting", workflow)
        self.assertNotIn("## Persistent facts", workflow)
        self.assertNotIn("## On activation", workflow)

        # Auto purpose keeps conditional coordination markers in distill and review.
        self.assertIn("For coordination only:", rendered["references/distill.md"])
        self.assertIn("For coordination only:", rendered["references/review.md"])
        self.assertIn("200 kB (200000 bytes)", rendered["references/distill.md"])
        self.assertIn("200 kB (200000 bytes)", rendered["references/review.md"])

    def test_forced_modes_inline_only_selected_route(self):
        cases = (
            (
                "single",
                ("Read and distill the source into `<source-name>.md`", "references/review.md"),
                ("Spawn one subagent per readable source", "Read all readable source text in full"),
            ),
            (
                "direct",
                ("Read all readable source text in full", "references/review.md"),
                ("Spawn one subagent per readable source", "Read and distill the source into `<source-name>.md`"),
            ),
            (
                "multi",
                ("Spawn one subagent per readable source", "references/source-note.md", "references/distill.md"),
                ("Read all readable source text in full", "Read and distill the source into `<source-name>.md`"),
            ),
        )
        for mode, required_markers, forbidden_markers in cases:
            with self.subTest(mode=mode):
                workflow_path = rs.render(self.project, DISTILL_SKILL, assignments=[f"workflow.mode={mode}"])
                rendered = self._assert_clean_snapshot(workflow_path.parent)
                workflow = rendered["workflow.md"]
                self.assertNotIn("## Choose a workflow", workflow)
                for marker in required_markers:
                    self.assertIn(marker, workflow)
                for marker in forbidden_markers:
                    self.assertNotIn(marker, workflow)

    def test_purpose_branches_toggle_coordination_rules(self):
        understanding_path = rs.render(
            self.project,
            DISTILL_SKILL,
            assignments=["workflow.purpose=understanding"],
        )
        u_files = self._assert_clean_snapshot(understanding_path.parent)
        self.assertNotIn("Choose one purpose for the whole run.", u_files["workflow.md"])
        self.assertNotIn("Decisions and action items:", u_files["references/distill.md"])
        self.assertNotIn("For coordination only:", u_files["references/distill.md"])
        self.assertNotIn("Check every decision and outstanding action", u_files["references/review.md"])

        coordination_path = rs.render(
            self.project,
            DISTILL_SKILL,
            assignments=["workflow.purpose=coordination"],
        )
        c_files = self._assert_clean_snapshot(coordination_path.parent)
        self.assertNotIn("Choose one purpose for the whole run.", c_files["workflow.md"])
        self.assertIn("Decisions and action items:", c_files["references/distill.md"])
        self.assertNotIn("For coordination only:", c_files["references/distill.md"])
        self.assertIn("Check every decision and outstanding action", c_files["references/review.md"])
        self.assertNotIn("For coordination only:", c_files["references/review.md"])

    def test_customizations_inject_into_workflow_subagent_and_review(self):
        (self.project / "_bmad" / "custom" / "bmad-distill.toml").write_text(
            "[workflow]\n"
            'activation_steps_prepend = ["Check timezone first."]\n'
            'persistent_facts = ["Product name is RoomBooker."]\n'
            'activation_steps_append = ["Confirm target folder."]\n'
            'on_complete = "none"\n'
            "size_threshold_kb = 50\n"
            'sources_folder = "archive/raw-inputs"\n'
            'notes_folder = "docs/distilled"\n'
            'source_review_handoff = "Send {prompt} to external reviewer."\n'
            'combined_review_handoff = "Send {prompt} to combined reviewer."\n',
            encoding="utf-8",
        )
        workflow_path = rs.render(self.project, DISTILL_SKILL)
        rendered = self._assert_clean_snapshot(workflow_path.parent)

        workflow = rendered["workflow.md"]
        self.assertIn("## Before starting", workflow)
        self.assertIn("Check timezone first.", workflow)
        self.assertIn("## Persistent facts", workflow)
        self.assertIn("Product name is RoomBooker.", workflow)
        self.assertIn("## On activation", workflow)
        self.assertIn("Confirm target folder.", workflow)
        self.assertNotIn("## On complete", workflow)
        self.assertIn("archive/raw-inputs", workflow)
        self.assertIn("docs/distilled", workflow)
        self.assertIn("50 kB", workflow)

        # Persistent facts propagate to subagent source-note and review, not duplicated in standalone single-source.
        self.assertIn("Product name is RoomBooker.", rendered["references/source-note.md"])
        self.assertIn("Product name is RoomBooker.", rendered["references/review.md"])
        self.assertNotIn("Product name is RoomBooker.", rendered["references/single-source.md"])

        # Custom threshold and handoffs propagate.
        self.assertIn("50 kB (50000 bytes)", rendered["references/distill.md"])
        self.assertIn("50 kB (50000 bytes)", rendered["references/review.md"])
        self.assertIn("Send {prompt} to external reviewer.", rendered["references/single-source.md"])
        self.assertIn("Send {prompt} to combined reviewer.", rendered["references/direct.md"])

    def test_collection_settings_and_forced_handoffs(self):
        (self.project / "_bmad/custom/bmad-distill.toml").write_text(
            '[workflow]\ninclude = ["*.md"]\nexclude = ["raw/*"]\nnote_fields = ["owner=Rin"]\n', encoding="utf-8"
        )
        for purpose in ("auto", "coordination", "understanding"):
            for workers, count in (("none", 0), ("low", 2), ("normal", 3), ("high", 6)):
                path = rs.render(
                    self.project,
                    DISTILL_SKILL,
                    assignments=["workflow.mode=multi", f"workflow.purpose={purpose}", f"workflow.subagents={workers}"],
                )
                files = self._assert_clean_snapshot(path.parent)
                workflow = files["workflow.md"]
                for pattern in ("*.md", "raw/*"):
                    self.assertIn(pattern, files["references/selection.md"])
                for value in (
                    "owner=Rin",
                    "references/selection.md",
                    "references/update.md",
                    "references/hierarchical.md",
                ):
                    self.assertIn(value, workflow)
                if purpose != "auto":
                    self.assertIn(f"`purpose` = `{purpose}`", workflow)
                    self.assertIn(f"`purpose` = `{purpose}`", files["references/source-note.md"])
                if count:
                    self.assertIn(f"at most {count} workers", workflow)
                else:
                    self.assertNotIn("Spawn one subagent", workflow)
                    self.assertNotIn("Spawn a review subagent", files["references/source-note.md"])

    def test_invalid_values_halt_via_cli(self):
        for assignment, expected in (
            ("workflow.size_threshold_kb=0", "workflow.size_threshold_kb must be a positive integer"),
            ("workflow.subagents=all", "workflow.subagents must be none, low, normal or high"),
            ("workflow.mode=invalid", "workflow.mode must be auto, single, direct or multi"),
            ("workflow.purpose=invalid", "workflow.purpose must be auto, understanding or coordination"),
        ):
            with self.subTest(assignment=assignment):
                proc = self._run_cli("--set", assignment)
                self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertIn("HALT:", proc.stdout)
                self.assertIn(expected, proc.stdout)

    def test_cli_invocation_prints_rendered_workflow(self):
        proc = self._run_cli()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("# BMad Distill", proc.stdout)
        self.assertNotIn("HALT:", proc.stdout)


if __name__ == "__main__":
    unittest.main()
