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
        orchestrated_path = snap / "references" / "build-orchestrated.md"
        verify_review_path = snap / "references" / "verify-review.md"
        finalize_path = snap / "references" / "finalize.md"
        spec_path = snap / "references" / "spec.md"
        refactor_path = snap / "references" / "refactor.md"
        simplify_path = snap / "references" / "simplify.md"
        debug_path = snap / "references" / "debug.md"
        test_e2e_path = snap / "references" / "test-e2e.md"
        review_medium_path = snap / "references" / "review-medium.md"
        review_two_pass_path = snap / "references" / "review-two-pass.md"
        review_high_path = snap / "references" / "review-high.md"
        review_high_protocol_path = snap / "references" / "review-high-protocol.md"
        factory_path = snap / "references" / "factory-contract.md"

        for p in (
            build_path,
            orchestrated_path,
            verify_review_path,
            finalize_path,
            spec_path,
            refactor_path,
            simplify_path,
            debug_path,
            test_e2e_path,
            review_medium_path,
            review_two_pass_path,
            review_high_path,
            review_high_protocol_path,
        ):
            self.assertTrue(p.is_file(), f"missing rendered reference {p.name}")
        # Interactive mode omits auto-only factory-contract.md; deleted wrappers stay gone.
        self.assertFalse(factory_path.exists())
        self.assertFalse((snap / "references" / "review.md").exists())
        self.assertFalse((snap / "references" / "review-low.md").exists())

        # workflow.md is thin and links to compiled snapshot references (never raw source paths).
        self.assertIn("# Amelia Expert Developer", wf_text)
        self.assertIn("Pragmatic senior engineer:", wf_text)
        self.assertIn("Prefix replies with 💻.", wf_text)
        for omitted in ("Role:", "Identity:", "Style:", "Principles:"):
            self.assertNotIn(omitted, wf_text)
        for p in (build_path, orchestrated_path, refactor_path, simplify_path, debug_path, test_e2e_path):
            self.assertIn(p.as_posix(), wf_text)
            self.assertNotIn((DEV_SKILL / "references" / p.name).as_posix(), wf_text)
        self.assertIn("`ORCHESTRATE`:", wf_text)
        self.assertIn("route general build, feature, or ticket requests to `BUILD`", wf_text)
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
        verify_review_text = verify_review_path.read_text(encoding="utf-8")
        finalize_text = finalize_path.read_text(encoding="utf-8")
        self.assertIn(spec_path.as_posix(), build_text)
        self.assertNotIn((DEV_SKILL / "references" / "spec.md").as_posix(), build_text)
        self.assertIn(verify_review_path.as_posix(), build_text)
        self.assertNotIn((DEV_SKILL / "references" / "verify-review.md").as_posix(), build_text)
        self.assertIn(finalize_path.as_posix(), verify_review_text)
        self.assertNotIn((DEV_SKILL / "references" / "finalize.md").as_posix(), verify_review_text)
        self.assertIn("Use the review level the user asked for, or `medium` if unspecified:", verify_review_text)
        self.assertNotIn("(default:", verify_review_text)
        self.assertNotIn("without silent downgrade", verify_review_text)
        for level_code in ("`none`:", "`low`:", "`medium`:", "`high`:"):
            self.assertIn(level_code, verify_review_text)
        for ref_path in (review_two_pass_path, review_medium_path, review_high_path):
            self.assertIn(ref_path.as_posix(), verify_review_text)
            self.assertNotIn((DEV_SKILL / "references" / ref_path.name).as_posix(), verify_review_text)
        self.assertIn("re-run full verification checks fresh and confirm zero regressions", verify_review_text)
        self.assertNotIn("max_loops", verify_review_text)
        self.assertIn("Run the full relevant repository verification suite fresh", verify_review_text)
        self.assertNotIn("Run all configured verification commands", verify_review_text)
        self.assertIn("<slug>-result.md", finalize_text)
        self.assertIn("**Review Record:**", finalize_text)
        self.assertIn("interactive: true", finalize_text)
        self.assertNotIn("done_checkpoint", finalize_text)
        self.assertNotIn("```json", finalize_text)
        self.assertNotIn("LIGHT", build_text)
        self.assertNotIn("HEAVY", build_text)
        # Progressive disclosure and unused branches compiled out.
        self.assertNotIn("Reviewer target:", verify_review_text)
        self.assertNotIn("PLAUSIBLE", build_text)
        self.assertNotIn("PLAUSIBLE", verify_review_text)
        self.assertNotIn("factory-contract.md", build_text)
        self.assertNotIn("factory-contract.md", verify_review_text)
        self.assertNotIn("factory-contract.md", finalize_text)
        self.assertNotIn("blocked_reason", build_text)
        self.assertIn("Ruling:", build_text)
        self.assertIn("Ruling:", finalize_text)

        spec_text = spec_path.read_text(encoding="utf-8")
        self.assertIn("spec-<slug>.md", spec_text)
        self.assertIn(build_path.as_posix(), spec_text)
        self.assertIn(orchestrated_path.as_posix(), spec_text)
        self.assertNotIn((DEV_SKILL / "references" / "build.md").as_posix(), spec_text)

        med_text = review_medium_path.read_text(encoding="utf-8")
        self.assertIn(review_two_pass_path.as_posix(), med_text)
        self.assertIn("Reviewer target", med_text)

        two_pass_text = review_two_pass_path.read_text(encoding="utf-8")
        self.assertIn("## Review Pass", two_pass_text)
        self.assertNotIn("## Project checks", two_pass_text)

        high_text = review_high_path.read_text(encoding="utf-8")
        self.assertIn(review_high_protocol_path.as_posix(), high_text)
        self.assertIn("PLAUSIBLE", high_text)
        self.assertIn("Reviewer target", high_text)
        self.assertNotIn("unverified_risks", high_text)

        high_proto_text = review_high_protocol_path.read_text(encoding="utf-8")
        self.assertIn("## Review Angles", high_proto_text)
        self.assertIn("## Fresh Gap Sweep", high_proto_text)
        self.assertNotIn("## Project checks", high_proto_text)

        # Build, refactor, and debug delegate whole-file verify/review/finalize to verify-review.md.
        for ref_path in (build_path, refactor_path, debug_path):
            ref_text = ref_path.read_text(encoding="utf-8")
            self.assertIn(verify_review_path.as_posix(), ref_text)
            self.assertNotIn((DEV_SKILL / "references" / "verify-review.md").as_posix(), ref_text)

        # Interactive mode keeps scenario confirmation and omits auto-only JSON block and factory contract link.
        e2e_text = test_e2e_path.read_text(encoding="utf-8")
        self.assertIn("Confirm the scenario list", e2e_text)
        self.assertNotIn("factory-contract.md", e2e_text)
        self.assertNotIn("```json", e2e_text)

    def test_active_initiative_resolves_in_workflow_build_and_spec(self):
        (self.project / "_bmad" / "custom" / "config.user.toml").write_text(
            '[core]\nactive_initiative = "initiative-checkout"\n',
            encoding="utf-8",
        )
        workflow = rs.render(self.project, DEV_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        expected = (self.project.resolve() / "_bmad-output" / "initiative-checkout").as_posix()
        wf_text = workflow.read_text(encoding="utf-8")
        finalize_text = (snap / "references" / "finalize.md").read_text(encoding="utf-8")
        spec_text = (snap / "references" / "spec.md").read_text(encoding="utf-8")
        self.assertIn(f"Active ticket tree and output folder: `{expected}`", wf_text)
        self.assertNotIn("no active ticket tree", wf_text)
        self.assertIn(f"`{expected}/<slug>-result.md`", finalize_text)
        self.assertIn(f"`{expected}/deferred-work.md`", finalize_text)
        self.assertIn(f"`{expected}/spec-<slug>.md`", spec_text)

    def test_auto_mode_strips_interactive_branches_and_spec_reference(self):
        workflow = rs.render(self.project, DEV_SKILL, assignments=["workflow.interactive=false"])
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
        verify_review_text = (snap / "references" / "verify-review.md").read_text(encoding="utf-8")
        finalize_text = (snap / "references" / "finalize.md").read_text(encoding="utf-8")
        refactor_text = (snap / "references" / "refactor.md").read_text(encoding="utf-8")
        debug_text = (snap / "references" / "debug.md").read_text(encoding="utf-8")
        e2e_text = (snap / "references" / "test-e2e.md").read_text(encoding="utf-8")
        spec_path = snap / "references" / "spec.md"
        orchestrated_path = snap / "references" / "build-orchestrated.md"
        factory_path = snap / "references" / "factory-contract.md"
        factory_text = factory_path.read_text(encoding="utf-8")

        # Child-worker non-interactive mode (orchestrator=false) omits both spec.md and build-orchestrated.md.
        self.assertFalse(spec_path.exists())
        self.assertFalse(orchestrated_path.exists())
        self.assertTrue(factory_path.is_file())
        self.assertIn("Autonomous mode: skip greetings", wf_text)
        self.assertNotIn("`ORCHESTRATE`:", wf_text)
        self.assertIn("route build, feature, or ticket requests to `BUILD` directly", wf_text)
        self.assertNotIn("Pragmatic senior engineer:", wf_text)
        self.assertNotIn("Prefix replies with", wf_text)
        self.assertNotIn("When invoked with no request", wf_text)
        self.assertNotIn("offer setup", wf_text)

        # Build auto mode: factory contract linked in Section 1, no interactive spec drafting or pauses.
        sec1, _, _ = build_text.partition("## 2. Implement and Test")
        self.assertIn(factory_path.as_posix(), sec1)
        self.assertIn("Ruling:", build_text)
        self.assertIn("plan_checkpoint", build_text)
        self.assertNotIn("spec.md", build_text)
        self.assertNotIn("stop and ask", build_text)
        self.assertIn("Use the review level the user asked for, or `medium` if unspecified:", verify_review_text)
        self.assertIn("mark <ref> blocked --blocked", verify_review_text)
        self.assertIn("interactive: false", finalize_text)
        self.assertIn("done_checkpoint", finalize_text)
        self.assertIn(factory_path.as_posix(), finalize_text)
        self.assertIn("```json", finalize_text)
        self.assertIn('"unverified_risks":', finalize_text)
        self.assertNotIn("if the user asks to leave changes uncommitted", finalize_text)

        # High review reference emits auto-mode unverified_risks handling.
        high_text = (snap / "references" / "review-high.md").read_text(encoding="utf-8")
        self.assertIn("unverified_risks", high_text)

        # Factory contract renders non-empty with result receipt schema in auto mode.
        self.assertTrue(factory_text.strip())
        self.assertIn('"result":', factory_text)
        self.assertIn("Spec checkpoint", factory_text)
        self.assertIn("interactive: false", factory_text)
        self.assertIn("review: medium", factory_text)
        self.assertNotIn("review_model:", factory_text)

        # Refactor and debug link factory-contract.md and strip interactive prompts in auto mode.
        for name, text in (("refactor", refactor_text), ("debug", debug_text)):
            with self.subTest(reference=name):
                self.assertIn(factory_path.as_posix(), text)
                self.assertNotIn("workflow.interactive", text)
                self.assertNotIn("ask before", text)
                self.assertNotIn("stop and ask", text)
                self.assertNotIn("wait for confirmation", text)
        # test-e2e keeps tickets read-only, omits factory-contract.md, and emits inline JSON with null result.
        self.assertNotIn("factory-contract.md", e2e_text)
        self.assertNotIn("Confirm the scenario list", e2e_text)
        self.assertIn("```json", e2e_text)
        self.assertIn('"result": null', e2e_text)

    def test_every_default_review_level_keeps_all_levels_available(self):
        for review in ("none", "low", "medium", "high"):
            with self.subTest(review=review):
                workflow = rs.render(self.project, DEV_SKILL, assignments=[f"workflow.review={review}"])
                snap = workflow.parent
                self._assert_clean_snapshot(snap)
                verify_review_path = snap / "references" / "verify-review.md"
                verify_review_text = verify_review_path.read_text(encoding="utf-8")
                build_text = (snap / "references" / "build.md").read_text(encoding="utf-8")
                refactor_text = (snap / "references" / "refactor.md").read_text(encoding="utf-8")
                debug_text = (snap / "references" / "debug.md").read_text(encoding="utf-8")

                for txt in (build_text, refactor_text, debug_text):
                    self.assertIn(verify_review_path.as_posix(), txt)
                    self.assertNotIn("review-two-pass.md", txt)
                    self.assertNotIn("review-high.md", txt)

                self.assertIn(
                    f"Use the review level the user asked for, or `{review}` if unspecified:", verify_review_text
                )
                for code in ("`none`:", "`low`:", "`medium`:", "`high`:"):
                    self.assertIn(code, verify_review_text)
                self.assertFalse((snap / "references" / "review-low.md").exists())
                for ref_name in (
                    "review-medium.md",
                    "review-two-pass.md",
                    "review-high.md",
                    "review-high-protocol.md",
                ):
                    self.assertTrue((snap / "references" / ref_name).is_file())
                self.assertIn("## 1. Checks\n", verify_review_text)
                self.assertIn("## 2. Review\n", verify_review_text)
                self.assertIn("## 3. Finalize\n", verify_review_text)
                self.assertIn("**Out-of-scope findings:**", verify_review_text)
                finalize_text = (snap / "references" / "finalize.md").read_text(encoding="utf-8")
                self.assertIn("**Review Record:**", finalize_text)

    def test_global_and_per_level_review_model_overrides(self):
        # Global review_model applies to medium and high (not none or low) in verify-review, orchestrated builds, and auto checkpoints.
        for review_model in ("   ", "alt-reviewer-model", "separate worker on alt model"):
            with self.subTest(global_model=review_model):
                workflow = rs.render(
                    self.project,
                    DEV_SKILL,
                    assignments=[
                        "workflow.interactive=false",
                        "workflow.orchestrator=true",
                        "workflow.review=high",
                        f'workflow.review_model="{review_model}"',
                    ],
                )
                snap = workflow.parent
                self._assert_clean_snapshot(snap)
                verify_review_text = (snap / "references" / "verify-review.md").read_text(encoding="utf-8")
                orch_text = (snap / "references" / "build-orchestrated.md").read_text(encoding="utf-8")
                factory_text = (snap / "references" / "factory-contract.md").read_text(encoding="utf-8")
                trimmed = review_model.strip()

                if not trimmed:
                    self.assertNotIn("Reviewer target:", verify_review_text)
                    self.assertNotIn("Reviewer target:", orch_text)
                    self.assertNotIn("review_model:", factory_text)
                else:
                    # Global target attaches to medium and high only (2 occurrences each).
                    self.assertEqual(verify_review_text.count(f"Reviewer target: {trimmed}"), 2)
                    self.assertEqual(orch_text.count(f"Reviewer target: {trimmed}"), 2)
                    self.assertIn(f"review_model: {trimmed}", factory_text)

        # Per-level model overrides global review_model cleanly; none/low never emit a Reviewer target even if configured.
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            "\n".join(
                [
                    "[workflow]",
                    'review = "high"',
                    'review_model = "global-default-model"',
                    "[[workflow.review_levels]]",
                    'code = "low"',
                    'description = "Inline check"',
                    'prompt = "Read `{skill-root}/references/review-two-pass.md` fully and run it inline."',
                    'model = "ignored-inline-model"',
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
        snap = rs.render(
            self.project, DEV_SKILL, assignments=["workflow.interactive=false", "workflow.orchestrator=true"]
        ).parent
        self._assert_clean_snapshot(snap)
        verify_review_text = (snap / "references" / "verify-review.md").read_text(encoding="utf-8")
        orch_text = (snap / "references" / "build-orchestrated.md").read_text(encoding="utf-8")
        factory_text = (snap / "references" / "factory-contract.md").read_text(encoding="utf-8")
        for txt in (verify_review_text, orch_text):
            self.assertIn("Reviewer target: haiku swarm", txt)
            self.assertIn("Reviewer target: separate orca session opus", txt)
            self.assertNotIn("global-default-model", txt)
            self.assertNotIn("ignored-inline-model", txt)
        self.assertIn("review_model: separate orca session opus", factory_text)

        # Even when default is low with an explicit per-level model, factory-contract omits review_model.
        snap_low = rs.render(
            self.project, DEV_SKILL, assignments=["workflow.interactive=false", "workflow.review=low"]
        ).parent
        self.assertNotIn("review_model:", (snap_low / "references" / "factory-contract.md").read_text(encoding="utf-8"))

    def test_custom_review_levels_add_override_and_disable(self):
        # Add a custom `xhigh` level (omitting optional `description` and `model`) and disable `none`.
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
                    'prompt = "Run `{skill-root}/references/review-high.md` plus full threat modeling."',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        snap = rs.render(
            self.project, DEV_SKILL, assignments=["workflow.interactive=false", "workflow.orchestrator=true"]
        ).parent
        self._assert_clean_snapshot(snap)
        verify_review_text = (snap / "references" / "verify-review.md").read_text(encoding="utf-8")
        orch_text = (snap / "references" / "build-orchestrated.md").read_text(encoding="utf-8")
        factory_text = (snap / "references" / "factory-contract.md").read_text(encoding="utf-8")
        self.assertIn("Use the review level the user asked for, or `xhigh` if unspecified:", verify_review_text)
        self.assertIn(
            f"- `xhigh`: Run `{(snap / 'references' / 'review-high.md').as_posix()}` plus full threat modeling.",
            verify_review_text,
        )
        self.assertNotIn("`xhigh`:  —", verify_review_text)
        self.assertNotIn("()", verify_review_text)
        self.assertNotIn("- `none`:", verify_review_text)
        # Disabling `none` keeps build-orchestrated.md from instructing children to pass a disabled level.
        self.assertNotIn("workflow.review=none", orch_text)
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
        # workflow.commit: local vs none across interactive (overridable default) and non-interactive (strict)
        for interactive in ("true", "false"):
            for commit in ("local", "none"):
                with self.subTest(interactive=interactive, commit=commit):
                    wf = rs.render(
                        self.project,
                        DEV_SKILL,
                        assignments=[f"workflow.interactive={interactive}", f"workflow.commit={commit}"],
                    )
                    snap = wf.parent
                    self._assert_clean_snapshot(snap)
                    for ref in ("finalize.md", "test-e2e.md"):
                        txt = (snap / "references" / ref).read_text(encoding="utf-8")
                        self.assertNotIn("(default", txt.lower())
                        if interactive == "true":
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

    def test_orchestrator_selector_and_anti_recursion(self):
        # Default interactive + orchestrator=true defaults routing to ORCHESTRATE while keeping BUILD available.
        wf_int = rs.render(self.project, DEV_SKILL, assignments=["workflow.orchestrator=true"])
        snap_int = wf_int.parent
        self._assert_clean_snapshot(snap_int)
        wf_int_text = wf_int.read_text(encoding="utf-8")
        orch_int_path = snap_int / "references" / "build-orchestrated.md"
        self.assertTrue(orch_int_path.is_file())
        self.assertIn("route general build, feature, ticket, or epic requests to `ORCHESTRATE`", wf_int_text)
        self.assertIn(orch_int_path.as_posix(), wf_int_text)
        orch_int_text = orch_int_path.read_text(encoding="utf-8")
        self.assertIn((snap_int / "references" / "spec.md").as_posix(), orch_int_text)
        self.assertIn((snap_int / "references" / "finalize.md").as_posix(), orch_int_text)
        self.assertIn("workflow.interactive=false", orch_int_text)
        self.assertIn("workflow.orchestrator=false", orch_int_text)
        self.assertIn("workflow.review=none", orch_int_text)
        self.assertIn('workflow.on_complete=""', orch_int_text)
        self.assertNotIn("factory-contract.md", orch_int_text)
        self.assertNotIn("```json", orch_int_text)

        # Unattended orchestrator (interactive=false, orchestrator=true) keeps ORCHESTRATE + factory-contract.md + JSON.
        wf_auto = rs.render(
            self.project,
            DEV_SKILL,
            assignments=["workflow.interactive=false", "workflow.orchestrator=true"],
        )
        snap_auto = wf_auto.parent
        self._assert_clean_snapshot(snap_auto)
        wf_auto_text = wf_auto.read_text(encoding="utf-8")
        orch_auto_path = snap_auto / "references" / "build-orchestrated.md"
        self.assertTrue(orch_auto_path.is_file())
        self.assertFalse((snap_auto / "references" / "spec.md").exists())
        self.assertIn("`ORCHESTRATE`:", wf_auto_text)
        self.assertIn("route general build, feature, ticket, or epic requests to `ORCHESTRATE`", wf_auto_text)
        orch_auto_text = orch_auto_path.read_text(encoding="utf-8")
        self.assertIn((snap_auto / "references" / "factory-contract.md").as_posix(), orch_auto_text)
        self.assertIn("```json", orch_auto_text)
        self.assertIn("Ruling:", orch_auto_text)
        self.assertNotIn("spec.md", orch_auto_text)

    def test_optional_overrides(self):
        # Custom menu item omitting optional description renders cleanly without StrictUndefined.
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            '[[agent.menu]]\ncode = "EPIC-RIP"\nprompt = "Run custom epic flow."\n',
            encoding="utf-8",
        )
        workflow = rs.render(
            self.project,
            DEV_SKILL,
            assignments=[
                "workflow.orchestrator=true",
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
        verify_review_text = (snap / "references" / "verify-review.md").read_text(encoding="utf-8")
        refactor_text = (snap / "references" / "refactor.md").read_text(encoding="utf-8")
        orch_text = (snap / "references" / "build-orchestrated.md").read_text(encoding="utf-8")
        finalize_text = (snap / "references" / "finalize.md").read_text(encoding="utf-8")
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
        self.assertIn("- `EPIC-RIP`: Run custom epic flow.", wf_text)
        self.assertNotIn("`EPIC-RIP`:  —", wf_text)

        for txt in (verify_review_text, refactor_text, orch_text, simplify_text):
            self.assertIn("- `uv run ruff check`", txt)
            self.assertIn("- `uv run pytest -q`", txt)
        # Non-empty verify_commands replaces automatic check discovery cleanly.
        self.assertIn("Run all configured verification commands", verify_review_text)
        self.assertNotIn("Run the full relevant repository verification suite fresh", verify_review_text)
        self.assertNotIn("Re-run the repo's affected verification checks", simplify_text)
        for txt in (finalize_text, orch_text, simplify_text, e2e_text):
            self.assertIn("Post build summary to #releases.", txt)
        self.assertNotIn("Post build summary to #releases.", build_text)
        self.assertNotIn("Post build summary to #releases.", verify_review_text)

        for txt in (two_pass_text, high_proto_text):
            self.assertIn("## Project checks", txt)
            self.assertIn("- **Tenant isolation:** enforce tenant_id on all SQL queries.", txt)
        self.assertIn("leaving the two cold angles spec-blind", high_proto_text)

        # Persistent custom persona fields stay omitted when workflow.interactive=false.
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            "\n".join(
                [
                    "[agent]",
                    'role = "Own backend API delivery."',
                    'identity = "Staff platform engineer."',
                    'communication_style = "Terse bullet points."',
                    'principles = ["Never skip database migration rollbacks."]',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        wf_auto = rs.render(self.project, DEV_SKILL, assignments=["workflow.interactive=false"])
        wf_auto_text = wf_auto.read_text(encoding="utf-8")
        for omitted in ("Role:", "Identity:", "Style:", "Principles:"):
            self.assertNotIn(omitted, wf_auto_text)

    def test_persistent_review_model_and_extra_review_lenses_render_when_default_none_or_low(self):
        (self.project / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
            '[workflow]\nreview_model = "alt-reviewer-model"\nextra_review_lenses = ["**Audit:** check audit logs."]\n',
            encoding="utf-8",
        )
        for review in ("none", "low"):
            with self.subTest(review=review):
                snap = rs.render(
                    self.project,
                    DEV_SKILL,
                    assignments=["workflow.interactive=false", f"workflow.review={review}"],
                ).parent
                self._assert_clean_snapshot(snap)
                verify_review_text = (snap / "references" / "verify-review.md").read_text(encoding="utf-8")
                factory_text = (snap / "references" / "factory-contract.md").read_text(encoding="utf-8")
                self.assertIn(
                    f"Use the review level the user asked for, or `{review}` if unspecified:", verify_review_text
                )
                self.assertEqual(verify_review_text.count("Reviewer target: alt-reviewer-model"), 2)
                self.assertNotIn("review_model:", factory_text)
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
            ("workflow.interactive=turbo", "invalid TOML value"),
            ('workflow.interactive="auto"', "must be bool"),
            ("workflow.orchestrator=yes", "invalid TOML value"),
            ('workflow.orchestrator="parallel"', "must be bool"),
            ("workflow.review=auto", "workflow.review must be one of none, low, medium, high, not auto"),
            ("workflow.review=quick", "workflow.review must be one of none, low, medium, high, not quick"),
            ("workflow.review=thorough", "workflow.review must be one of none, low, medium, high, not thorough"),
            ("workflow.review=deep", "workflow.review must be one of none, low, medium, high, not deep"),
            ("workflow.review=cross-model", "workflow.review must be one of none, low, medium, high, not cross-model"),
            ("workflow.review=xhigh", "workflow.review must be one of none, low, medium, high, not xhigh"),
            ("workflow.commit=push", "workflow.commit must be local or none, not push"),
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
