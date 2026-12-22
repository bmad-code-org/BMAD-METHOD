"""Deterministic tests for split PO templates, legacy overrides, and facilitated template metadata."""

from __future__ import annotations

import json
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
PO_SKILL = REPO / "skills/method/bmad-agent-po"
DOC_TEMPLATES = REPO / "skills/method/bmod-method/doc-templates"
LIST_TEMPLATES = BMAD_SCRIPTS / "list_templates.py"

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


class RenderAndTemplateTests(unittest.TestCase):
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
        for md in sorted(snap.rglob("*.md")):
            text = md.read_text(encoding="utf-8")
            self.assertIsNone(RENDER_EXPR_RE.search(text), f"unrendered Jinja in {md.relative_to(snap)}")
            self.assertNotIn("{skill-root}", text, f"unsubstituted {{skill-root}} in {md.relative_to(snap)}")

    def test_default_render_resolves_split_templates_and_assets_exist(self):
        workflow = rs.render(self.project, PO_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        self.assertTrue(workflow.read_text(encoding="utf-8").strip())
        spec = (snap / "references" / "spec.md").read_text(encoding="utf-8")
        slice_doc = (snap / "references" / "slice.md").read_text(encoding="utf-8")
        ticket = (snap / "references" / "ticket.md").read_text(encoding="utf-8")
        validate_checks = (snap / "references" / "validate-checks.md").read_text(encoding="utf-8")

        init_tpl = (snap / "assets" / "initiative-template.md").as_posix()
        epic_tpl = (snap / "assets" / "epic-template.md").as_posix()
        story_tpl = (snap / "assets" / "story-template.md").as_posix()
        bug_tpl = (snap / "assets" / "bug-template.md").as_posix()
        spike_tpl = (snap / "assets" / "spike-template.md").as_posix()

        for path_str in (init_tpl, epic_tpl, story_tpl, bug_tpl, spike_tpl):
            self.assertTrue(Path(path_str).is_file(), f"missing rendered template asset: {path_str}")
        self.assertTrue((snap / "assets" / "ticket-template.md").is_file())
        self.assertTrue((snap / "assets" / "tickets-template.toml").is_file())

        self.assertIn(init_tpl, spec)
        self.assertIn(epic_tpl, spec)

        self.assertIn(init_tpl, slice_doc)
        self.assertIn(epic_tpl, slice_doc)
        self.assertIn(story_tpl, slice_doc)

        for path_str in (init_tpl, epic_tpl, story_tpl, bug_tpl, spike_tpl):
            self.assertIn(path_str, ticket)
        for text in (spec, slice_doc, ticket, validate_checks):
            self.assertNotIn("spec_lint.py", text)

    def test_legacy_ticket_template_override_preserved(self):
        legacy_path = "_bmad/custom/my-legacy-ticket.md"
        (self.project / "_bmad" / "custom" / "bmad-agent-po.toml").write_text(
            f'[workflow]\nticket_template = "{legacy_path}"\n',
            encoding="utf-8",
        )

        workflow = rs.render(self.project, PO_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        for rel in ("references/spec.md", "references/slice.md", "references/ticket.md"):
            text = (snap / rel).read_text(encoding="utf-8")
            self.assertIn(legacy_path, text, f"{rel} did not render legacy ticket_template override")
            self.assertNotIn("initiative-template.md", text)
            self.assertNotIn("epic-template.md", text)
            self.assertNotIn("story-template.md", text)
        for rel in (
            "references/spec.md",
            "references/slice.md",
            "references/ticket.md",
            "references/validate-checks.md",
        ):
            text = (snap / rel).read_text(encoding="utf-8")
            self.assertNotIn("spec_lint.py", text, f"{rel} leaked spec_lint.py gate")

    def test_individual_split_template_overrides_render_cleanly(self):
        (self.project / "_bmad" / "custom" / "bmad-agent-po.toml").write_text(
            "[workflow]\n"
            'initiative_ticket_template = "_bmad/custom/init.md"\n'
            'epic_ticket_template = "_bmad/custom/epic.md"\n'
            'story_ticket_template = "_bmad/custom/story.md"\n',
            encoding="utf-8",
        )
        workflow = rs.render(self.project, PO_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        spec = (snap / "references" / "spec.md").read_text(encoding="utf-8")
        slice_doc = (snap / "references" / "slice.md").read_text(encoding="utf-8")
        ticket = (snap / "references" / "ticket.md").read_text(encoding="utf-8")
        self.assertIn("_bmad/custom/init.md", spec)
        self.assertIn("_bmad/custom/epic.md", spec)
        self.assertIn("_bmad/custom/story.md", slice_doc)
        for path_str in ("_bmad/custom/init.md", "_bmad/custom/epic.md", "_bmad/custom/story.md"):
            self.assertIn(path_str, ticket)

    def test_list_templates_resolves_metadata_cleanly(self):
        res = subprocess.run(
            [sys.executable, str(LIST_TEMPLATES), str(DOC_TEMPLATES)],
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["unreachable"], [])
        self.assertEqual(data["orphaned"], [])

        by_id = {tpl["id"]: tpl for tpl in data["templates"]}
        technical_ids = (
            "prd-program",
            "prd",
            "prd-epic",
            "srs",
            "arch-epic",
            "ux-epic",
            "decision-record",
        )
        for tpl_id in technical_ids:
            with self.subTest(template=tpl_id):
                self.assertIn(tpl_id, by_id)
                tpl = by_id[tpl_id]
                self.assertEqual(tpl["order_problems"], [])
                self.assertEqual(tpl["lint"], "")

        self.assertEqual(by_id["prd-program"]["forbid_id_prefixes"], ["FR", "REQ"])
        self.assertEqual(by_id["prd"]["forbid_id_prefixes"], ["FR", "REQ"])

        natural_voice_ids = ("prfaq", "pitch", "narrative", "brief", "brand-identity")
        for tpl_id in natural_voice_ids:
            with self.subTest(natural_voice=tpl_id):
                self.assertIn(tpl_id, by_id)
                tpl = by_id[tpl_id]
                self.assertEqual(tpl["lint"], "")
                self.assertEqual(tpl["order_problems"], [])


if __name__ == "__main__":
    unittest.main()
