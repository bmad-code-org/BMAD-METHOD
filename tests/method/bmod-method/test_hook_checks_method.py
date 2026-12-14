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


def _isolated_git_env(xdg_dir: Path | None = None) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "BMAD_HOOKS_", "BMAD_SUBAGENT_"))
        and k not in ("CURSOR_PROJECT_DIR", "CURSOR_VERSION", "XDG_CONFIG_HOME")
    }
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    if xdg_dir is not None:
        env["XDG_CONFIG_HOME"] = str(xdg_dir)
    return env


class MethodHookChecksTest(unittest.TestCase):
    def setUp(self) -> None:
        clean_env = _isolated_git_env()
        patcher = mock.patch.dict(os.environ, clean_env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        method_hook._FRONTMATTER_CACHE.clear()
        method_hook._UV_YAML_UNAVAILABLE = False

    def _default_cfg(self, profile: str = "block") -> dict:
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
            self.assertNotIn("skip_code_checks", res)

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

            # Blocked WITH blocked_reason -> passes cleanly (skips AC proof checks) without dead skip_code_checks key!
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
            self.assertNotIn("skip_code_checks", res_ok)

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
            self.assertNotIn("skip_code_checks", res_plan)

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
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            root.mkdir()
            xdg = base / "xdg"
            xdg.mkdir()
            git_env = _isolated_git_env(xdg)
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
            cfg = {"profile": "block", "max_loops": 2}

            # SessionStart sets baseline.
            ev_start = core_adapter.parse_event("claude", "session_start", {"session_id": "e2e", "cwd": str(root)})
            self.assertEqual(core_engine.run_session_start(ev_start, root, cfg, plugins).action, "allow")

            # Create an in-progress plan + code edit; PreCompact emits capsule without PostToolUse!
            pdir = root / "_bmad-output" / "epic-e2e" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-e2e-plan.md"
            plan.write_text(
                '---\ntitle: "E2E"\nticket: "1"\nstatus: in-progress\nmode: auto\nbaseline_revision: "abcdef1"\n---\n'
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

            # Complete AC proof, review record, and mark status: built -> Stop allows cleanly!
            plan.write_text(
                '---\ntitle: "E2E"\nticket: "1"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n\n"
                "## Verification & AC Proof\n"
                "| AC-1 | app.py:1 | pytest tests/test_app.py::test_ac1 | 1 passed |\n\n"
                "## Review\nMode: quick | Verdict: clean\n",
                encoding="utf-8",
                newline="\n",
            )
            res_pass = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_pass.action, "allow")

    def _init_git_repo_with_plugin(self, root: Path, *, xdg_dir: Path | None = None):
        core_adapter = _load("core_hooks_adapter_for_method_test", CORE_HOOKS_DIR / "adapter.py")
        git_env = _isolated_git_env(xdg_dir)
        for cmd in (
            ["git", "init", "-q", "-b", "feat/test"],
            ["git", "config", "user.email", "test@example.com"],
            ["git", "config", "user.name", "Test"],
            ["git", "config", "commit.gpgsign", "false"],
        ):
            subprocess.run(cmd, cwd=root, env=git_env, check=True, capture_output=True)
        (root / "README.md").write_text("# demo\n", encoding="utf-8", newline="\n")
        mod_scripts = root / "_bmad" / "method" / "scripts"
        (mod_scripts / "hooks").mkdir(parents=True)
        (mod_scripts / "frontmatter.py").write_bytes(
            (REPO_ROOT / "skills" / "method" / "bmod-method" / "scripts" / "frontmatter.py").read_bytes()
        )
        (mod_scripts / "hooks" / "hook_checks_method.py").write_bytes(PLUGIN_PATH.read_bytes())
        subprocess.run(["git", "add", "."], cwd=root, env=git_env, check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-q", "--no-verify", "-m", "chore: init"],
            cwd=root,
            env=git_env,
            check=True,
            capture_output=True,
        )
        plugins = core_engine.discover_plugins(root)
        return core_adapter, git_env, plugins

    def test_verification_plan_does_not_shadow_verification_and_ac_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tdir = root / "_bmad-output" / "epic-auth" / "tickets"
            tdir.mkdir(parents=True)
            (tdir / "tickets.toml").write_text(
                '[[entry]]\nid = 1\ntitle = "Canonical build plan"\ntype = "story"\n'
                'covers = ["E01-REQ-01"]\ninvariants = ["INV-1"]\n',
                encoding="utf-8",
                newline="\n",
            )
            plan = tdir / "story-canonical-plan.md"
            plan.write_text(
                "---\n"
                'title: "Canonical build plan"\n'
                'ticket: "1"\n'
                "status: built\n"
                'baseline_revision: "0123456789abcdef0123456789abcdef01234567"\n'
                "context: []\n"
                "---\n\n"
                "## Intent & Invariants\nTraces E01-REQ-01, INV-1.\n\n"
                "## Design & Files\n- src/auth.py\n\n"
                "## Acceptance Criteria\n- E01-REQ-01: rotates tokens.\n\n"
                "## Verification Plan\n- Run `pytest tests/test_auth.py` and `ruff check`.\n\n"
                "## Verification & AC Proof\n"
                "| ID | Implementation | Executed Test | Observed Result |\n"
                "| --- | --- | --- | --- |\n"
                "| E01-REQ-01 | src/auth.py:12 | pytest tests/test_auth.py::test_rotate | 1 passed |\n"
                "| INV-1 | src/auth.py:30 | pytest tests/test_auth.py::test_inv1 | 1 passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-auth/tickets/story-canonical-plan.md", "src/auth.py"],
                    "plan_only": False,
                },
            )
            self.assertEqual(res["failures"], [])

            # A plan containing ONLY `## Verification Plan` (no proof section) must STILL fail!
            plan.write_text(
                "---\n"
                'title: "Canonical build plan"\n'
                'ticket: "1"\n'
                "status: built\n"
                'baseline_revision: "0123456789abcdef0123456789abcdef01234567"\n'
                "---\n\n"
                "## Intent & Invariants\nTraces E01-REQ-01, INV-1.\n\n"
                "## Verification Plan\n- Run pytest for E01-REQ-01 and INV-1.\n",
                encoding="utf-8",
                newline="\n",
            )
            res_missing = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-auth/tickets/story-canonical-plan.md", "src/auth.py"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("missing `## Verification & AC Proof`" in f for f in res_missing["failures"]))

    def test_post_commit_stop_and_gitignored_bmad_output_plans_are_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            root.mkdir()
            xdg = base / "xdg"
            xdg.mkdir()
            core_adapter, git_env, plugins = self._init_git_repo_with_plugin(root, xdg_dir=xdg)
            cfg = {"profile": "block", "max_loops": 2}

            # 1. Tracked plan + code committed locally -> porcelain empty, Stop STILL blocks broken plan!
            ev_start = core_adapter.parse_event(
                "claude", "session_start", {"session_id": "post-commit", "cwd": str(root), "source": "startup"}
            )
            core_engine.run_session_start(ev_start, root, cfg, plugins)

            pdir = root / "_bmad-output" / "epic-1" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-1-plan.md"
            plan.write_text(
                '---\ntitle: "S1"\nticket: ""\nstatus: in-progress\nmode: auto\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n",
                encoding="utf-8",
                newline="\n",
            )
            (root / "src.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "."], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "feat: wip"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )
            # Assert plan is actually tracked in git (not silently ignored by host global gitignore, CR-67).
            tracked = subprocess.run(
                ["git", "ls-files", "--error-unmatch", "_bmad-output/epic-1/tickets/story-1-plan.md"],
                cwd=root,
                env=git_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(tracked.returncode, 0, tracked.stderr)
            self.assertEqual(core_engine.git_porcelain_z(root)[0], "")

            ev_stop = core_adapter.parse_event("claude", "stop", {"session_id": "post-commit", "cwd": str(root)})
            res_block = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_block.action, "block")
            self.assertIn("in-progress", res_block.reason)

            # Fix plan and commit -> Stop passes!
            plan.write_text(
                '---\ntitle: "S1"\nticket: ""\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n\n"
                "## Verification & AC Proof\n"
                "| AC-1 | src.py:1 | pytest tests/test_src.py::test_x | 1 passed |\n\n"
                "## Review\nMode: quick | Verdict: clean\n",
                encoding="utf-8",
                newline="\n",
            )
            subprocess.run(["git", "add", "."], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "docs: complete plan"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )
            res_pass = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_pass.action, "allow")

        # 2. Gitignored `_bmad-output/` plans modified after session start are caught via mtime fallback!
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            core_adapter, git_env, plugins = self._init_git_repo_with_plugin(root)
            (root / ".gitignore").write_text("_bmad-output/\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", ".gitignore"], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "chore: ignore output"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )

            # Pre-existing old gitignored plan with older mtime must NOT trigger false blocks.
            old_dir = root / "_bmad-output" / "epic-old" / "tickets"
            old_dir.mkdir(parents=True)
            old_plan = old_dir / "story-old-plan.md"
            old_plan.write_text(
                '---\ntitle: "Old"\nstatus: in-progress\nbaseline_revision: ""\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            old_ts = old_plan.stat().st_mtime - 120
            os.utime(old_plan, (old_ts, old_ts))

            cfg = {"profile": "block", "max_loops": 2}
            ev_start = core_adapter.parse_event(
                "claude", "session_start", {"session_id": "ignored-s", "cwd": str(root), "source": "startup"}
            )
            core_engine.run_session_start(ev_start, root, cfg, plugins)

            # Write new gitignored plan + commit code locally (git status clean, plan invisible to git!).
            new_dir = root / "_bmad-output" / "epic-new" / "tickets"
            new_dir.mkdir(parents=True)
            new_plan = new_dir / "story-new-plan.md"
            new_plan.write_text(
                '---\ntitle: "New"\nstatus: in-progress\nmode: auto\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-9.\n",
                encoding="utf-8",
                newline="\n",
            )
            (root / "feature.py").write_text("ok = True\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "feature.py"], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "feat: add feature"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )
            self.assertEqual(core_engine.git_porcelain_z(root)[0], "")

            ev_stop = core_adapter.parse_event("claude", "stop", {"session_id": "ignored-s", "cwd": str(root)})
            res_block = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_block.action, "block")
            self.assertIn("story-new-plan.md", res_block.reason)
            self.assertNotIn("story-old-plan.md", res_block.reason)

            # Fix ONLY the gitignored plan (no git change) -> tree_hash changes, Stop re-checks and allows!
            new_plan.write_text(
                '---\ntitle: "New"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-9.\n\n"
                "## Verification & AC Proof\n"
                "| AC-9 | feature.py:1 | pytest tests/test_feature.py::test_ok | 1 passed |\n\n"
                "## Review\nMode: quick | Verdict: clean\n",
                encoding="utf-8",
                newline="\n",
            )
            res_ok = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_ok.action, "allow")
            self.assertNotEqual(res_ok.check_id, "unchanged-tree-bypass")

    def test_compaction_keeps_pre_compaction_dirty_plan_in_stop_scope_and_recovers_capsule(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            core_adapter, _git_env, plugins = self._init_git_repo_with_plugin(root)
            cfg = {"profile": "block", "max_loops": 2}

            ev_start = core_adapter.parse_event(
                "claude", "session_start", {"session_id": "compact-e2e", "cwd": str(root), "source": "startup"}
            )
            core_engine.run_session_start(ev_start, root, cfg, plugins)

            pdir = root / "_bmad-output" / "epic-comp" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-comp-plan.md"
            plan.write_text(
                '---\ntitle: "Comp"\nstatus: in-progress\nmode: auto\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-7.\n",
                encoding="utf-8",
                newline="\n",
            )

            # Compaction SessionStart must preserve baseline AND recover the active plan capsule without active_initiative.
            ev_compact = core_adapter.parse_event(
                "claude", "session_start", {"session_id": "compact-e2e", "cwd": str(root), "source": "compact"}
            )
            res_compact = core_engine.run_session_start(ev_compact, root, cfg, plugins)
            self.assertEqual(res_compact.action, "advise")
            self.assertIn("story-comp-plan.md", res_compact.additional_context)
            self.assertIn("AC-7", res_compact.additional_context)

            # Later edit another file without touching the plan again -> Stop MUST still block on stale plan!
            (root / "later.py").write_text("v = 2\n", encoding="utf-8", newline="\n")
            ev_stop = core_adapter.parse_event("claude", "stop", {"session_id": "compact-e2e", "cwd": str(root)})
            res_stop = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_stop.action, "block")
            self.assertIn("story-comp-plan.md", res_stop.reason)

    def test_plan_only_allows_sofia_po_and_code_review_while_blocking_code_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            core_adapter, _git_env, plugins = self._init_git_repo_with_plugin(root)
            cfg = {"profile": "block", "max_loops": 2}

            # 1. Sofia marking `done` and `dropped` (touching plan + tickets.toml, zero code edits).
            tdir = root / "_bmad-output" / "epic-po" / "tickets"
            tdir.mkdir(parents=True)
            (tdir / "tickets.toml").write_text(
                '[[entry]]\nid = 1\ntitle = "Done story"\ntype = "story"\ncovers = ["E01-REQ-01"]\n'
                '[[entry]]\nid = 2\ntitle = "Dropped story"\ntype = "story"\ncovers = ["E01-REQ-02"]\n',
                encoding="utf-8",
                newline="\n",
            )
            done_plan = tdir / "story-done-plan.md"
            done_plan.write_text(
                '---\ntitle: "Done story"\nticket: "1"\nstatus: done\nbaseline_revision: "abcdef1"\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            dropped_plan = tdir / "story-dropped-plan.md"
            dropped_plan.write_text(
                '---\nticket: "2"\nstatus: dropped\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            res_po_done = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": [
                        "_bmad-output/epic-po/tickets/story-done-plan.md",
                        "_bmad-output/epic-po/tickets/story-dropped-plan.md",
                        "_bmad-output/epic-po/tickets/tickets.toml",
                    ],
                    "plan_only": True,
                },
            )
            self.assertEqual(res_po_done["failures"], [])

            # 2. Sofia creating a `draft` backlog story (both explicit `status: draft` and omitted `status:`).
            bdir = root / "_bmad-output" / "backlog"
            bdir.mkdir(parents=True)
            (bdir / "story-draft.md").write_text(
                '---\nid: 10\ntitle: "Draft"\nstatus: draft\n---\n## Requirements\n- E01-REQ-05: draft.\n',
                encoding="utf-8",
                newline="\n",
            )
            (bdir / "story-nostatus.md").write_text(
                '---\nid: 11\ntitle: "No status yet"\n---\n## Requirements\n- E01-REQ-06: pulled.\n',
                encoding="utf-8",
                newline="\n",
            )
            res_draft = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": [
                        "_bmad-output/backlog/story-draft.md",
                        "_bmad-output/backlog/story-nostatus.md",
                    ],
                    "plan_only": True,
                },
            )
            self.assertEqual(res_draft["failures"], [])

            # 3. `bmad-code-review` appending `## Code Review` to a legacy `built` plan without AC proof.
            rev_plan = tdir / "story-legacy-plan.md"
            rev_plan.write_text(
                '---\ntitle: "Legacy"\nticket: "1"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces E01-REQ-01.\n\n"
                "## Code Review\n- Reviewed diff; no blocking findings.\n",
                encoding="utf-8",
                newline="\n",
            )
            res_review = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-po/tickets/story-legacy-plan.md"],
                    "plan_only": True,
                },
            )
            self.assertEqual(res_review["failures"], [])

            # 4. Interactive Plan Gate with `tickets.toml` touched, verified end-to-end through `engine.run_stop_gate`.
            ev_start = core_adapter.parse_event(
                "claude", "session_start", {"session_id": "plan-gate", "cwd": str(root), "source": "startup"}
            )
            core_engine.run_session_start(ev_start, root, cfg, plugins)
            (tdir / "tickets.toml").write_text(
                '[[entry]]\nid = 3\ntitle = "Planned"\ntype = "story"\ncovers = ["E01-REQ-03"]\n',
                encoding="utf-8",
                newline="\n",
            )
            (tdir / "story-planned-plan.md").write_text(
                '---\ntitle: "Planned"\nticket: "3"\nstatus: ready-for-dev\nbaseline_revision: "abcdef1"\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            ev_stop = core_adapter.parse_event("claude", "stop", {"session_id": "plan-gate", "cwd": str(root)})
            res_gate = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_gate.action, "allow")

            # 5. Contrast: when source code WAS edited (`plan_only=False`), invalid/incomplete builds STILL block!
            res_dev_done = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-po/tickets/story-done-plan.md", "src/app.py"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("status: done" in f for f in res_dev_done["failures"]))

            res_dev_rev = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-po/tickets/story-legacy-plan.md", "src/app.py"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("missing `## Verification & AC Proof`" in f for f in res_dev_rev["failures"]))

    def test_standalone_plan_prefix_files_are_recognized_everywhere(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_dir = root / "_bmad-output" / "init-alpha"
            init_dir.mkdir(parents=True)
            (root / "_bmad" / "custom").mkdir(parents=True)
            (root / "_bmad" / "custom" / "config.user.toml").write_text(
                '[core]\nactive_initiative = "init-alpha"\n', encoding="utf-8", newline="\n"
            )

            plan = init_dir / "plan-auth-refactor.md"
            plan.write_text(
                '---\ntitle: "Auth refactor"\nticket: ""\nstatus: in-progress\nmode: auto\n'
                'baseline_revision: ""\ncontext: ["src/auth.py"]\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n",
                encoding="utf-8",
                newline="\n",
            )

            # Direct scoped path check enforces plan invariants and status on `plan-*.md`.
            res_direct = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/init-alpha/plan-auth-refactor.md", "src/auth.py"],
                    "plan_only": False,
                },
            )
            joined = "\n".join(res_direct["failures"])
            self.assertIn("in-progress", joined)
            self.assertIn("baseline_revision", joined)
            self.assertIn("missing `## Verification & AC Proof`", joined)

            # Context fallback discovery also finds `plan-*.md` when only code file is in scoped_paths.
            res_ctx = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["src/auth.py"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("plan-auth-refactor.md" in f for f in res_ctx["failures"]))

            # Compaction capsule also discovers `plan-*.md`.
            cap_res = method_hook.on_session_start(
                SimpleNamespace(source="compact"),
                {"repo_root": root, "config": self._default_cfg()},
            )
            self.assertTrue(cap_res["context"])
            self.assertIn("plan-auth-refactor.md", cap_res["context"][0])

            # Valid `built` standalone `plan-*.md` passes cleanly.
            plan.write_text(
                '---\ntitle: "Auth refactor"\nticket: ""\nstatus: built\n'
                'baseline_revision: "0123456789abcdef0123456789abcdef01234567"\ncontext: ["src/auth.py"]\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n\n"
                "## Verification & AC Proof\n"
                "| AC-1 | src/auth.py:10 | pytest tests/test_auth.py::test_refactor | 1 passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_ok = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/init-alpha/plan-auth-refactor.md", "src/auth.py"],
                    "plan_only": False,
                },
            )
            self.assertEqual(res_ok["failures"], [])

    def test_placeholder_regex_avoids_false_positives_and_catches_real_placeholders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdir = root / "_bmad-output" / "epic-p" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-todo-plan.md"

            # Valid proof citing `src/todo.py` and domain word `pending` / `placeholder` / `later` in prose must PASS!
            plan.write_text(
                '---\ntitle: "Todo queue"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1, AC-2, AC-3.\n\n"
                "## Verification & AC Proof\n"
                "| ID | Implementation | Executed Test | Observed Result |\n"
                "| --- | --- | --- | --- |\n"
                "| AC-1 | src/todo.py:42 | pytest tests/test_todo.py::test_create_todo | 1 passed |\n"
                "| AC-2 | src/orders.py:88 | pytest tests/test_orders.py::test_pending | 1 passed (pending orders filtered) |\n"
                "| AC-3 | src/input.tsx:14 | vitest test_placeholder_retry_later | 1 passed (renders placeholder text) |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_ok = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-p/tickets/story-todo-plan.md", "src/todo.py"],
                    "plan_only": False,
                },
            )
            self.assertEqual(res_ok["failures"], [])

            # Standalone placeholder cells & unchecked checkboxes MUST still fail!
            plan.write_text(
                '---\ntitle: "Todo queue"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1, AC-2, AC-3, AC-4, AC-5.\n\n"
                "## Verification & AC Proof\n"
                "| AC-1 | src/a.py:1 | TBD | 1 passed |\n"
                "| AC-2 | src/a.py:2 | TODO | 1 passed |\n"
                "| AC-3 | src/a.py:3 | pytest tests/test_a.py | pending |\n"
                "| AC-4 | src/a.py:4 | N/A | ... |\n"
                "- [ ] AC-5 verified in src/todo.py\n",
                encoding="utf-8",
                newline="\n",
            )
            res_bad = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-p/tickets/story-todo-plan.md", "src/a.py"],
                    "plan_only": False,
                },
            )
            joined = "\n".join(res_bad["failures"])
            for ac_id in ("AC-1", "AC-2", "AC-3", "AC-4", "AC-5"):
                self.assertIn(ac_id, joined)

    def test_traced_id_regex_supports_fr_nfr_r_c_and_dotted_sub_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdir = root / "_bmad-output" / "epic-ids" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-ids-plan.md"

            # Proof only has parent `E01-REQ-01` (not dotted `E01-REQ-01.1`) and omits FR-1, NFR-2, R1, C2.
            plan.write_text(
                '---\ntitle: "IDs"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\n"
                "Traces FR-1, NFR-2, R1, C2, E01-REQ-01, E01-REQ-01.1 (uses UTF-8 and SHA-256).\n\n"
                "## Verification & AC Proof\n"
                "| E01-REQ-01 | src/a.py:1 | pytest tests/test_a.py::test_parent | 1 passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_missing = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-ids/tickets/story-ids-plan.md", "src/a.py"],
                    "plan_only": False,
                },
            )
            joined = "\n".join(res_missing["failures"])
            for req_id in ("FR-1", "NFR-2", "R1", "C2", "E01-REQ-01.1"):
                self.assertIn(req_id, joined)
            # Non-ID tokens like UTF-8 / SHA-256 must never be demanded!
            self.assertNotIn("UTF-8", joined)
            self.assertNotIn("SHA-256", joined)

            # Covering every ID verbatim (including dotted sub-ID) passes cleanly.
            plan.write_text(
                '---\ntitle: "IDs"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\n"
                "Traces FR-1, NFR-2, R1, C2, E01-REQ-01, E01-REQ-01.1.\n\n"
                "## Verification & AC Proof\n"
                "| FR-1 | src/a.py:1 | pytest tests/test_a.py::test_fr1 | 1 passed |\n"
                "| NFR-2 | src/a.py:2 | pytest tests/test_a.py::test_nfr2 | 1 passed |\n"
                "| R1 | src/a.py:3 | pytest tests/test_a.py::test_r1 | 1 passed |\n"
                "| C2 | src/a.py:4 | pytest tests/test_a.py::test_c2 | 1 passed |\n"
                "| E01-REQ-01 | src/a.py:5 | pytest tests/test_a.py::test_parent | 1 passed |\n"
                "| E01-REQ-01.1 | src/a.py:6 | pytest tests/test_a.py::test_sub | 1 passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_ok = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-ids/tickets/story-ids-plan.md", "src/a.py"],
                    "plan_only": False,
                },
            )
            self.assertEqual(res_ok["failures"], [])

    def test_absolute_output_folder_and_linked_worktree_user_config_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            xdg = base / "xdg"
            xdg.mkdir()
            git_env = _isolated_git_env(xdg)
            main_repo = base / "main-repo"
            main_repo.mkdir()
            external_out = base / "external-bmad-output"
            init_dir = external_out / "init-wt"
            init_dir.mkdir(parents=True)

            for cmd in (
                ["git", "init", "-q", "-b", "main"],
                ["git", "config", "user.email", "test@example.com"],
                ["git", "config", "user.name", "Test"],
                ["git", "config", "commit.gpgsign", "false"],
            ):
                subprocess.run(cmd, cwd=main_repo, env=git_env, check=True, capture_output=True)
            (main_repo / "README.md").write_text("# main\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "."], cwd=main_repo, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "chore: init"],
                cwd=main_repo,
                env=git_env,
                check=True,
                capture_output=True,
            )

            # Put personal config ONLY in main checkout (simulating gitignored config.user.toml) with absolute output_folder!
            (main_repo / "_bmad" / "custom").mkdir(parents=True)
            (main_repo / "_bmad" / "custom" / "config.user.toml").write_text(
                f'[core]\noutput_folder = "{external_out.as_posix()}"\nactive_initiative = "init-wt"\n',
                encoding="utf-8",
                newline="\n",
            )

            wt_dir = base / "linked-wt"
            subprocess.run(
                ["git", "worktree", "add", "-q", "-b", "feat/wt", str(wt_dir)],
                cwd=main_repo,
                env=git_env,
                check=True,
                capture_output=True,
            )

            # Linked worktree has no local config.user.toml, yet resolves main checkout's absolute output_folder & initiative!
            resolved_out = method_hook._resolve_output_dir(wt_dir)
            resolved_init = method_hook._resolve_active_initiative_dir(wt_dir)
            self.assertEqual(resolved_out.resolve(), external_out.resolve())
            self.assertIsNotNone(resolved_init)
            assert resolved_init is not None
            self.assertEqual(resolved_init.resolve(), init_dir.resolve())

            # In-progress plan in external absolute output folder is discovered from the linked worktree!
            plan = init_dir / "plan-wt-task.md"
            plan.write_text(
                '---\ntitle: "WT"\nstatus: in-progress\nmode: auto\nbaseline_revision: "abcdef1"\ncontext: ["src/wt.py"]\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            res = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": wt_dir,
                    "config": self._default_cfg(),
                    "scoped_paths": ["src/wt.py"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("plan-wt-task.md" in f for f in res["failures"]))

    def test_ac_proof_table_matches_column_1_only_and_rejects_blank_test_or_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdir = root / "_bmad-output" / "epic-ac" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-ac-plan.md"

            # B10: AC-2 mentioned in AC-1's Observed Result column MUST NOT credit AC-2!
            plan.write_text(
                '---\ntitle: "Pay"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1, AC-2.\n\n"
                "## Verification & AC Proof\n"
                "| ID | Implementation | Executed Test | Observed Result |\n"
                "| --- | --- | --- | --- |\n"
                "| AC-1 | src/pay.py:12 | pytest tests/test_pay.py::test_1 | Passed; see AC-2 |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_col1 = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-ac/tickets/story-ac-plan.md", "src/pay.py"],
                    "plan_only": False,
                },
            )
            joined_col1 = "\n".join(res_col1["failures"])
            self.assertIn("missing verbatim ID", joined_col1)
            self.assertIn("AC-2", joined_col1)
            self.assertNotIn("AC-1", joined_col1)

            # B11: Blank Executed Test or Observed Result cells MUST fail as weak, while NOT VERIFIED passes!
            plan.write_text(
                '---\ntitle: "Pay"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1, AC-2, AC-3, AC-4, AC-5.\n\n"
                "## Verification & AC Proof\n"
                "| ID | Implementation | Executed Test | Observed Result |\n"
                "| --- | --- | --- | --- |\n"
                "| AC-1 | src/payment.py:12 | | |\n"
                "| AC-2 | src/payment.py:20 | pytest tests/test_pay.py::test_2 | |\n"
                "| AC-3 | src/payment.py:30 | | 1 passed |\n"
                "| AC-4 | src/payment.py:40 | - | — |\n"
                "| AC-5 | src/payment.py:50 | NOT VERIFIED (no live gateway) | NOT VERIFIED |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_blank = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-ac/tickets/story-ac-plan.md", "src/payment.py"],
                    "plan_only": False,
                },
            )
            joined_blank = "\n".join(res_blank["failures"])
            for ac_id in ("AC-1", "AC-2", "AC-3", "AC-4"):
                self.assertIn(ac_id, joined_blank)
            self.assertNotIn("AC-5", joined_blank)

    def test_frontmatter_cache_and_offline_pyyaml_fail_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdir = root / "_bmad-output" / "epic-cache" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-cache-plan.md"
            plan.write_text(
                '---\ntitle: "Cache"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n\n"
                "## Verification & AC Proof\n"
                "| AC-1 | src/c.py:1 | pytest tests/test_c.py | 1 passed |\n",
                encoding="utf-8",
                newline="\n",
            )

            # B4: Repeated reads of an unchanged file hit in-memory (resolved_path, mtime_ns) cache.
            fm_mod = method_hook._load_frontmatter_module(root)
            self.assertIsNotNone(fm_mod)
            with mock.patch.object(fm_mod, "load", wraps=fm_mod.load) as spy_load:
                fm1, _ = method_hook.read_frontmatter_and_body(plan, root)
                fm2, _ = method_hook.read_frontmatter_and_body(plan, root)
                self.assertEqual(fm1["status"], "built")
                self.assertEqual(fm2["status"], "built")
                self.assertEqual(spy_load.call_count, 1)

                # Mutating the file invalidates cache and re-parses.
                plan.write_text(
                    plan.read_text(encoding="utf-8").replace("status: built", "status: draft"),
                    encoding="utf-8",
                    newline="\n",
                )
                fm3, _ = method_hook.read_frontmatter_and_body(plan, root)
                self.assertEqual(fm3["status"], "draft")
                self.assertEqual(spy_load.call_count, 2)

            # B4 / CR-14: Offline unavailable PyYAML returns advisory (zero false blocks) and avoids repeated uv spawns.
            method_hook._FRONTMATTER_CACHE.clear()
            method_hook._UV_YAML_UNAVAILABLE = False
            failed_uv = subprocess.CompletedProcess(["uv"], 1, "", "offline error")
            with (
                mock.patch.object(method_hook, "_load_frontmatter_module", return_value=None),
                mock.patch.object(method_hook.subprocess, "run", return_value=failed_uv) as mock_sub,
            ):
                res1 = method_hook.check_plan_and_ticket(
                    plan, None, root, method_hook._method_settings({"profile": "block"})
                )
                res2 = method_hook.check_plan_and_ticket(
                    plan, None, root, method_hook._method_settings({"profile": "block"})
                )
                self.assertEqual(res1["failures"], [])
                self.assertEqual(res2["failures"], [])
                self.assertTrue(any("PyYAML is unavailable" in a for a in res1["advisories"]))
                self.assertEqual(mock_sub.call_count, 1)

    def test_bmad_workspace_output_folder_and_context_hash_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            xdg = base / "xdg"
            xdg.mkdir()
            git_env = _isolated_git_env(xdg)

            # Workspace holding `_bmad/` and custom `output_folder` + `active_initiative`.
            ws = base / "workspace"
            (ws / "_bmad").mkdir(parents=True)
            (ws / "_bmad" / "config.toml").write_text(
                '[core]\noutput_folder = "ws-output"\nactive_initiative = "init-ws"\n',
                encoding="utf-8",
                newline="\n",
            )
            init_dir = ws / "ws-output" / "init-ws"
            init_dir.mkdir(parents=True)
            plan = init_dir / "plan-ws-feature.md"
            # CR-64: `#fragment` in `context:` must be stripped before matching edited files!
            plan.write_text(
                '---\ntitle: "WS"\nstatus: in-progress\nmode: auto\nbaseline_revision: "abcdef1"\n'
                'context: ["src/ws_mod.py#L10-L45"]\n---\n',
                encoding="utf-8",
                newline="\n",
            )

            repo = base / "service-repo"
            repo.mkdir()
            for cmd in (
                ["git", "init", "-q", "-b", "feat/ws"],
                ["git", "config", "user.email", "test@example.com"],
                ["git", "config", "user.name", "Test"],
                ["git", "config", "--local", "bmad.workspace", str(ws)],
            ):
                subprocess.run(cmd, cwd=repo, env=git_env, check=True, capture_output=True)

            # B12: hook_checks_method resolves workspace output folder via `git config bmad.workspace`.
            self.assertEqual(method_hook._resolve_output_dir(repo).resolve(), (ws / "ws-output").resolve())
            res = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": repo,
                    "config": self._default_cfg(),
                    "scoped_paths": ["src/ws_mod.py"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("plan-ws-feature.md" in f for f in res["failures"]))

    def test_config_check_validates_method_plugin_settings_and_hardens_runtime(self):
        config_mod = _load("core_hooks_config_for_method_test", CORE_HOOKS_DIR / "config.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod_hooks = root / "_bmad" / "method" / "scripts" / "hooks"
            mod_hooks.mkdir(parents=True)
            (mod_hooks / "hook_checks_method.py").write_bytes(PLUGIN_PATH.read_bytes())
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)

            # B15: Invalid `[hooks.method]` settings fail config.py --check!
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\n\n[hooks.method]\n'
                'ticket_status = "blcok"\nallowed_terminal_statuses = 1\nextra_bogus = "x"\n',
                encoding="utf-8",
                newline="\n",
            )
            res_bad = config_mod.load_hooks_config(root)
            self.assertFalse(res_bad["ok"])
            joined = "\n".join(res_bad["errors"])
            self.assertIn("hooks.method.ticket_status", joined)
            self.assertIn("hooks.method.allowed_terminal_statuses", joined)
            self.assertIn("hooks.method.extra_bogus", joined)

            # Valid `[hooks.method]` passes cleanly!
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\n\n[hooks.method]\n'
                'ticket_status = "block"\nallowed_terminal_statuses = ["built", "blocked"]\n'
                'plan_invariants = "advisory"\nac_proof = "block"\ncontext_survival = "active"\n',
                encoding="utf-8",
                newline="\n",
            )
            res_ok = config_mod.load_hooks_config(root)
            self.assertTrue(res_ok["ok"], res_ok["errors"])

            # Runtime fallback when malformed `allowed_terminal_statuses = 1` is passed directly does not raise TypeError.
            pdir = root / "_bmad-output" / "epic-h" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-h-plan.md"
            plan.write_text(
                '---\ntitle: "H"\nstatus: built\nbaseline_revision: "abcdef1"\n---\n',
                encoding="utf-8",
                newline="\n",
            )
            res_rt = method_hook.check_plan_and_ticket(
                plan,
                None,
                root,
                method_hook._method_settings({"profile": "block", "method": {"allowed_terminal_statuses": 1}}),
            )
            self.assertEqual(res_rt["failures"], [])

    def test_review_presence_diff_hygiene_and_lint_stop_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, git_env, _ = self._init_git_repo_with_plugin(root)
            (root / "src").mkdir()
            (root / "tests").mkdir()
            (root / "src" / "svc.py").write_text("def ok():\n    return 1\n", encoding="utf-8", newline="\n")
            (root / "tests" / "test_svc.py").write_text(
                "def test_ok():\n    assert True\n", encoding="utf-8", newline="\n"
            )
            subprocess.run(["git", "add", "."], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "feat: baseline"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )
            base_sha = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()

            # 1. Diff hygiene flags test.skip, stub, and unexplained src suppression, while ignoring tests/ suppressions and string literals.
            (root / "src" / "svc.py").write_text(
                'MSG = "# noqa"\n'
                "def ok():\n"
                "    x = 1  # noqa: E501\n"
                "    y = 2  # noqa: E501 — documented reason\n"
                "    raise NotImplementedError()\n",
                encoding="utf-8",
                newline="\n",
            )
            (root / "tests" / "test_svc.py").write_text(
                "import pytest\n@pytest.mark.skip\ndef test_ok():\n    z = 1  # noqa: E501\n    assert True\n",
                encoding="utf-8",
                newline="\n",
            )
            hyg = method_hook.check_diff_hygiene(root, base_sha, ["src/svc.py", "tests/test_svc.py"], "block")
            joined_hyg = "\n".join(hyg["failures"])
            self.assertIn("src/svc.py:3", joined_hyg)
            self.assertIn("src/svc.py:5", joined_hyg)
            self.assertIn("tests/test_svc.py:2", joined_hyg)
            self.assertNotIn("src/svc.py:1", joined_hyg)
            self.assertNotIn("src/svc.py:4", joined_hyg)
            self.assertNotIn("tests/test_svc.py:4", joined_hyg)

            # 2. review_presence respects review=none in _bmad/custom/bmad-agent-dev.toml and blocks when configured.
            pdir = root / "_bmad-output" / "epic-r" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-r-plan.md"
            plan.write_text(
                f'---\ntitle: "R"\nticket: ""\nstatus: built\nbaseline_revision: "{base_sha}"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n\n"
                "## Verification & AC Proof\n"
                "| AC-1 | src/svc.py:1 | pytest tests/test_svc.py | 1 passed |\n",
                encoding="utf-8",
                newline="\n",
            )
            res_adv = method_hook.check_plan_and_ticket(
                plan, None, root, method_hook._method_settings({"profile": "block"})
            )
            self.assertEqual(res_adv["failures"], [])
            self.assertTrue(any("## Review" in msg for msg in res_adv["advisories"]))

            res_blk = method_hook.check_plan_and_ticket(
                plan,
                None,
                root,
                method_hook._method_settings({"profile": "block", "method": {"review_presence": "block"}}),
            )
            self.assertTrue(any("## Review" in msg for msg in res_blk["failures"]))

            (root / "_bmad" / "custom").mkdir(parents=True, exist_ok=True)
            (root / "_bmad" / "custom" / "bmad-agent-dev.toml").write_text(
                '[workflow]\nreview = "none"\n', encoding="utf-8", newline="\n"
            )
            res_none = method_hook.check_plan_and_ticket(
                plan,
                None,
                root,
                method_hook._method_settings({"profile": "block", "method": {"review_presence": "block"}}),
            )
            self.assertEqual(res_none["failures"], [])
            self.assertEqual(res_none["advisories"], [])

            # 3. lint_check flags missing [project] table in touched pyproject.toml.
            (root / "pyproject.toml").write_text("[tool.ruff]\nline-length = 100\n", encoding="utf-8", newline="\n")
            lint_res = method_hook.check_touched_lint(root, ["pyproject.toml", "src/svc.py"], "advisory")
            self.assertTrue(any("[project]" in msg for msg in lint_res["advisories"]))

            # 4. Compaction capsule includes remaining_gates when status is in-progress.
            plan.write_text(
                f'---\ntitle: "R"\nticket: ""\nstatus: in-progress\nbaseline_revision: "{base_sha}"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n",
                encoding="utf-8",
                newline="\n",
            )
            cap = method_hook._build_compaction_capsule(root, ["_bmad-output/epic-r/tickets/story-r-plan.md"])
            self.assertIn("remaining_gates:", cap)

    def test_interactive_in_progress_stop_advises_instead_of_blocking_while_auto_and_built_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            core_adapter, _git_env, plugins = self._init_git_repo_with_plugin(root)
            cfg = {"profile": "block", "max_loops": 2}

            ev_start = core_adapter.parse_event("claude", "session_start", {"session_id": "ip-int", "cwd": str(root)})
            core_engine.run_session_start(ev_start, root, cfg, plugins)

            pdir = root / "_bmad-output" / "epic-ip" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-ip-plan.md"
            plan.write_text(
                '---\ntitle: "Interactive"\nticket: ""\nstatus: in-progress\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n",
                encoding="utf-8",
                newline="\n",
            )
            (root / "src").mkdir()
            (root / "src" / "wip.py").write_text(
                "def wip():\n    raise NotImplementedError\n", encoding="utf-8", newline="\n"
            )

            # 1. Interactive `in-progress` Stop downgrades to advisory (never overrides user pause/question).
            ev_stop = core_adapter.parse_event("claude", "stop", {"session_id": "ip-int", "cwd": str(root)})
            res_int = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_int.action, "advise")
            self.assertIn("in-progress", res_int.system_message)

            # 2. Setting `in_progress_stop = "off"` silences mid-build `in-progress` stops completely.
            cfg_off = {"profile": "block", "max_loops": 2, "method": {"in_progress_stop": "off"}}
            res_off = core_engine.run_stop_gate(ev_stop, root, cfg_off, plugins)
            self.assertEqual(res_off.action, "allow")

            # 3. Auto mode via `_bmad/custom/bmad-agent-dev.toml` blocks on `in-progress` stops.
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True, exist_ok=True)
            (custom / "bmad-agent-dev.toml").write_text('[workflow]\nmode = "auto"\n', encoding="utf-8", newline="\n")
            (root / "src" / "wip.py").write_text(
                "def wip():\n    raise NotImplementedError('still wip')\n", encoding="utf-8", newline="\n"
            )
            res_auto = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_auto.action, "block")
            self.assertIn("in-progress", res_auto.reason)

            # 4. Back to interactive mode: once plan claims `status: built`, missing AC proof / stubs STILL block!
            (custom / "bmad-agent-dev.toml").unlink()
            plan.write_text(
                '---\ntitle: "Interactive"\nticket: ""\nstatus: built\nbaseline_revision: "abcdef1"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n",
                encoding="utf-8",
                newline="\n",
            )
            res_built = core_engine.run_stop_gate(ev_stop, root, cfg, plugins)
            self.assertEqual(res_built.action, "block")
            self.assertIn("AC-1", res_built.reason)

            # 5. Config validator rejects invalid `in_progress_stop` values.
            self.assertEqual(method_hook.validate_config({"in_progress_stop": "auto"}), [])
            self.assertTrue(method_hook.validate_config({"in_progress_stop": "always"}))

    def test_lint_downgrade_scoped_diff_malformed_tickets_explicit_interactive_and_verification_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            core_adapter, git_env, plugins = self._init_git_repo_with_plugin(root)

            # Seed an unrelated tracked file BEFORE session start and dirty it with a stub.
            (root / "src").mkdir()
            (root / "src" / "unrelated.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
            (root / "src" / "feature.py").write_text("y = 1\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "."], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "feat: seed"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )
            base_sha = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            # Pre-session dirty tracked file outside session scope contains a stub.
            (root / "src" / "unrelated.py").write_text(
                "def old_wip():\n    raise NotImplementedError\n", encoding="utf-8", newline="\n"
            )

            cfg_block_lint = {"profile": "block", "max_loops": 2, "method": {"lint_check": "block"}}
            ev_start = core_adapter.parse_event("claude", "session_start", {"session_id": "s-fix", "cwd": str(root)})
            core_engine.run_session_start(ev_start, root, cfg_block_lint, plugins)

            # 1. Explicit `mode: interactive` overrides team `workflow.mode = "auto"` AND downgrades `lint_check = "block"`.
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True, exist_ok=True)
            (custom / "bmad-agent-dev.toml").write_text('[workflow]\nmode = "auto"\n', encoding="utf-8", newline="\n")
            pdir = root / "_bmad-output" / "epic-x" / "tickets"
            pdir.mkdir(parents=True)
            plan = pdir / "story-x-plan.md"
            plan.write_text(
                f'---\ntitle: "X"\nticket: ""\nstatus: in-progress\nmode: interactive\nbaseline_revision: "{base_sha}"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n",
                encoding="utf-8",
                newline="\n",
            )
            (root / "src" / "feature.py").write_text("y = 2\n", encoding="utf-8", newline="\n")
            (root / "pyproject.toml").write_text("[tool.ruff]\nline-length = 100\n", encoding="utf-8", newline="\n")
            ev_stop = core_adapter.parse_event("claude", "stop", {"session_id": "s-fix", "cwd": str(root)})
            res_pause = core_engine.run_stop_gate(ev_stop, root, cfg_block_lint, plugins)
            self.assertEqual(res_pause.action, "advise")
            self.assertIn("[project]", res_pause.system_message)

            # 2. Pre-existing dirty `src/unrelated.py` stub must NOT block completing `src/feature.py`.
            (root / "pyproject.toml").unlink()
            plan.write_text(
                f'---\ntitle: "X"\nticket: ""\nstatus: built\nmode: interactive\nbaseline_revision: "{base_sha}"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n\n"
                "## Verification & AC Proof\n"
                "| AC-1 | src/feature.py:1 | pytest tests/test_feature.py | 1 passed |\n\n"
                "## Review\nMode: quick | Verdict: clean\n",
                encoding="utf-8",
                newline="\n",
            )
            res_done = core_engine.run_stop_gate(ev_stop, root, {"profile": "block", "max_loops": 2}, plugins)
            self.assertEqual(res_done.action, "allow")

            # 3. `## Verification Steps` (instructions) must NOT satisfy AC proof!
            plan.write_text(
                f'---\ntitle: "X"\nticket: ""\nstatus: built\nmode: interactive\nbaseline_revision: "{base_sha}"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n\n"
                "## Verification Steps\n"
                "- AC-1: Run pytest after implementation.\n\n"
                "## Review\nMode: quick | Verdict: clean\n",
                encoding="utf-8",
                newline="\n",
            )
            res_steps = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-x/tickets/story-x-plan.md", "src/feature.py"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("missing `## Verification & AC Proof`" in f for f in res_steps["failures"]))

            # 4. Malformed `tickets.toml` must be reported under `plan_invariants`, never treated as missing.
            (pdir / "tickets.toml").write_text("[[entry]\nid = 1\n", encoding="utf-8", newline="\n")
            res_malformed = method_hook.on_stop(
                SimpleNamespace(source=""),
                {
                    "repo_root": root,
                    "config": self._default_cfg(),
                    "scoped_paths": ["_bmad-output/epic-x/tickets/story-x-plan.md", "src/feature.py"],
                    "plan_only": False,
                },
            )
            self.assertTrue(any("tickets.toml" in f and "malformed" in f for f in res_malformed["failures"]))

            # 5. Switching `BMAD_WORKFLOW_MODE` from interactive to auto on an unchanged in-progress tree busts Stop cache.
            (pdir / "tickets.toml").unlink()
            (custom / "bmad-agent-dev.toml").unlink()
            ev_stop_mode = core_adapter.parse_event("claude", "stop", {"session_id": "s-mode-bust", "cwd": str(root)})
            core_engine.run_session_start(
                core_adapter.parse_event("claude", "session_start", {"session_id": "s-mode-bust", "cwd": str(root)}),
                root,
                {"profile": "block", "max_loops": 2},
                plugins,
            )
            plan.write_text(
                f'---\ntitle: "X"\nticket: ""\nstatus: in-progress\nbaseline_revision: "{base_sha}"\n---\n'
                "## Intent & Invariants\nTraces AC-1.\n",
                encoding="utf-8",
                newline="\n",
            )
            (root / "src" / "feature.py").write_text("y = 3\n", encoding="utf-8", newline="\n")
            with mock.patch.dict(os.environ, {"BMAD_WORKFLOW_MODE": ""}):
                r_int = core_engine.run_stop_gate(ev_stop_mode, root, {"profile": "block", "max_loops": 2}, plugins)
                self.assertEqual(r_int.action, "advise")
            with mock.patch.dict(os.environ, {"BMAD_WORKFLOW_MODE": "auto"}):
                r_auto = core_engine.run_stop_gate(ev_stop_mode, root, {"profile": "block", "max_loops": 2}, plugins)
                self.assertEqual(r_auto.action, "block")
                self.assertIn("in-progress", r_auto.reason)


if __name__ == "__main__":
    unittest.main()
