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

    def test_default_interactive_medium_render_and_progressive_disclosure(self):
        workflow = rs.render(self.project, DEV_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_path = snap / "references" / "build.md"
        shape_path = snap / "references" / "shape.md"
        refactor_path = snap / "references" / "refactor.md"
        simplify_path = snap / "references" / "simplify.md"
        debug_path = snap / "references" / "debug.md"
        test_e2e_path = snap / "references" / "test-e2e.md"
        review_low_path = snap / "references" / "review-low.md"
        review_medium_path = snap / "references" / "review-medium.md"
        review_two_pass_path = snap / "references" / "review-two-pass.md"
        review_high_path = snap / "references" / "review-high.md"
        review_high_protocol_path = snap / "references" / "review-high-protocol.md"
        factory_path = snap / "references" / "factory-contract.md"

        for p in (
            build_path,
            shape_path,
            refactor_path,
            simplify_path,
            debug_path,
            test_e2e_path,
            review_low_path,
            review_medium_path,
            review_two_pass_path,
            review_high_path,
            review_high_protocol_path,
        ):
            self.assertTrue(p.is_file(), f"missing rendered reference {p.name}")
        # Interactive mode omits auto-only factory-contract.md; legacy monolithic review.md is gone.
        self.assertFalse(factory_path.exists())
        self.assertFalse((snap / "references" / "review.md").exists())

        # workflow.md is thin and links to compiled snapshot references (never raw source paths).
        self.assertIn("# Amelia Expert Developer", wf_text)
        self.assertIn("Pragmatic senior engineer:", wf_text)
        self.assertIn("Prefix replies with 💻.", wf_text)
        for omitted in ("Role:", "Identity:", "Style:", "Principles:"):
            self.assertNotIn(omitted, wf_text)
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

        build_text = build_path.read_text(encoding="utf-8")
        self.assertIn(shape_path.as_posix(), build_text)
        self.assertNotIn((DEV_SKILL / "references" / "shape.md").as_posix(), build_text)
        self.assertIn("Use the review level the user asked for, or `medium` if unspecified:", build_text)
        self.assertNotIn("(default:", build_text)
        self.assertNotIn("without silent downgrade", build_text)
        for level_code in ("`none`:", "`low`:", "`medium`:", "`high`:"):
            self.assertIn(level_code, build_text)
        for ref_path in (review_low_path, review_medium_path, review_high_path):
            self.assertIn(ref_path.as_posix(), build_text)
            self.assertNotIn((DEV_SKILL / "references" / ref_path.name).as_posix(), build_text)
        self.assertIn("up to 2 cycles", build_text)
        self.assertIn("<slug>-result.md", build_text)
        self.assertNotIn("LIGHT", build_text)
        self.assertNotIn("HEAVY", build_text)
        # Progressive disclosure and unused branches compiled out.
        self.assertNotIn("Reviewer target:", build_text)
        self.assertNotIn("PLAUSIBLE", build_text)
        self.assertNotIn("factory-contract.md", build_text)
        self.assertNotIn("Ruling:", build_text)
        self.assertNotIn("Always include these configured commands", build_text)

        shape_text = shape_path.read_text(encoding="utf-8")
        self.assertIn("spec-<slug>.md", shape_text)
        self.assertIn(build_path.as_posix(), shape_text)
        self.assertNotIn((DEV_SKILL / "references" / "build.md").as_posix(), shape_text)

        low_text = review_low_path.read_text(encoding="utf-8")
        self.assertIn(review_two_pass_path.as_posix(), low_text)
        med_text = review_medium_path.read_text(encoding="utf-8")
        self.assertIn(review_two_pass_path.as_posix(), med_text)
        self.assertNotIn("when available here", med_text)

        two_pass_text = review_two_pass_path.read_text(encoding="utf-8")
        self.assertIn("## Review Pass", two_pass_text)
        self.assertNotIn("## Project checks", two_pass_text)

        high_text = review_high_path.read_text(encoding="utf-8")
        self.assertIn(review_high_protocol_path.as_posix(), high_text)
        self.assertIn("PLAUSIBLE", high_text)
        self.assertNotIn("unverified_risks", high_text)
        self.assertNotIn("Reviewer dispatch:", high_text)

        high_proto_text = review_high_protocol_path.read_text(encoding="utf-8")
        self.assertIn("## Mechanical Angles", high_proto_text)
        self.assertIn("## Clean-Slate Gap Sweep", high_proto_text)
        self.assertNotIn("## Project checks", high_proto_text)

        # Refactor and debug delegate Sections 3-4 to the compiled build.md snapshot.
        for ref_path in (refactor_path, debug_path):
            ref_text = ref_path.read_text(encoding="utf-8")
            self.assertIn(build_path.as_posix(), ref_text)
            self.assertNotIn((DEV_SKILL / "references" / "build.md").as_posix(), ref_text)

        # Interactive mode keeps scenario confirmation and omits auto-only factory contract link.
        e2e_text = test_e2e_path.read_text(encoding="utf-8")
        self.assertIn("Confirm the scenario list", e2e_text)
        self.assertNotIn("factory-contract.md", e2e_text)

    def test_active_initiative_resolves_in_workflow_build_and_shape(self):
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
        shape_text = (snap / "references" / "shape.md").read_text(encoding="utf-8")
        self.assertIn(f"Ticket tree: `{expected}`", wf_text)
        self.assertNotIn("no active initiative", wf_text)
        self.assertIn(f"`{expected}/<slug>-result.md`", build_text)
        self.assertIn(f"`{expected}/spec-<slug>.md`", shape_text)

    def test_auto_mode_strips_interactive_branches_and_shape_reference(self):
        workflow = rs.render(self.project, DEV_SKILL, assignments=["workflow.mode=auto"])
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        refactor_text = (snap / "references" / "refactor.md").read_text(encoding="utf-8")
        debug_text = (snap / "references" / "debug.md").read_text(encoding="utf-8")
        e2e_text = (snap / "references" / "test-e2e.md").read_text(encoding="utf-8")
        shape_path = snap / "references" / "shape.md"
        factory_path = snap / "references" / "factory-contract.md"
        factory_text = factory_path.read_text(encoding="utf-8")

        # Auto mode omits interactive-only shape.md and includes auto-only factory-contract.md.
        self.assertFalse(shape_path.exists())
        self.assertTrue(factory_path.is_file())
        self.assertIn("Autonomous mode: skip greetings", wf_text)
        self.assertNotIn("Pragmatic senior engineer:", wf_text)
        self.assertNotIn("Prefix replies with", wf_text)
        self.assertNotIn("No request:", wf_text)
        self.assertNotIn("offer setup", wf_text)

        # Build auto mode: factory contract linked in Section 1, no interactive shaping or pauses.
        sec1, _, _ = build_text.partition("## 2. Implement and Test")
        self.assertIn(factory_path.as_posix(), sec1)
        self.assertIn("Ruling:", build_text)
        self.assertIn("plan_checkpoint", build_text)
        self.assertNotIn("shape.md", build_text)
        self.assertNotIn("stop and ask", build_text)
        self.assertNotIn("deferred-work.md", build_text)
        self.assertIn("Use the review level the user asked for, or `medium` if unspecified:", build_text)
        self.assertNotIn("if the user asks to leave changes uncommitted", build_text)

        # High review reference emits auto-mode unverified_risks handling.
        high_text = (snap / "references" / "review-high.md").read_text(encoding="utf-8")
        self.assertIn("unverified_risks", high_text)

        # Factory contract renders non-empty with result receipt schema in auto mode.
        self.assertTrue(factory_text.strip())
        self.assertIn('"result":', factory_text)
        self.assertIn("Spec checkpoint", factory_text)
        self.assertIn("review: medium", factory_text)
        self.assertNotIn("review_model:", factory_text)

        # Refactor, debug, and test-e2e strip all interactive prompts and link factory-contract.md in auto mode.
        for name, text in (("refactor", refactor_text), ("debug", debug_text), ("test-e2e", e2e_text)):
            with self.subTest(reference=name):
                self.assertIn(factory_path.as_posix(), text)
                self.assertNotIn('workflow.mode == "interactive"', text)
                self.assertNotIn("ask before", text)
                self.assertNotIn("stop and ask", text)
                self.assertNotIn("wait for confirmation", text)
        self.assertNotIn("Confirm the scenario list", e2e_text)
        self.assertIn('"result": null', e2e_text)

    def test_every_default_review_level_keeps_all_levels_available(self):
        for review in ("none", "low", "medium", "high"):
            with self.subTest(review=review):
                workflow = rs.render(self.project, DEV_SKILL, assignments=[f"workflow.review={review}"])
                snap = workflow.parent
                self._assert_clean_snapshot(snap)
                build_path = snap / "references" / "build.md"
                build_text = build_path.read_text(encoding="utf-8")
                refactor_text = (snap / "references" / "refactor.md").read_text(encoding="utf-8")
                debug_text = (snap / "references" / "debug.md").read_text(encoding="utf-8")

                for txt in (refactor_text, debug_text):
                    self.assertIn(build_path.as_posix(), txt)
                    self.assertNotIn("review-two-pass.md", txt)
                    self.assertNotIn("review-high.md", txt)

                self.assertIn(f"Use the review level the user asked for, or `{review}` if unspecified:", build_text)
                for code in ("`none`:", "`low`:", "`medium`:", "`high`:"):
                    self.assertIn(code, build_text)
                for ref_name in (
                    "review-low.md",
                    "review-medium.md",
                    "review-two-pass.md",
                    "review-high.md",
                    "review-high-protocol.md",
                ):
                    self.assertTrue((snap / "references" / ref_name).is_file())
                self.assertIn("## 3. Verify and Review\n", build_text)
                self.assertIn("**Review Record:**", build_text)
                self.assertIn("**Incidental bugs:**", build_text)

    def test_global_and_per_level_review_model_overrides(self):
        # Global review_model applies to medium and high (not none or low), including review-high.md and auto checkpoints.
        for review_model in ("   ", "alt-reviewer-model", "separate worker on alt model"):
            with self.subTest(global_model=review_model):
                workflow = rs.render(
                    self.project,
                    DEV_SKILL,
                    assignments=[
                        "workflow.mode=auto",
                        "workflow.review=high",
                        f'workflow.review_model="{review_model}"',
                    ],
                )
                snap = workflow.parent
                self._assert_clean_snapshot(snap)
                build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
                med_text = (snap / "references" / "review-medium.md").read_text(encoding="utf-8")
                high_text = (snap / "references" / "review-high.md").read_text(encoding="utf-8")
                factory_text = (snap / "references" / "factory-contract.md").read_text(encoding="utf-8")
                trimmed = review_model.strip()

                if not trimmed:
                    self.assertNotIn("Reviewer target:", build_text)
                    self.assertNotIn("when available here", med_text)
                    self.assertNotIn("Reviewer dispatch:", high_text)
                    self.assertNotIn("review_model:", factory_text)
                else:
                    # Global target attaches to medium and high only (2 occurrences in build.md).
                    self.assertEqual(build_text.count(f"Reviewer target: {trimmed}"), 2)
                    self.assertIn(f"through {trimmed} when available here", med_text)
                    self.assertIn(f"through {trimmed} when available here", high_text)
                    self.assertIn(f"review_model: {trimmed}", factory_text)

        # Per-level model overrides global review_model cleanly.
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            "\n".join(
                [
                    "[workflow]",
                    'review = "high"',
                    'review_model = "global-default-model"',
                    "[[workflow.review_levels]]",
                    'code = "medium"',
                    'description = "Fast swarm review"',
                    'prompt = "Read `{skill-root}/references/review-medium.md` fully and follow it."',
                    'model = "haiku swarm"',
                    "[[workflow.review_levels]]",
                    'code = "high"',
                    'description = "Deep external review"',
                    'prompt = "Read `{skill-root}/references/review-high.md` fully and follow it."',
                    'model = "separate orca session opus"',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        snap = rs.render(self.project, DEV_SKILL, assignments=["workflow.mode=auto"]).parent
        self._assert_clean_snapshot(snap)
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        med_text = (snap / "references" / "review-medium.md").read_text(encoding="utf-8")
        high_text = (snap / "references" / "review-high.md").read_text(encoding="utf-8")
        factory_text = (snap / "references" / "factory-contract.md").read_text(encoding="utf-8")
        self.assertIn("Reviewer target: haiku swarm", build_text)
        self.assertIn("Reviewer target: separate orca session opus", build_text)
        self.assertNotIn("global-default-model", build_text)
        self.assertIn("through haiku swarm when available here", med_text)
        self.assertIn("through separate orca session opus when available here", high_text)
        self.assertIn("review_model: separate orca session opus", factory_text)

    def test_custom_review_levels_add_override_and_disable(self):
        # Add a custom `xhigh` level (omitting optional `model`) and disable `none`.
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            "\n".join(
                [
                    "[workflow]",
                    'review = "xhigh"',
                    'review_model = "alt-reviewer-model"',
                    "[[workflow.review_levels]]",
                    'code = "none"',
                    'description = "Disabled"',
                    'prompt = ""',
                    "[[workflow.review_levels]]",
                    'code = "xhigh"',
                    'description = "Security + multi-pass audit"',
                    'prompt = "Run `{skill-root}/references/review-high.md` plus full threat modeling."',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        snap = rs.render(self.project, DEV_SKILL, assignments=["workflow.mode=auto"]).parent
        self._assert_clean_snapshot(snap)
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        factory_text = (snap / "references" / "factory-contract.md").read_text(encoding="utf-8")
        self.assertIn("Use the review level the user asked for, or `xhigh` if unspecified:", build_text)
        self.assertIn("`xhigh`: Security + multi-pass audit", build_text)
        self.assertIn((snap / "references" / "review-high.md").as_posix(), build_text)
        self.assertNotIn("- `none`:", build_text)
        self.assertIn("review: xhigh", factory_text)
        self.assertIn("review_model: alt-reviewer-model", factory_text)

        # Disabled level is rejected as default.
        res = self._cli("--set", "workflow.review=none")
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("workflow.review must be one of low, medium, high, xhigh, not none", res.stdout)

        # Disabling every review level halts cleanly.
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            "\n".join(
                f'[[workflow.review_levels]]\ncode = "{c}"\ndescription = "off"\nprompt = ""\n'
                for c in ("none", "low", "medium", "high")
            ),
            encoding="utf-8",
        )
        res_empty = self._cli()
        self.assertEqual(res_empty.returncode, 1, res_empty.stdout + res_empty.stderr)
        self.assertIn("must keep at least one active review level", res_empty.stdout)

    def test_commit_selector(self):
        # workflow.commit: local vs none across interactive (overridable default) and auto (strict)
        for mode in ("interactive", "auto"):
            for commit in ("local", "none"):
                with self.subTest(mode=mode, commit=commit):
                    wf = rs.render(
                        self.project,
                        DEV_SKILL,
                        assignments=[f"workflow.mode={mode}", f"workflow.commit={commit}"],
                    )
                    snap = wf.parent
                    self._assert_clean_snapshot(snap)
                    for ref in ("build.md", "test-e2e.md"):
                        txt = (snap / "references" / ref).read_text(encoding="utf-8")
                        self.assertNotIn("(default", txt.lower())
                        if mode == "interactive":
                            if commit == "local":
                                self.assertIn("leave", txt.lower())
                                self.assertIn("commit locally", txt.lower())
                            else:
                                self.assertIn("uncommitted", txt.lower())
                                self.assertIn("commit locally", txt.lower())
                        else:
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
                "agent.icon=🛠️",
                "agent.role=Own backend API delivery.",
                "agent.identity=Staff platform engineer.",
                "agent.communication_style=Terse bullet points.",
                'agent.principles=["Never skip database migration rollbacks."]',
            ],
        )
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        simplify_text = (snap / "references" / "simplify.md").read_text(encoding="utf-8")
        e2e_text = (snap / "references" / "test-e2e.md").read_text(encoding="utf-8")
        two_pass_text = (snap / "references" / "review-two-pass.md").read_text(encoding="utf-8")
        high_proto_text = (snap / "references" / "review-high-protocol.md").read_text(encoding="utf-8")

        self.assertIn("- Check VPN connection", wf_text)
        self.assertIn("- Never modify generated migrations", wf_text)
        self.assertIn("- Confirm active git branch", wf_text)
        self.assertIn("Prefix replies with 🛠️.", wf_text)
        self.assertIn("- **Role:** Own backend API delivery.", wf_text)
        self.assertIn("- **Identity:** Staff platform engineer.", wf_text)
        self.assertIn("- **Style:** Terse bullet points.", wf_text)
        self.assertIn("**Principles:**\n\n- Never skip database migration rollbacks.", wf_text)

        self.assertIn("up to 4 cycles", build_text)
        for txt in (build_text, simplify_text):
            self.assertIn("- `uv run ruff check`", txt)
            self.assertIn("- `uv run pytest -q`", txt)
        self.assertIn("Always include these configured commands", build_text)
        self.assertIn("Discover and run the repo's lint", build_text)
        for txt in (build_text, simplify_text, e2e_text):
            self.assertIn("Post build summary to #releases.", txt)

        for txt in (two_pass_text, high_proto_text):
            self.assertIn("## Project checks", txt)
            self.assertIn("- **Tenant isolation:** enforce tenant_id on all SQL queries.", txt)
        self.assertIn("leaving the two cold angles spec-blind", high_proto_text)

    def test_persistent_review_model_and_extra_review_lenses_render_when_default_none_or_low(self):
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            '[workflow]\nreview_model = "alt-reviewer-model"\nextra_review_lenses = ["**Audit:** check audit logs."]\n',
            encoding="utf-8",
        )
        for review in ("none", "low"):
            with self.subTest(review=review):
                snap = rs.render(self.project, DEV_SKILL, assignments=[f"workflow.review={review}"]).parent
                self._assert_clean_snapshot(snap)
                build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
                self.assertIn(f"Use the review level the user asked for, or `{review}` if unspecified:", build_text)
                self.assertEqual(build_text.count("Reviewer target: alt-reviewer-model"), 2)
                self.assertIn(
                    "check audit logs.", (snap / "references" / "review-two-pass.md").read_text(encoding="utf-8")
                )
                self.assertIn(
                    "check audit logs.", (snap / "references" / "review-high-protocol.md").read_text(encoding="utf-8")
                )

    def test_non_string_review_model_in_override_halts_deterministically(self):
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            "[workflow]\nreview_model = true\n",
            encoding="utf-8",
        )
        res = self._cli()
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(res.stdout.startswith("HALT:"), res.stdout)
        self.assertIn("review_model", res.stdout)

    def test_invalid_selectors_halt_deterministically(self):
        cases = (
            ("workflow.mode=turbo", "workflow.mode must be interactive or auto, not turbo"),
            ("workflow.review=auto", "workflow.review must be one of none, low, medium, high, not auto"),
            ("workflow.review=quick", "workflow.review must be one of none, low, medium, high, not quick"),
            ("workflow.review=thorough", "workflow.review must be one of none, low, medium, high, not thorough"),
            ("workflow.review=deep", "workflow.review must be one of none, low, medium, high, not deep"),
            ("workflow.review=cross-model", "workflow.review must be one of none, low, medium, high, not cross-model"),
            ("workflow.review=xhigh", "workflow.review must be one of none, low, medium, high, not xhigh"),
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
        self.assertIn("# Amelia Expert Developer", res.stdout)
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
