"""Deterministic render tests for bmad-code-review across selectors and overrides."""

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
REVIEW_SKILL = REPO / "skills/method/bmad-code-review"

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
                str(REVIEW_SKILL),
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

    def test_default_interactive_medium_apply_render(self):
        workflow = rs.render(self.project, REVIEW_SKILL)
        snap = workflow.parent
        self._assert_clean_snapshot(snap)

        wf_text = workflow.read_text(encoding="utf-8")
        refs = snap / "references"
        expected_refs = (
            "mode-pr.md",
            "mode-change.md",
            "mode-audit.md",
            "review-medium.md",
            "review-two-pass.md",
            "review-high.md",
            "review-high-protocol.md",
            "verification-gap.md",
            "triage-route.md",
            "present-act.md",
        )
        for name in expected_refs:
            self.assertTrue((refs / name).is_file(), f"missing rendered reference {name}")

        # Obsolete pre-rewrite files stay gone.
        self.assertFalse((snap / "step-01-gather-context.md").exists())
        self.assertFalse((snap / "review-prompts").exists())
        self.assertFalse((refs / "claims-check.md").exists())
        self.assertFalse((refs / "deletion-check.md").exists())

        # workflow.md links compiled snapshot paths, defaults to medium, and omits empty blocks.
        self.assertIn("or `medium` if unspecified:", wf_text)
        for name in (
            "mode-pr.md",
            "mode-change.md",
            "mode-audit.md",
            "review-two-pass.md",
            "review-medium.md",
            "review-high.md",
            "triage-route.md",
            "present-act.md",
        ):
            self.assertIn((refs / name).as_posix(), wf_text)
            self.assertNotIn((REVIEW_SKILL / "references" / name).as_posix(), wf_text)
        stage_script = (REVIEW_SKILL / "scripts" / "stage_review.py").as_posix()
        for name in ("mode-pr.md", "mode-change.md", "mode-audit.md", "present-act.md"):
            self.assertIn(stage_script, (refs / name).read_text(encoding="utf-8"))
        for level_code in ("`low`:", "`medium`:", "`high`:"):
            self.assertIn(level_code, wf_text)
        for omitted in (
            "## No-code review",
            "## Before starting",
            "## Session facts",
            "## On activation",
            "Reviewer target:",
            "_None._",
        ):
            self.assertNotIn(omitted, wf_text)

        # Two-pass and high protocol omit empty Project checks.
        self.assertNotIn("## Project checks", (refs / "review-two-pass.md").read_text(encoding="utf-8"))
        self.assertNotIn("## Project checks", (refs / "review-high-protocol.md").read_text(encoding="utf-8"))

        # High review links the compiled verification-gap.md snapshot containing its core proof rules.
        high_text = (refs / "review-high.md").read_text(encoding="utf-8")
        self.assertIn((refs / "verification-gap.md").as_posix(), high_text)
        self.assertNotIn((REVIEW_SKILL / "references" / "verification-gap.md").as_posix(), high_text)
        vgap_text = (refs / "verification-gap.md").read_text(encoding="utf-8")
        for marker in (
            "**Changed surface:**",
            "**Impacted consumer or site:**",
            "**Existing test evidence:**",
            "**Missing verification:**",
            "**Demonstration:**",
            "**Consequence:**",
            "**Disposition:**",
            '"This line could be removed without a test failing"` is not a regression.',
            "Two-part `Missing-adoption gap` gate:",
        ):
            self.assertIn(marker, vgap_text)

        # Present step keeps exact BMad Enterprise summary headline and interactive apply flow.
        present_text = (refs / "present-act.md").read_text(encoding="utf-8")
        self.assertIn("> **Code review complete.**", present_text)
        self.assertIn("Verified Patch Pass", present_text)
        self.assertIn("How would you like to handle the `<P>` `patch` findings?", present_text)
        self.assertIn("Build the next ticket", present_text)
        self.assertNotIn("## On Complete", present_text)

    def test_legacy_review_aliases_normalize_via_cli_and_custom_file(self):
        cases = (
            ("quick", "medium"),
            ("thorough", "high"),
        )
        for legacy, expected in cases:
            with self.subTest(source="cli", legacy=legacy):
                workflow = rs.render(self.project, REVIEW_SKILL, assignments=[f"workflow.review={legacy}"])
                self._assert_clean_snapshot(workflow.parent)
                wf_text = workflow.read_text(encoding="utf-8")
                self.assertIn(f"or `{expected}` if unspecified:", wf_text)

            with self.subTest(source="custom-toml", legacy=legacy):
                custom = self.project / "_bmad" / "custom" / "bmad-code-review.toml"
                custom.write_text(f'[workflow]\nreview = "{legacy}"\n', encoding="utf-8")
                workflow = rs.render(self.project, REVIEW_SKILL)
                self._assert_clean_snapshot(workflow.parent)
                self.assertIn(f"or `{expected}` if unspecified:", workflow.read_text(encoding="utf-8"))
                custom.unlink()

    def test_full_selector_matrix_and_reviewer_target_routing(self):
        for interactive in ("true", "false"):
            for fixes in ("apply", "handoff"):
                for review in ("low", "medium", "high"):
                    for review_model in ("", "alt-reviewer"):
                        with self.subTest(
                            interactive=interactive,
                            fixes=fixes,
                            review=review,
                            review_model=review_model,
                        ):
                            assignments = [
                                f"workflow.interactive={interactive}",
                                f"workflow.fixes={fixes}",
                                f"workflow.review={review}",
                            ]
                            if review_model:
                                assignments.append(f"workflow.review_model={review_model}")
                            workflow = rs.render(self.project, REVIEW_SKILL, assignments=assignments)
                            snap = workflow.parent
                            self._assert_clean_snapshot(snap)
                            wf_text = workflow.read_text(encoding="utf-8")
                            triage_text = (snap / "references" / "triage-route.md").read_text(encoding="utf-8")
                            present_text = (snap / "references" / "present-act.md").read_text(encoding="utf-8")
                            self.assertIn("> **Code review complete.**", present_text)
                            if fixes == "handoff":
                                self.assertIn("## No-code review", wf_text)
                                self.assertNotIn("Verified Patch Pass", present_text)
                                self.assertIn("Nothing was executed during this no-code review", present_text)
                                self.assertIn(
                                    "When running `high`, run the single fresh gap sweep",
                                    triage_text,
                                )
                            else:
                                self.assertNotIn("## No-code review", wf_text)
                                self.assertIn("Verified Patch Pass", present_text)
                                if interactive == "true":
                                    self.assertIn(
                                        "route to `patch` or `decision-needed`",
                                        triage_text,
                                    )
                                else:
                                    self.assertIn(
                                        "zero `CONFIRMED` in-scope `patch` candidates exist",
                                        triage_text,
                                    )
                            if interactive == "false":
                                self.assertIn("Unattended mode:", wf_text)
                                self.assertIn(
                                    "No subagents available:",
                                    (snap / "references" / "review-high.md").read_text(encoding="utf-8"),
                                )
                                self.assertNotIn("## 4. Resolve `decision-needed` Findings", present_text)
                                self.assertNotIn("## 6. Next Steps", present_text)
                                if fixes == "handoff":
                                    self.assertIn("Then proceed to Section 4", present_text)
                                    self.assertNotIn("Then proceed to Section 5", present_text)
                                else:
                                    self.assertIn("Run cleanup, then stop.", present_text)
                                    self.assertNotIn("Then proceed to Section 5", present_text)
                                    self.assertNotIn("Then proceed to Section 6", present_text)
                            else:
                                self.assertIn("## 4. Resolve `decision-needed` Findings", present_text)
                                self.assertIn("## 6. Next Steps", present_text)
                                if fixes == "handoff":
                                    self.assertIn("Then proceed to Section 5", present_text)
                                    self.assertNotIn("Then proceed to Section 4", present_text)
                                else:
                                    self.assertIn("Then proceed to Section 6 (Next Steps).", present_text)
                                    self.assertNotIn("Then proceed to Section 5", present_text)

        # Per-level model overrides global review_model while inline `low` ignores both.
        custom = self.project / "_bmad" / "custom" / "bmad-code-review.toml"
        custom.write_text(
            "\n".join(
                [
                    "[workflow]",
                    'review_model = "global-model"',
                    "[[workflow.review_levels]]",
                    'code = "low"',
                    'description = "Inline check"',
                    'prompt = "Read `{skill-root}/references/review-two-pass.md` fully and run both passes inline."',
                    'model = "ignored-inline-model"',
                    "[[workflow.review_levels]]",
                    'code = "high"',
                    'description = "Deep review"',
                    'prompt = "Read `{skill-root}/references/review-high.md` fully and follow it."',
                    'model = "level-specific-model"',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        wf_text = rs.render(self.project, REVIEW_SKILL).read_text(encoding="utf-8")
        self.assertNotIn("ignored-inline-model", wf_text)
        self.assertIn("Reviewer target: global-model", wf_text)
        self.assertIn("Reviewer target: level-specific-model", wf_text)

    def test_extra_review_lenses_activation_on_complete_and_initiative_path(self):
        (self.project / "_bmad" / "custom" / "config.user.toml").write_text(
            '[core]\nactive_initiative = "initiative-checkout"\n',
            encoding="utf-8",
        )
        (self.project / "_bmad" / "custom" / "bmad-code-review.toml").write_text(
            "\n".join(
                [
                    "[workflow]",
                    'activation_steps_prepend = ["PREPEND-SENTINEL"]',
                    'persistent_facts = ["FACT-SENTINEL"]',
                    'activation_steps_append = ["APPEND-SENTINEL"]',
                    'extra_review_lenses = ["Check tenant isolation on every SQL query"]',
                    'on_complete = "ON-COMPLETE-SENTINEL"',
                    'fixes = "handoff"',
                    'handoff_format = "CUSTOM-HANDOFF-FORMAT"',
                    'handoff_delivery = "CUSTOM-HANDOFF-DELIVERY"',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        snap = rs.render(self.project, REVIEW_SKILL).parent
        self._assert_clean_snapshot(snap)
        wf_text = (snap / "workflow.md").read_text(encoding="utf-8")
        self.assertIn("PREPEND-SENTINEL", wf_text)
        self.assertIn("FACT-SENTINEL", wf_text)
        self.assertIn("APPEND-SENTINEL", wf_text)

        two_pass = (snap / "references" / "review-two-pass.md").read_text(encoding="utf-8")
        high_proto = (snap / "references" / "review-high-protocol.md").read_text(encoding="utf-8")
        self.assertIn("Check tenant isolation on every SQL query", two_pass)
        self.assertIn("Check tenant isolation on every SQL query", high_proto)

        expected_deferred = (
            self.project.resolve() / "_bmad-output" / "initiative-checkout" / "deferred-work.md"
        ).as_posix()
        present_text = (snap / "references" / "present-act.md").read_text(encoding="utf-8")
        self.assertIn(expected_deferred, present_text)
        self.assertIn("CUSTOM-HANDOFF-FORMAT", present_text)
        self.assertIn("CUSTOM-HANDOFF-DELIVERY", present_text)
        self.assertIn("ON-COMPLETE-SENTINEL", present_text)

    def test_custom_review_levels_override_disable_append_and_halt_guards(self):
        custom = self.project / "_bmad" / "custom" / "bmad-code-review.toml"
        custom.write_text(
            "\n".join(
                [
                    "[workflow]",
                    'review = "xhigh"',
                    "[[workflow.review_levels]]",
                    'code = "low"',
                    'prompt = ""',
                    "[[workflow.review_levels]]",
                    'code = "xhigh"',
                    'description = "Extra cross-model audit"',
                    'prompt = "Run external cross-model review."',
                    'model = "cross-model-target"',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        wf_text = rs.render(self.project, REVIEW_SKILL).read_text(encoding="utf-8")
        self.assertNotIn("- `low`:", wf_text)
        self.assertIn("or `xhigh` if unspecified:", wf_text)
        self.assertIn("Run external cross-model review.", wf_text)
        self.assertIn("Reviewer target: cross-model-target", wf_text)

        # Disabled level halts when selected directly.
        res_disabled = self._cli("--set", "workflow.review=low")
        self.assertIn("HALT:", res_disabled.stdout)
        self.assertIn("workflow.review must be one of", res_disabled.stdout)

        # All levels disabled halts.
        custom.write_text(
            "\n".join(
                [
                    "[workflow]",
                    "[[workflow.review_levels]]",
                    'code = "low"',
                    'prompt = ""',
                    "[[workflow.review_levels]]",
                    'code = "medium"',
                    'prompt = ""',
                    "[[workflow.review_levels]]",
                    'code = "high"',
                    'prompt = ""',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        res_none = self._cli()
        self.assertIn("keep at least one active review level", res_none.stdout)

        # Invalid fixes and non-boolean interactive halt.
        custom.unlink()
        res_fixes = self._cli("--set", "workflow.fixes=patch")
        self.assertIn("workflow.fixes must be apply or handoff", res_fixes.stdout)
        res_bool = self._cli("--set", 'workflow.interactive="yes"')
        self.assertIn("must be bool", res_bool.stdout)

    def test_medium_and_high_lenses_customization(self):
        custom = self.project / "_bmad" / "custom" / "bmad-code-review.toml"
        custom.write_text(
            "\n".join(
                [
                    "[workflow]",
                    "[[workflow.medium_lenses]]",
                    'id = "semgrep"',
                    'name = "Semgrep Static Scan"',
                    'when = "code files changed"',
                    'instruction = "Run semgrep on {diff_file} and report matches with location and rule id."',
                    "[[workflow.high_lenses]]",
                    'id = "verification-gap"',
                    'instruction = ""',
                    "[[workflow.high_lenses]]",
                    'id = "semgrep"',
                    'name = "Semgrep Static Scan"',
                    'when = "code files changed"',
                    'instruction = "Run semgrep on {diff_file} and report matches with location and rule id."',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        snap = rs.render(self.project, REVIEW_SKILL).parent
        self._assert_clean_snapshot(snap)
        medium_text = (snap / "references" / "review-medium.md").read_text(encoding="utf-8")
        high_text = (snap / "references" / "review-high.md").read_text(encoding="utf-8")

        self.assertIn("#### Adaptive Two-Pass Reviewer (`two-pass`)", medium_text)
        self.assertIn("#### Semgrep Static Scan (`semgrep`)", medium_text)
        self.assertIn("Run only when: code files changed", medium_text)

        self.assertNotIn("#### Verification Gap Reviewer (`verification-gap`)", high_text)
        for kept in (
            "#### Enclosing Flow & Edge Cases (`enclosing-flow`)",
            "#### Cross-File, Deletions & Claims (`cross-file-history`)",
            "#### Intent Alignment Auditor (`intent-alignment`)",
            "#### Standards, PR Threads & Contract (`standards-and-context`)",
            "#### Security & Concurrency (`security-concurrency`)",
            "#### Semgrep Static Scan (`semgrep`)",
        ):
            self.assertIn(kept, high_text)
        self.assertIn("Run only when: code files changed", high_text)

        # Disabling every high lens renders the empty-layer sentinel cleanly.
        custom.write_text(
            "\n".join(
                [
                    "[workflow]",
                    "[[workflow.high_lenses]]",
                    'id = "enclosing-flow"',
                    'instruction = ""',
                    "[[workflow.high_lenses]]",
                    'id = "cross-file-history"',
                    'instruction = ""',
                    "[[workflow.high_lenses]]",
                    'id = "verification-gap"',
                    'instruction = ""',
                    "[[workflow.high_lenses]]",
                    'id = "intent-alignment"',
                    'instruction = ""',
                    "[[workflow.high_lenses]]",
                    'id = "standards-and-context"',
                    'instruction = ""',
                    "[[workflow.high_lenses]]",
                    'id = "security-concurrency"',
                    'instruction = ""',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        snap_empty = rs.render(self.project, REVIEW_SKILL).parent
        self._assert_clean_snapshot(snap_empty)
        self.assertIn(
            "No active review layers", (snap_empty / "references" / "review-high.md").read_text(encoding="utf-8")
        )

    def test_fixes_aliases_verify_commands_focus_and_pr_options(self):
        # All handoff aliases normalize cleanly via both CLI and custom TOML.
        for alias in ("no-code", "read-only", "report", "report-only"):
            with self.subTest(source="cli", alias=alias):
                snap = rs.render(self.project, REVIEW_SKILL, assignments=[f"workflow.fixes={alias}"]).parent
                self._assert_clean_snapshot(snap)
                self.assertIn("## No-code review", (snap / "workflow.md").read_text(encoding="utf-8"))
                self.assertNotIn(
                    "Verified Patch Pass", (snap / "references" / "present-act.md").read_text(encoding="utf-8")
                )

            with self.subTest(source="custom-toml", alias=alias):
                custom = self.project / "_bmad" / "custom" / "bmad-code-review.toml"
                custom.write_text(
                    f'[workflow]\nfixes = "{alias}"\nverify_commands = ["uv run pytest -q"]\n',
                    encoding="utf-8",
                )
                snap = rs.render(self.project, REVIEW_SKILL).parent
                self._assert_clean_snapshot(snap)
                self.assertIn("## No-code review", (snap / "workflow.md").read_text(encoding="utf-8"))
                present = (snap / "references" / "present-act.md").read_text(encoding="utf-8")
                self.assertNotIn("Verified Patch Pass", present)
                self.assertNotIn("uv run pytest -q", present)
                custom.unlink()

        # verify_commands renders under Verified Patch Pass when applying fixes.
        custom = self.project / "_bmad" / "custom" / "bmad-code-review.toml"
        custom.write_text('[workflow]\nverify_commands = ["uv run pytest -q"]\n', encoding="utf-8")
        snap = rs.render(self.project, REVIEW_SKILL).parent
        self._assert_clean_snapshot(snap)
        present = (snap / "references" / "present-act.md").read_text(encoding="utf-8")
        self.assertIn("uv run pytest -q", present)
        self.assertIn("gh pr review", present)
        self.assertIn("leave applied edits uncommitted", present.lower())
        wf_text = (snap / "workflow.md").read_text(encoding="utf-8")
        self.assertIn("{focus_directive}", wf_text)
        self.assertIn("{prior_review_file}", (snap / "references" / "mode-change.md").read_text(encoding="utf-8"))
        self.assertIn("{focus_directive}", (snap / "references" / "review-medium.md").read_text(encoding="utf-8"))
        self.assertIn("{focus_directive}", (snap / "references" / "review-high.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
