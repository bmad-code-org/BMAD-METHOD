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
BUILD_SKILL = REPO / "skills/method/bmad-build"
BUILD_AUTO_SKILL = REPO / "skills/method/bmad-build-auto"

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
            self.assertNotIn("\n\n\n", text, f"collapsed triple newline in {md.relative_to(snap)}")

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

    def test_default_interactive_thorough_render_and_progressive_disclosure(self):
        workflow = rs.render(self.project, DEV_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_path = snap / "references" / "build.md"
        refactor_path = snap / "references" / "refactor.md"
        simplify_path = snap / "references" / "simplify.md"
        debug_path = snap / "references" / "debug.md"
        test_e2e_path = snap / "references" / "test-e2e.md"
        lenses_path = snap / "references" / "review-lenses.md"
        factory_path = snap / "references" / "factory-contract.md"

        for p in (build_path, refactor_path, simplify_path, debug_path, test_e2e_path, lenses_path):
            self.assertTrue(p.is_file(), f"missing rendered reference {p.name}")
        # Interactive mode omits auto-only factory-contract.md.
        self.assertFalse(factory_path.exists())

        # workflow.md is thin and links to compiled snapshot references (never raw source paths).
        self.assertIn("# Amelia — Builder", wf_text)
        self.assertIn("💻", wf_text)
        for p in (build_path, refactor_path, simplify_path, debug_path, test_e2e_path):
            self.assertIn(p.as_posix(), wf_text)
            self.assertNotIn((DEV_SKILL / "references" / p.name).as_posix(), wf_text)
        self.assertIn("bmad-code-review", wf_text)
        self.assertIn("bmad-walkthrough", wf_text)
        self.assertIn("bmad-retrospective", wf_text)
        self.assertIn("bmad-customize", wf_text)
        self.assertIn("`REFACTOR`:", wf_text)
        self.assertIn("`SIMPLIFY`:", wf_text)
        self.assertIn("`DEBUG`:", wf_text)
        self.assertIn("`TEST`:", wf_text)
        self.assertIn((self.project.resolve() / "_bmad-output").as_posix(), wf_text)
        self.assertNotIn("_None._", wf_text)
        self.assertNotIn("Autonomous mode:", wf_text)
        self.assertNotIn("Interactive Plan Gate", wf_text)

        build_text = build_path.read_text(encoding="utf-8")
        self.assertIn("try to open the plan file", build_text)
        self.assertIn("Interactive Plan Gate", build_text)
        self.assertIn("Review (`thorough`)", build_text)
        self.assertIn(lenses_path.as_posix(), build_text)
        self.assertIn("up to 2 cycles", build_text)
        # Dead branches compiled out.
        self.assertNotIn("Review (`quick`)", build_text)
        self.assertNotIn("factory-contract.md", build_text)
        self.assertNotIn("Ruling:", build_text)
        self.assertNotIn("Always include these configured commands", build_text)

        lenses_text = lenses_path.read_text(encoding="utf-8")
        self.assertTrue(lenses_text.strip())
        self.assertNotIn("## Extra project lenses", lenses_text)

        # Interactive mode keeps scenario confirmation and omits auto-only factory contract link.
        e2e_text = test_e2e_path.read_text(encoding="utf-8")
        self.assertIn("Confirm the scenario list", e2e_text)
        self.assertNotIn("factory-contract.md", e2e_text)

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

    def test_auto_mode_strips_interactive_branches_across_all_workflows(self):
        workflow = rs.render(self.project, DEV_SKILL, assignments=["workflow.mode=auto"])
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        refactor_text = (snap / "references" / "refactor.md").read_text(encoding="utf-8")
        debug_text = (snap / "references" / "debug.md").read_text(encoding="utf-8")
        e2e_text = (snap / "references" / "test-e2e.md").read_text(encoding="utf-8")
        factory_path = snap / "references" / "factory-contract.md"
        factory_text = factory_path.read_text(encoding="utf-8")

        self.assertTrue(factory_path.is_file())
        self.assertIn("Autonomous mode: skip greetings", wf_text)
        self.assertNotIn("Prefix replies with", wf_text)
        self.assertNotIn("No request:", wf_text)
        self.assertNotIn("offer setup", wf_text)

        # Build auto mode: factory contract linked in Section 1, no GUI editor open, no interactive pauses.
        sec1, _, _ = build_text.partition("## 2. Plan File")
        self.assertIn(factory_path.as_posix(), sec1)
        self.assertIn("Ruling:", build_text)
        self.assertIn("plan_checkpoint", build_text)
        self.assertNotIn("try to open the plan file", build_text)
        self.assertNotIn("Interactive Plan Gate", build_text)
        self.assertNotIn("stop and ask", build_text)
        self.assertNotIn("Review (`quick`)", build_text)

        # Factory contract renders non-empty in auto mode.
        self.assertTrue(factory_text.strip())

        # Refactor, debug, and test-e2e strip all interactive prompts and link factory-contract.md in auto mode.
        for name, text in (("refactor", refactor_text), ("debug", debug_text), ("test-e2e", e2e_text)):
            with self.subTest(reference=name):
                self.assertIn(factory_path.as_posix(), text)
                self.assertNotIn('workflow.mode == "interactive"', text)
                self.assertNotIn("ask before", text)
                self.assertNotIn("stop and ask", text)
                self.assertNotIn("wait for confirmation", text)
        self.assertNotIn("Confirm the scenario list", e2e_text)

    def test_every_review_selector_value(self):
        for review in ("quick", "thorough", "cross-model", "none"):
            with self.subTest(review=review):
                workflow = rs.render(self.project, DEV_SKILL, assignments=[f"workflow.review={review}"])
                snap = workflow.parent
                self._assert_clean_snapshot(snap)
                build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
                refactor_text = (snap / "references" / "refactor.md").read_text(encoding="utf-8")
                debug_text = (snap / "references" / "debug.md").read_text(encoding="utf-8")
                lenses_path = snap / "references" / "review-lenses.md"

                if review == "none":
                    self.assertFalse(lenses_path.exists())
                    for txt in (build_text, refactor_text, debug_text):
                        self.assertNotIn("review-lenses.md", txt)
                    self.assertNotIn("Review (`", build_text)
                    self.assertNotIn("Review Record (`HEAVY`)", build_text)
                    self.assertNotIn("Repeat checks and review", build_text)
                    self.assertIn("Repeat checks after fixes", build_text)
                    self.assertIn("## 4. Verify\n", build_text)
                else:
                    self.assertTrue(lenses_path.is_file())
                    self.assertIn(f"Review (`{review}`)", build_text)
                    for txt in (build_text, refactor_text, debug_text):
                        self.assertIn(lenses_path.as_posix(), txt)
                        if review == "cross-model":
                            self.assertIn("second model family", txt)
                        else:
                            self.assertNotIn("second model family", txt)
                    self.assertIn("## 4. Verify\n", build_text)
                    for other in {"quick", "thorough", "cross-model"} - {review}:
                        self.assertNotIn(f"Review (`{other}`)", build_text)

    def test_plan_and_commit_selectors(self):
        # workflow.plan: always vs interactive-only (both modes) vs none (both modes)
        plan_cases = (
            ("interactive", "always", True),
            ("auto", "always", True),
            ("interactive", "interactive-only", True),
            ("auto", "interactive-only", False),
            ("interactive", "none", False),
            ("auto", "none", False),
        )
        for mode, plan, expects_plan_file in plan_cases:
            with self.subTest(mode=mode, plan=plan):
                wf = rs.render(
                    self.project,
                    DEV_SKILL,
                    assignments=[f"workflow.mode={mode}", f"workflow.plan={plan}"],
                )
                snap = wf.parent
                self._assert_clean_snapshot(snap)
                build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
                if expects_plan_file:
                    self.assertIn("## 2. Plan File (`HEAVY`)", build_text)
                    self.assertNotIn("## 2. Plan (`HEAVY`, in-context)", build_text)
                    self.assertIn("Append `## Verification & AC Proof`", build_text)
                else:
                    self.assertIn("## 2. Plan (`HEAVY`, in-context)", build_text)
                    self.assertNotIn("## 2. Plan File (`HEAVY`)", build_text)
                    self.assertIn("Include a `Verification & AC Proof` table", build_text)
                    if mode == "interactive":
                        self.assertIn("Interactive Plan Gate", build_text)
                    else:
                        self.assertNotIn("Interactive Plan Gate", build_text)
                        self.assertIn("Plan Checkpoint", build_text)

        # workflow.commit: local vs none across build, refactor, debug, and test-e2e
        for commit in ("local", "none"):
            with self.subTest(commit=commit):
                wf = rs.render(self.project, DEV_SKILL, assignments=[f"workflow.commit={commit}"])
                snap = wf.parent
                self._assert_clean_snapshot(snap)
                for ref in ("build.md", "refactor.md", "debug.md", "test-e2e.md"):
                    txt = (snap / "references" / ref).read_text(encoding="utf-8")
                    if commit == "local":
                        self.assertNotIn("uncommitted in the working tree", txt)
                    else:
                        self.assertIn("uncommitted in the working tree", txt)
                        self.assertNotIn("commit locally", txt.lower())

    def test_max_loops_and_optional_overrides(self):
        workflow = rs.render(
            self.project,
            DEV_SKILL,
            assignments=[
                "workflow.max_loops=4",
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
        refactor_text = (snap / "references" / "refactor.md").read_text(encoding="utf-8")
        simplify_text = (snap / "references" / "simplify.md").read_text(encoding="utf-8")
        debug_text = (snap / "references" / "debug.md").read_text(encoding="utf-8")
        e2e_text = (snap / "references" / "test-e2e.md").read_text(encoding="utf-8")
        lenses_text = (snap / "references" / "review-lenses.md").read_text(encoding="utf-8")

        self.assertIn("- Check VPN connection", wf_text)
        self.assertIn("- Never modify generated migrations", wf_text)
        self.assertIn("- Confirm active git branch", wf_text)

        self.assertIn("up to 4 cycles", build_text)
        self.assertIn("4 passes", refactor_text)
        self.assertIn("4 passes", debug_text)
        for txt in (build_text, refactor_text, simplify_text, debug_text):
            self.assertIn("- `uv run ruff check`", txt)
            self.assertIn("- `uv run pytest -q`", txt)
        self.assertIn("Always include these configured commands", build_text)
        self.assertIn("Discover and run the repo's lint", build_text)
        for txt in (build_text, refactor_text, simplify_text, debug_text, e2e_text):
            self.assertIn("Post build summary to #releases.", txt)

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
            ("workflow.plan=sometimes", "workflow.plan must be always, interactive-only, or none, not sometimes"),
            ("workflow.review=auto", "workflow.review must be quick, thorough, cross-model, or none, not auto"),
            ("workflow.review=terse", "workflow.review must be quick, thorough, cross-model, or none"),
            ("workflow.commit=push", "workflow.commit must be local or none, not push"),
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

    def test_deprecated_build_skills_render_with_deprecation_notice(self):
        for sibling in (BUILD_SKILL, BUILD_AUTO_SKILL):
            with self.subTest(sibling=sibling.name):
                skill_md = (sibling / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn("Deprecated in favor of bmad-agent-dev", skill_md)
                self.assertIn("Do not auto-select", skill_md)
                wf = rs.render(self.project, sibling)
                wf_text = wf.read_text(encoding="utf-8")
                self.assertIn("Deprecation notice:", wf_text)
                self.assertIn("bmad-agent-dev", wf_text)


if __name__ == "__main__":
    unittest.main()
