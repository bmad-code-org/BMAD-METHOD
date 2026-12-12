#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Unit tests for the Method ticket-tree hook plugin (`skills/method/bmod-method/scripts/hooks/hook_checks_method.py`)."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
PLUGIN_PATH = REPO_ROOT / "skills" / "method" / "bmod-method" / "scripts" / "hooks" / "hook_checks_method.py"
CORE_HOOKS_DIR = REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts" / "hooks"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


method_hook = _load("hook_checks_method_test_mod", PLUGIN_PATH)
core_engine = _load("core_hooks_engine_for_method_test", CORE_HOOKS_DIR / "engine.py")


class MethodHookChecksTest(unittest.TestCase):
    def setUp(self) -> None:
        clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        patcher = mock.patch.dict(os.environ, clean_env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _default_cfg(self, profile: str = "standard") -> dict:
        return {"profile": profile}

    def test_fleshed_story_valid_built_plan_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tdir = root / "_bmad-output" / "epic-auth" / "tickets"
            tdir.mkdir(parents=True)
            (tdir / "tickets.toml").write_text(
                '[[entry]]\nid = 1\ntitle = "Add token refresh"\ntype = "story"\n'
                'covers = ["E01-REQ-01", "E01-REQ-02"]\ninvariants = ["INV-1"]\n',
                encoding="utf-8",
                newline="\n",
            )
            (tdir / "story-token-refresh.md").write_text(
                "---\nid: 1\ntitle: Add token refresh\n---\n\n"
                "## Requirements\n- E01-REQ-01: refresh tokens rotate on use.\n"
                "- E01-REQ-02: revoked tokens fail closed.\n- INV-1: no plaintext secret logs.\n",
                encoding="utf-8",
                newline="\n",
            )
            plan = tdir / "story-token-refresh-plan.md"
            plan.write_text(
                "---\n"
                'title: "Add token refresh"\n'
                'ticket: "1"\n'
                "status: built\n"
                'baseline_revision: "0123456789abcdef0123456789abcdef01234567"\n'
                "context: []\n"
                "---\n\n"
                "## Intent & Invariants\nTraces E01-REQ-01, E01-REQ-02, INV-1.\n\n"
                "## Verification & AC Proof\n"
                "| ID | Implementation | Executed Test | Observed Result |\n"
                "| --- | --- | --- | --- |\n"
                "| E01-REQ-01 | src/auth.py:42 | pytest tests/test_auth.py::test_rotate | 1 passed |\n"
                "| E01-REQ-02 | src/auth.py:67 | pytest tests/test_auth.py::test_revoked | 1 passed |\n"
                "| INV-1 | src/auth.py:88 | pytest tests/test_auth.py::test_no_secret_log | 1 passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-auth/tickets/story-token-refresh-plan.md", "src/auth.py"],
                    "plan_only": False,
                },
            )
            self.assertEqual(res["failures"], [])
            self.assertFalse(res["skip_code_checks"])

    def test_blocks_range_shorthand_placeholders_stale_status_done_and_missing_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tdir = root / "_bmad-output" / "epic-auth" / "tickets"
            tdir.mkdir(parents=True)
            (tdir / "tickets.toml").write_text(
                '[[entry]]\nid = 2\ntitle = "Audit trail"\ntype = "story"\n'
                'covers = ["E01-REQ-01", "E01-REQ-02", "E01-REQ-03"]\n',
                encoding="utf-8",
                newline="\n",
            )
            plan = tdir / "story-audit-plan.md"
            plan.write_text(
                "---\n"
                'title: "Audit trail"\n'
                'ticket: "2"\n'
                "status: done\n"
                'baseline_revision: ""\n'
                "---\n\n"
                "## Intent & Invariants\nCovers E01-REQ-01..03.\n\n"
                "## Verification & AC Proof\n"
                "| E01-REQ-01 | src/a.py:1 | TBD | pending |\n"
                "- [ ] E01-REQ-02 verified later\n",
                encoding="utf-8",
                newline="\n",
            )
            res = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-auth/tickets/story-audit-plan.md"],
                    "plan_only": False,
                },
            )
            joined = "\n".join(res["failures"])
            self.assertIn("status: done", joined)
            self.assertIn("baseline_revision", joined)
            self.assertIn("range shorthand", joined)
            self.assertIn("E01-REQ-01..03", joined)
            self.assertIn("missing verbatim ID", joined)
            self.assertIn("E01-REQ-03", joined)
            self.assertIn("placeholder/unchecked", joined)

    def test_unfleshed_tickets_toml_entry_without_story_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tdir = root / "_bmad-output" / "epic-billing" / "tickets"
            tdir.mkdir(parents=True)
            # Notice: NO story-*.md file on disk! Pure unfleshed [[entry]] in tickets.toml!
            (tdir / "tickets.toml").write_text(
                '[[entry]]\nid = 5\ntitle = "Invoice rounding"\ntype = "story"\n'
                'covers = ["REQ-10", "REQ-11"]\nokrs = ["OKR-2"]\n',
                encoding="utf-8",
                newline="\n",
            )
            plan = tdir / "story-invoice-rounding-plan.md"
            plan.write_text(
                "---\n"
                'title: "Invoice rounding"\n'
                'ticket: "5"\n'
                "status: built\n"
                'baseline_revision: "abcdef1"\n'
                "---\n\n"
                "## Verification & AC Proof\n"
                "| REQ-10 | src/billing.py:12 | pytest tests/test_billing.py::test_round | passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_missing = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": [
                        "_bmad-output/epic-billing/tickets/story-invoice-rounding-plan.md",
                        "src/billing.py",
                    ],
                    "plan_only": False,
                },
            )
            joined = "\n".join(res_missing["failures"])
            self.assertIn("REQ-11", joined)
            self.assertIn("OKR-2", joined)

            # Complete all unfleshed entry IDs verbatim -> passes cleanly!
            plan.write_text(
                plan.read_text(encoding="utf-8")
                + "| REQ-11 | src/billing.py:30 | pytest tests/test_billing.py::test_currency | passed |\n"
                + "| OKR-2 | src/billing.py:45 | pytest tests/test_billing.py::test_metric | passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_ok = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": [
                        "_bmad-output/epic-billing/tickets/story-invoice-rounding-plan.md",
                        "src/billing.py",
                    ],
                    "plan_only": False,
                },
            )
            self.assertEqual(res_ok["failures"], [])

    def test_blocked_status_requires_reason_and_skips_code_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tdir = root / "_bmad-output" / "epic-x" / "tickets"
            tdir.mkdir(parents=True)
            plan = tdir / "story-x-plan.md"

            # Blocked without blocked_reason -> fails.
            plan.write_text(
                '---\ntitle: "X"\nstatus: blocked\nbaseline_revision: "NO_VCS"\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            res_bad = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-x/tickets/story-x-plan.md"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("blocked_reason" in f for f in res_bad["failures"]))

            # Blocked WITH blocked_reason -> passes and sets skip_code_checks=True!
            plan.write_text(
                '---\ntitle: "X"\nstatus: blocked\nblocked_reason: "Awaiting external API schema"\nbaseline_revision: "NO_VCS"\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            res_ok = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-x/tickets/story-x-plan.md"],
                    "plan_only": False,
                },
            )
            self.assertEqual(res_ok["failures"], [])
            self.assertTrue(res_ok["skip_code_checks"])

    def test_cleanly_skips_standalone_light_edits_and_interactive_plan_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Standalone LIGHT bugfix with zero ticket or plan files -> empty result!
            res_light = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["src/utils.py", "tests/test_utils.py"],
                    "plan_only": False,
                },
            )
            self.assertEqual(res_light, {})

            # Interactive Plan Gate (`status: ready-for-dev`, `plan_only=True`) -> clean pause!
            pdir = root / "_bmad-output" / "epic-y" / "tickets"
            pdir.mkdir(parents=True)
            (pdir / "story-y-plan.md").write_text(
                '---\ntitle: "Y"\nstatus: ready-for-dev\nbaseline_revision: "abcdef1"\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            res_plan = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-y/tickets/story-y-plan.md"],
                    "plan_only": True,
                },
            )
            self.assertEqual(res_plan["failures"], [])
            self.assertTrue(res_plan["skip_code_checks"])

    def test_compaction_capsule_and_dynamic_core_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Install plugin into consumer `_bmad/method/scripts/hooks/` alongside `frontmatter.py`.
            mod_scripts = root / "_bmad" / "method" / "scripts"
            (mod_scripts / "hooks").mkdir(parents=True)
            (mod_scripts / "frontmatter.py").write_bytes(
                (REPO_ROOT / "skills" / "method" / "bmod-method" / "scripts" / "frontmatter.py").read_bytes()
            )
            (mod_scripts / "hooks" / "hook_checks_method.py").write_bytes(PLUGIN_PATH.read_bytes())

            plugins = core_engine.discover_plugins(root)
            self.assertEqual(len(plugins), 1)
            self.assertEqual(getattr(plugins[0], "PLUGIN_NAME", ""), "method")

            pdir = root / "_bmad-output" / "epic-c" / "tickets"
            pdir.mkdir(parents=True)
            (pdir / "story-c-plan.md").write_text(
                '---\ntitle: "C"\nticket: "1"\nstatus: in-progress\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1, AC-2.\n",
                encoding="utf-8",
                newline="\n",
            )
            compact_res = core_engine.invoke_plugins(
                plugins,
                "on_pre_compact",
                SimpleNamespace(source="auto"),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "session_edits": ["_bmad-output/epic-c/tickets/story-c-plan.md"],
                },
            )
            self.assertTrue(compact_res["context"])
            capsule = compact_res["context"][0]
            self.assertIn("story-c-plan.md", capsule)
            self.assertIn("AC-1, AC-2", capsule)

    def test_end_to_end_engine_session_start_pre_compact_and_stop(self):
        core_adapter = _load("core_hooks_adapter_for_method_test", CORE_HOOKS_DIR / "adapter.py")
        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for cmd in (
                ["git", "init", "-q", "-b", "feat/e2e"],
                ["git", "config", "user.email", "test@example.com"],
                ["git", "config", "user.name", "Test"],
                ["git", "config", "commit.gpgsign", "false"],
            ):
                subprocess.run(cmd, cwd=root, env=git_env, check=True, capture_output=True)
            (root / "README.md").write_text("# demo\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "."], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "chore: init"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )

            mod_scripts = root / "_bmad" / "method" / "scripts"
            (mod_scripts / "hooks").mkdir(parents=True)
            (mod_scripts / "frontmatter.py").write_bytes(
                (REPO_ROOT / "skills" / "method" / "bmod-method" / "scripts" / "frontmatter.py").read_bytes()
            )
            (mod_scripts / "hooks" / "hook_checks_method.py").write_bytes(PLUGIN_PATH.read_bytes())
            plugins = core_engine.discover_plugins(root)
            cfg = {"profile": "standard", "stop": {"max_loops": 2, "plan_only_behavior": "skip"}}

            # SessionStart sets baseline.
            ev_start = core_adapter.parse_event("claude", "session_start", {"session_id": "e2e", "cwd": str(root)})
            self.assertEqual(core_engine.run_session_start(ev_start, root, cfg, plugins).action, "allow")

            # Create an in-progress plan + code edit; PreCompact emits capsule without PostToolUse!
            pdir = root / "_bmad-output" / "epic-e2e" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-e2e-plan.md"
            plan.write_text(
                '---\ntitle: "E2E"\nticket: "1"\nstatus: in-progress\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n",
                encoding="utf-8",
                newline="\n",
            )
            (root / "app.py").write_text("x = 1\n", encoding="utf-8", newline="\n")

            ev_compact = core_adapter.parse_event("claude", "pre_compact", {"session_id": "e2e", "cwd": str(root)})
            res_compact = core_engine.run_pre_compact(ev_compact, root, cfg, plugins)
            self.assertEqual(res_compact.action, "advise")
            self.assertIn("story-e2e-plan.md", res_compact.plain_stdout)
            self.assertIn("AC-1", res_compact.plain_stdout)

            # Stop blocks while status is still `in-progress`.
            ev_stop = core_adapter.parse_event("claude", "stop", {"session_id": "e2e", "cwd": str(root)})
            res_block = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_block.action, "block")
            self.assertIn("in-progress", res_block.reason)

            # Complete AC proof and mark status: built -> Stop allows cleanly!
            plan.write_text(
                '---\ntitle: "E2E"\nticket: "1"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n\n"
                "## Verification & AC Proof\n"
                "| AC-1 | app.py:1 | pytest tests/test_app.py::test_ac1 | 1 passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_pass = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_pass.action, "allow")


if __name__ == "__main__":
    unittest.main()
