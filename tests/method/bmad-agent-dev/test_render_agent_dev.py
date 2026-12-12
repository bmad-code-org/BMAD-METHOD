"""Deterministic render tests for bmad-agent-dev across every selector and override."""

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
DEV_SKILL = REPO / "skills/method/bmad-agent-dev"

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


class DevAgentRenderTests(unittest.TestCase):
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
            self.assertIsNone(RENDER_EXPR_RE.search(text), f"unrendered Jinja in {md.relative_to(snap)}: {text}")
            self.assertNotIn("{skill-root}", text, f"unsubstituted {{skill-root}} in {md.relative_to(snap)}")

    def _cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(self.project / "_bmad" / "scripts" / "render_skill.py"),
                "--project-root",
                str(self.project),
                "--skill",
                str(DEV_SKILL),
                "--require-version",
                "2",
                *args,
            ],
            cwd=self.project,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )

    def test_default_interactive_terse_render_and_progressive_disclosure(self):
        workflow = rs.render(self.project, DEV_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_path = snap / "references" / "build.md"
        lenses_path = snap / "references" / "review-lenses.md"
        factory_path = snap / "references" / "factory-contract.md"

        self.assertTrue(build_path.is_file())
        self.assertTrue(lenses_path.is_file())
        # Interactive mode omits auto-only factory-contract.md.
        self.assertFalse(factory_path.exists())

        # workflow.md is thin and links to compiled references/build.md without inlining build steps.
        self.assertIn("# Amelia — Builder", wf_text)
        self.assertIn("💻", wf_text)
        self.assertIn(build_path.as_posix(), wf_text)
        self.assertIn("bmad-code-review", wf_text)
        self.assertIn("bmad-walkthrough", wf_text)
        self.assertIn("bmad-retrospective", wf_text)
        self.assertIn("bmad-customize", wf_text)
        self.assertIn((self.project.resolve() / "_bmad-output").as_posix(), wf_text)
        self.assertNotIn("_None._", wf_text)
        self.assertNotIn("Autonomous mode:", wf_text)
        self.assertNotIn("Interactive Plan Gate", wf_text)

        build_text = build_path.read_text(encoding="utf-8")
        self.assertIn("Interactive Plan Gate", build_text)
        self.assertIn("Review (`terse`)", build_text)
        self.assertIn(lenses_path.as_posix(), build_text)
        self.assertIn("`standard` stop-gate hooks", build_text)
        self.assertIn("Run up to 2 passes", build_text)
        # Dead branches compiled out.
        self.assertNotIn("fresh-context", build_text)
        self.assertNotIn("cross-model", build_text)
        self.assertNotIn("factory-contract.md", build_text)
        self.assertNotIn("Ruling:", build_text)
        self.assertNotIn("Run configured commands below", build_text)

        lenses_text = lenses_path.read_text(encoding="utf-8")
        self.assertIn("An adequate change needs no findings.", lenses_text)

    def test_active_initiative_resolves_in_workflow_and_build(self):
        (self.project / "_bmad" / "custom" / "config.user.toml").write_text(
            '[core]\nactive_initiative = "initiative-checkout"\n',
            encoding="utf-8",
        )
        workflow = rs.render(self.project, DEV_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        expected = (self.project.resolve() / "_bmad-output" / "initiative-checkout").as_posix()
        wf_text = workflow.read_text(encoding="utf-8")
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        self.assertIn(f"Ticket tree: `{expected}`", wf_text)
        self.assertNotIn("no active initiative", wf_text)
        self.assertIn(f"`{expected}/plan-<slug>.md`", build_text)

    def test_auto_mode_strips_interactive_branches_and_includes_factory_contract(self):
        # Persistent open_plan must compile completely out in auto mode without error.
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            '[workflow]\nopen_plan = "OPEN-PLAN-SENTINEL {project-root} {plan_file}"\n',
            encoding="utf-8",
        )
        workflow = rs.render(self.project, DEV_SKILL, assignments=["workflow.mode=auto"])
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        factory_path = snap / "references" / "factory-contract.md"

        self.assertTrue(factory_path.is_file())
        self.assertIn("Autonomous mode: skip greetings", wf_text)
        self.assertNotIn("Prefix replies with", wf_text)
        self.assertNotIn("No request:", wf_text)

        self.assertIn(factory_path.as_posix(), build_text)
        self.assertIn("Ruling:", build_text)
        self.assertNotIn("Interactive Plan Gate", build_text)
        self.assertNotIn("OPEN-PLAN-SENTINEL", build_text)
        self.assertNotIn("fresh-context", build_text)
        self.assertNotIn("cross-model", build_text)

    def test_every_review_selector_value(self):
        for review in ("terse", "fresh-context", "cross-model", "none"):
            with self.subTest(review=review):
                workflow = rs.render(self.project, DEV_SKILL, assignments=[f"workflow.review={review}"])
                snap = workflow.parent
                self._assert_clean_snapshot(snap)
                build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
                lenses_path = snap / "references" / "review-lenses.md"

                if review == "none":
                    self.assertFalse(lenses_path.exists())
                    self.assertNotIn("review-lenses.md", build_text)
                    self.assertNotIn("An adequate change needs no findings", build_text)
                    self.assertIn("## 4. Verify (2 passes)", build_text)
                else:
                    self.assertTrue(lenses_path.is_file())
                    self.assertIn(f"Review (`{review}`)", build_text)
                    self.assertIn(lenses_path.as_posix(), build_text)
                    self.assertIn("## 4. Verify and Bounded Review (2 passes)", build_text)
                    for other in {"terse", "fresh-context", "cross-model"} - {review}:
                        self.assertNotIn(f"Review (`{other}`)", build_text)

    def test_every_stop_gate_selector_value(self):
        for profile in ("off", "light", "standard", "strict"):
            with self.subTest(stop_gate=profile):
                workflow = rs.render(self.project, DEV_SKILL, assignments=[f"workflow.stop_gate={profile}"])
                snap = workflow.parent
                self._assert_clean_snapshot(snap)
                build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
                if profile == "off":
                    self.assertNotIn("stop-gate hooks", build_text)
                    self.assertNotIn("hooks.toml", build_text)
                else:
                    self.assertIn(f"`{profile}` stop-gate hooks", build_text)

    def test_max_loops_and_optional_overrides(self):
        workflow = rs.render(
            self.project,
            DEV_SKILL,
            assignments=[
                "workflow.max_loops=4",
                'workflow.open_plan=Run `code -r "{project-root}" "{plan_file}"`, root first.',
                'workflow.verify_commands=["uv run ruff check", "uv run pytest -q"]',
                'workflow.extra_review_lenses=["**Tenant isolation:** enforce tenant_id on all SQL queries."]',
                "workflow.on_complete=Post build summary to #releases.",
                'agent.activation_steps_prepend=["Check VPN connection"]',
                'agent.persistent_facts=["Never modify generated migrations"]',
                'agent.activation_steps_append=["Confirm active git branch"]',
            ],
        )
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        lenses_text = (snap / "references" / "review-lenses.md").read_text(encoding="utf-8")

        self.assertIn("- Check VPN connection", wf_text)
        self.assertIn("- Never modify generated migrations", wf_text)
        self.assertIn("- Confirm active git branch", wf_text)

        self.assertIn("Run up to 4 passes", build_text)
        self.assertIn("after 4 passes", build_text)
        self.assertIn('Run `code -r "{project-root}" "{plan_file}"`, root first.', build_text)
        self.assertIn("- `uv run ruff check`", build_text)
        self.assertIn("- `uv run pytest -q`", build_text)
        self.assertNotIn("Run scoped commands from `AGENTS.md`", build_text)
        self.assertIn("Post build summary to #releases.", build_text)

        self.assertIn("- **Tenant isolation:** enforce tenant_id on all SQL queries.", lenses_text)

    def test_persistent_extra_review_lenses_does_not_fail_when_review_none(self):
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            '[workflow]\nextra_review_lenses = ["**Audit:** check audit logs."]\n',
            encoding="utf-8",
        )
        workflow = rs.render(self.project, DEV_SKILL, assignments=["workflow.review=none"])
        snap = workflow.parent
        self._assert_clean_snapshot(snap)
        self.assertFalse((snap / "references" / "review-lenses.md").exists())

    def test_invalid_selectors_halt_deterministically(self):
        cases = (
            ("workflow.mode=turbo", "workflow.mode must be interactive or auto, not turbo"),
            ("workflow.review=thorough", "workflow.review must be terse, fresh-context, cross-model, or none"),
            ("workflow.stop_gate=mega", "workflow.stop_gate must be off, light, standard, or strict, not mega"),
            ("workflow.max_loops=0", "workflow.max_loops must be at least 1, not 0"),
            ("workflow.max_loops=-1", "workflow.max_loops must be at least 1, not -1"),
            ("workflow.max_loops=many", "invalid TOML value"),
        )
        for assignment, expected in cases:
            with self.subTest(assignment=assignment):
                res = self._cli("--set", assignment)
                self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
                self.assertTrue(res.stdout.startswith("HALT:"), res.stdout)
                self.assertEqual(len(res.stdout.splitlines()), 1, res.stdout)
                self.assertIn(expected, res.stdout)
                self.assertNotIn("Traceback", res.stdout + res.stderr)
                self.assertFalse((self.project / "_bmad" / "render").exists())

    def test_skill_md_command_dispatches_via_cli(self):
        text = (DEV_SKILL / "SKILL.md").read_text(encoding="utf-8")
        fenced = re.search(r"```bash\n(.*?)```", text, re.S)
        self.assertIsNotNone(fenced)
        command = (
            fenced.group(1).strip().replace("{project-root}", str(self.project)).replace("{skill-root}", str(DEV_SKILL))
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
        self.assertIn("# Amelia — Builder", res.stdout)
        self.assertFalse(res.stdout.startswith("HALT:"))


if __name__ == "__main__":
    unittest.main()
