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
CODE_REVIEW_SKILL = REPO / "skills/method/bmad-code-review"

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

    def test_default_interactive_quick_render_and_progressive_disclosure(self):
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
        self.assertIn("Try to open the newly written plan file for the user.", build_text)
        self.assertIn("Interactive Plan Gate", build_text)
        self.assertIn("Review (`quick`)", build_text)
        self.assertIn(lenses_path.as_posix(), build_text)
        self.assertIn("Run up to 2 passes", build_text)
        # Dead branches compiled out.
        self.assertNotIn("Review (`thorough`)", build_text)
        self.assertNotIn("factory-contract.md", build_text)
        self.assertNotIn("Ruling:", build_text)
        self.assertNotIn("Run these commands plus", build_text)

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
        self.assertNotIn("Try to open the newly written plan file for the user.", build_text)
        self.assertNotIn("Interactive Plan Gate", build_text)
        self.assertNotIn("stop and ask", build_text)
        self.assertNotIn("Review (`thorough`)", build_text)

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
        for review in ("quick", "thorough", "none"):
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
                    self.assertNotIn("An adequate change needs no findings", build_text)
                    self.assertIn("## 4. Verify (2 passes)", build_text)
                else:
                    self.assertTrue(lenses_path.is_file())
                    self.assertIn(f"Review (`{review}`)", build_text)
                    for txt in (build_text, refactor_text, debug_text):
                        self.assertIn(lenses_path.as_posix(), txt)
                    self.assertIn("## 4. Verify and Review (2 passes)", build_text)
                    for other in {"quick", "thorough"} - {review}:
                        self.assertNotIn(f"Review (`{other}`)", build_text)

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

        self.assertIn("Run up to 4 passes", build_text)
        self.assertIn("after 4 passes", build_text)
        self.assertIn("4 passes", refactor_text)
        self.assertIn("4 passes", debug_text)
        for txt in (build_text, refactor_text, simplify_text, debug_text):
            self.assertIn("- `uv run ruff check`", txt)
            self.assertIn("- `uv run pytest -q`", txt)
        self.assertNotIn("Discover and run the repo's own", build_text)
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
            ("workflow.review=auto", "workflow.review must be quick, thorough, or none, not auto"),
            ("workflow.review=cross-model", "workflow.review must be quick, thorough, or none"),
            ("workflow.review=terse", "workflow.review must be quick, thorough, or none"),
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

    def test_zero_hop_build_skills_reference_parity_and_render(self):
        shared_refs = ("build.md", "review-lenses.md", "factory-contract.md")
        for ref_name in shared_refs:
            dev_bytes = (DEV_SKILL / "references" / ref_name).read_bytes()
            for sibling in (BUILD_SKILL, BUILD_AUTO_SKILL):
                with self.subTest(sibling=sibling.name, ref=ref_name):
                    self.assertEqual(
                        (sibling / "references" / ref_name).read_bytes(),
                        dev_bytes,
                        f"{sibling.name}/references/{ref_name} drifted from bmad-agent-dev",
                    )

        # review-lenses.md inner body stays identical to bmad-code-review.
        dev_lenses = (DEV_SKILL / "references" / "review-lenses.md").read_text(encoding="utf-8")
        cr_lenses = (CODE_REVIEW_SKILL / "references" / "review-lenses.md").read_text(encoding="utf-8")
        self.assertEqual(
            dev_lenses,
            f'{{% if workflow.review != "none" %}}\n{cr_lenses}{{% endif %}}\n',
        )

        # bmad-build renders deprecation notice in interactive mode and strips it in auto mode.
        build_wf = rs.render(self.project, BUILD_SKILL)
        self._assert_clean_snapshot(build_wf.parent)
        build_wf_text = build_wf.read_text(encoding="utf-8")
        self.assertIn("bmad-agent-dev", build_wf_text)
        self.assertIn((build_wf.parent / "references" / "build.md").as_posix(), build_wf_text)
        self.assertIn(
            "Interactive Plan Gate", (build_wf.parent / "references" / "build.md").read_text(encoding="utf-8")
        )
        self.assertFalse((build_wf.parent / "references" / "factory-contract.md").exists())

        build_auto_override = rs.render(self.project, BUILD_SKILL, assignments=["workflow.mode=auto"])
        self._assert_clean_snapshot(build_auto_override.parent)
        self.assertNotIn("single-line notice", build_auto_override.read_text(encoding="utf-8"))

        # bmad-build-auto omits deprecation notice in auto mode, renders Loop Compatibility,
        # and flips both when overridden to interactive.
        auto_wf = rs.render(self.project, BUILD_AUTO_SKILL)
        self._assert_clean_snapshot(auto_wf.parent)
        auto_wf_text = auto_wf.read_text(encoding="utf-8")
        expected_out = (self.project.resolve() / "_bmad-output").as_posix()
        self.assertNotIn("single-line notice", auto_wf_text)
        self.assertIn("Autonomous mode:", auto_wf_text)
        self.assertIn("## Loop Compatibility", auto_wf_text)
        self.assertIn(f"{expected_out}/bmad-build-auto-result-<slug-or-timestamp>.md", auto_wf_text)
        self.assertNotIn("built-in review is disabled", auto_wf_text)
        self.assertIn((auto_wf.parent / "references" / "build.md").as_posix(), auto_wf_text)
        self.assertTrue((auto_wf.parent / "references" / "factory-contract.md").is_file())

        auto_review_none = rs.render(self.project, BUILD_AUTO_SKILL, assignments=["workflow.review=none"])
        self._assert_clean_snapshot(auto_review_none.parent)
        self.assertIn("built-in review is disabled", auto_review_none.read_text(encoding="utf-8"))
        self.assertFalse((auto_review_none.parent / "references" / "review-lenses.md").exists())

        auto_interactive = rs.render(self.project, BUILD_AUTO_SKILL, assignments=["workflow.mode=interactive"])
        self._assert_clean_snapshot(auto_interactive.parent)
        auto_interactive_text = auto_interactive.read_text(encoding="utf-8")
        self.assertIn("single-line notice", auto_interactive_text)
        self.assertNotIn("## Loop Compatibility", auto_interactive_text)

        # Deprecated bmad-build* skills accept review="auto" as an alias for "quick", while still halting on invalid values.
        for sibling, expected_notice in ((BUILD_SKILL, True), (BUILD_AUTO_SKILL, False)):
            with self.subTest(sibling=sibling.name, review="auto"):
                wf = rs.render(self.project, sibling, assignments=["workflow.review=auto"])
                self._assert_clean_snapshot(wf.parent)
                wf_text = wf.read_text(encoding="utf-8")
                build_text = (wf.parent / "references" / "build.md").read_text(encoding="utf-8")
                self.assertIn("Review (`quick`)", build_text)
                self.assertNotIn("Review (`thorough`)", build_text)
                self.assertTrue((wf.parent / "references" / "review-lenses.md").is_file())
                if expected_notice:
                    self.assertIn('`workflow.review = "auto"`', wf_text)
                else:
                    self.assertNotIn('`workflow.review = "auto"`', wf_text)
                with self.assertRaisesRegex(rs.RenderError, "workflow.review must be quick, thorough, none, or auto"):
                    rs.render(self.project, sibling, assignments=["workflow.review=terse"])


if __name__ == "__main__":
    unittest.main()
