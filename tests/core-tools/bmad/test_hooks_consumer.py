#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Tests for the lean 4-harness consumer lifecycle hooks engine under skills/core-tools/bmad/scripts/hooks/."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
BMAD_SKILL_DIR = REPO_ROOT / "skills" / "core-tools" / "bmad"
HOOKS_DIR = BMAD_SKILL_DIR / "scripts" / "hooks"
BMAD_SCRIPTS_DIR = BMAD_SKILL_DIR / "scripts"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

adapter = _load("consumer_hooks_adapter", HOOKS_DIR / "adapter.py")
config_mod = _load("consumer_hooks_config", HOOKS_DIR / "config.py")
engine = _load("consumer_hooks_engine", HOOKS_DIR / "engine.py")
sync_hooks = _load("consumer_hooks_sync", HOOKS_DIR / "sync_hooks.py")
cli = _load("consumer_hooks_cli", HOOKS_DIR / "cli.py")


def _init_git_repo(root: Path) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for cmd in (
        ["git", "init", "-q", "-b", "feat/demo"],
        ["git", "config", "user.email", "test@example.com"],
        ["git", "config", "user.name", "Test"],
        ["git", "config", "commit.gpgsign", "false"],
    ):
        subprocess.run(cmd, cwd=root, env=env, check=True, capture_output=True)
    (root / "README.md").write_text("# demo\n", encoding="utf-8", newline="\n")
    subprocess.run(["git", "add", "."], cwd=root, env=env, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-q", "--no-verify", "-m", "chore: init"],
        cwd=root,
        env=env,
        check=True,
        capture_output=True,
    )


class ConsumerConfigAndProfilesTest(unittest.TestCase):
    def setUp(self) -> None:
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("BMAD_HOOKS_", "GIT_"))}
        patcher = mock.patch.dict(os.environ, clean, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_profiles_defaults_layer_merge_and_plugin_subtables(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)

            # Default without hooks.toml -> block profile, 3 top-level keys only.
            default_res = config_mod.load_hooks_config(root)
            self.assertTrue(default_res["ok"])
            self.assertEqual(default_res["config"]["profile"], "block")
            self.assertEqual(default_res["config"]["harnesses"], "auto")
            self.assertEqual(default_res["config"]["max_loops"], 2)
            self.assertEqual(set(default_res["config"].keys()), {"profile", "harnesses", "max_loops"})

            # Custom max_loops + arbitrary [hooks.<module>] plugin sub-table.
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\nmax_loops = 3\n\n[hooks.demo]\nmode = "block"\n',
                encoding="utf-8",
                newline="\n",
            )
            block_res = config_mod.load_hooks_config(root)
            self.assertTrue(block_res["ok"], block_res["errors"])
            self.assertEqual(block_res["config"]["max_loops"], 3)
            self.assertEqual(block_res["config"]["demo"]["mode"], "block")

            # Personal hooks.user.toml overrides profile & deep-merges plugin tables.
            (custom / "hooks.user.toml").write_text(
                '[hooks]\nprofile = "advisory"\nharnesses = ["claude", "cursor"]\n\n[hooks.demo]\nmode = "advisory"\n',
                encoding="utf-8",
                newline="\n",
            )
            merged = config_mod.load_hooks_config(root)
            self.assertTrue(merged["ok"], merged["errors"])
            self.assertEqual(merged["config"]["profile"], "advisory")
            self.assertEqual(merged["config"]["harnesses"], ["claude", "cursor"])
            self.assertEqual(merged["config"]["max_loops"], 3)
            self.assertEqual(merged["config"]["demo"]["mode"], "advisory")

            # Off profile sets max_loops=0 when not explicitly overridden.
            (custom / "hooks.toml").write_text('[hooks]\nprofile = "off"\n', encoding="utf-8", newline="\n")
            (custom / "hooks.user.toml").unlink()
            off_res = config_mod.load_hooks_config(root)
            self.assertTrue(off_res["ok"])
            self.assertEqual(off_res["config"]["max_loops"], 0)

    def test_rejects_booleans_and_invalid_enums_and_removed_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "standard"\nskip = ["stop-gate"]\n\n[hooks.stop]\nmax_loops = 2\n\n'
                "[hooks.demo]\nenabled = true\n",
                encoding="utf-8",
                newline="\n",
            )
            res = config_mod.load_hooks_config(root)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("boolean", joined)
            self.assertIn("hooks.profile", joined)
            self.assertIn("hooks.skip", joined)
            self.assertIn("hooks.stop", joined)

            proc = subprocess.run(
                [sys.executable, "-B", str(HOOKS_DIR / "config.py"), "--project-root", str(root), "--check"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 1)

    def test_rejects_negative_bmad_hooks_max_loops_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch.dict(os.environ, {"BMAD_HOOKS_MAX_LOOPS": "-5"}):
                res = config_mod.load_hooks_config(root)
                self.assertFalse(res["ok"])
                self.assertTrue(any("BMAD_HOOKS_MAX_LOOPS" in e for e in res["errors"]))
                # Must not silently clamp negative values to 0 (which would disable stop gate).
                self.assertEqual(res["config"]["max_loops"], 2)

                proc = subprocess.run(
                    [sys.executable, "-B", str(HOOKS_DIR / "config.py"), "--project-root", str(root), "--check"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(proc.returncode, 1)

            # Explicit 0 remains valid.
            with mock.patch.dict(os.environ, {"BMAD_HOOKS_MAX_LOOPS": "0"}):
                res_zero = config_mod.load_hooks_config(root)
                self.assertTrue(res_zero["ok"], res_zero["errors"])
                self.assertEqual(res_zero["config"]["max_loops"], 0)


class ConsumerAdapterAndSyncTest(unittest.TestCase):
    def test_4_harness_lifecycle_only_shims_and_retired_tool_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Pre-seed stale BMAD tool hooks + a user-owned PreToolUse hook to verify clean migration.
            (root / ".claude").mkdir(parents=True)
            (root / ".claude" / "settings.json").write_text(
                json.dumps(
                    {
                        "hooks": {
                            "PreToolUse": [
                                {"hooks": [{"type": "command", "command": "echo user-hook"}]},
                                {
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "uv run _bmad/scripts/hooks/cli.py --harness claude --event pre_tool_use",
                                        }
                                    ]
                                },
                            ],
                            "PostToolUse": [
                                {
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "uv run _bmad/scripts/hooks/cli.py --harness claude --event post_tool_use",
                                        }
                                    ]
                                }
                            ],
                        }
                    }
                ),
                encoding="utf-8",
                newline="\n",
            )

            rc = sync_hooks.main(
                ["--project-root", str(root), "--harnesses", "claude", "antigravity", "codex", "cursor", "--write"]
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                sync_hooks.main(
                    ["--project-root", str(root), "--harnesses", "claude", "antigravity", "codex", "cursor", "--check"]
                ),
                0,
            )

            claude_cfg = json.loads((root / ".claude" / "settings.json").read_text(encoding="utf-8-sig"))
            self.assertIn("SessionStart", claude_cfg["hooks"])
            self.assertIn("PreCompact", claude_cfg["hooks"])
            self.assertIn("Stop", claude_cfg["hooks"])
            # User-owned PreToolUse survives; BMAD PreToolUse/PostToolUse shims are gone.
            self.assertEqual(len(claude_cfg["hooks"]["PreToolUse"]), 1)
            self.assertEqual(claude_cfg["hooks"]["PreToolUse"][0]["hooks"][0]["command"], "echo user-hook")
            self.assertNotIn("PostToolUse", claude_cfg["hooks"])

            agy_cfg = json.loads((root / ".agents" / "hooks.json").read_text(encoding="utf-8-sig"))
            self.assertEqual(set(agy_cfg["bmad-hooks"].keys()), {"SessionStart", "Stop"})

            codex_cfg = json.loads((root / ".codex" / "hooks.json").read_text(encoding="utf-8-sig"))
            self.assertEqual(set(codex_cfg["hooks"].keys()), {"SessionStart", "Stop"})

            cursor_cfg = json.loads((root / ".cursor" / "hooks.json").read_text(encoding="utf-8-sig"))
            self.assertEqual(set(cursor_cfg["hooks"].keys()), {"sessionStart", "stop"})

            # Cursor dedup triggers for --harness claude when CURSOR_PROJECT_DIR or CURSOR_VERSION is set.
            self.assertTrue(adapter.should_dedup_cursor_claude("claude", root, {"CURSOR_PROJECT_DIR": str(root)}))
            self.assertTrue(adapter.should_dedup_cursor_claude("claude", root, {"CURSOR_VERSION": "2.1.0"}))
            self.assertFalse(adapter.should_dedup_cursor_claude("cursor", root, {"CURSOR_VERSION": "2.1.0"}))
            self.assertFalse(adapter.should_dedup_cursor_claude("claude", root, {}))

            # Codex static shim stays byte-identical after editing hooks.toml (preserving trusted_hash!).
            codex_before = (root / ".codex" / "hooks.json").read_text(encoding="utf-8")
            (root / "_bmad" / "custom").mkdir(parents=True)
            (root / "_bmad" / "custom" / "hooks.toml").write_text(
                '[hooks]\nprofile = "advisory"\n', encoding="utf-8", newline="\n"
            )
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--write"]), 0)
            codex_after = (root / ".codex" / "hooks.json").read_text(encoding="utf-8")
            self.assertEqual(codex_before, codex_after)

    def test_adapter_events_and_4_harness_formatting(self):
        self.assertEqual(adapter.EVENTS, frozenset({"session_start", "pre_compact", "stop"}))
        with self.assertRaises(ValueError):
            adapter.parse_event("claude", "pre_tool_use", {})
        with self.assertRaises(ValueError):
            adapter.parse_event("claude", "post_tool_use", {})

        adv = adapter.HookDecision(action="advise", additional_context="capsule", plain_stdout="capsule")
        blk = adapter.HookDecision(action="block", reason="fix ticket status")

        # SessionStart context injection across all 4 harnesses.
        self.assertEqual(
            json.loads(adapter.format_response("claude", "session_start", adv)[1]),
            {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "capsule"}},
        )
        self.assertEqual(
            json.loads(adapter.format_response("codex", "session_start", adv)[1]),
            {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "capsule"}},
        )
        self.assertEqual(
            json.loads(adapter.format_response("antigravity", "session_start", adv)[1]),
            {"injectSteps": [{"systemMessage": {"systemMessage": "capsule"}}]},
        )
        self.assertEqual(
            json.loads(adapter.format_response("cursor", "session_start", adv)[1]),
            {"additional_context": "capsule"},
        )

        # PreCompact plain stdout on Claude.
        self.assertEqual(adapter.format_response("claude", "pre_compact", adv), (0, "capsule\n", ""))

        # Stop block across all 4 harnesses.
        self.assertEqual(
            json.loads(adapter.format_response("claude", "stop", blk)[1]),
            {"decision": "block", "reason": "fix ticket status"},
        )
        self.assertEqual(
            json.loads(adapter.format_response("codex", "stop", blk)[1]),
            {"decision": "block", "reason": "fix ticket status"},
        )
        self.assertEqual(
            json.loads(adapter.format_response("antigravity", "stop", blk)[1]),
            {"decision": "continue", "reason": "fix ticket status"},
        )
        self.assertEqual(
            json.loads(adapter.format_response("cursor", "stop", blk)[1]),
            {"followup_message": "fix ticket status"},
        )

        # Stop advise preserves system_message across ALL 4 harnesses without forcing continuation loops.
        stop_adv = adapter.HookDecision(action="advise", system_message="advisory warning")
        self.assertEqual(
            json.loads(adapter.format_response("claude", "stop", stop_adv)[1]),
            {"systemMessage": "advisory warning"},
        )
        self.assertEqual(
            json.loads(adapter.format_response("codex", "stop", stop_adv)[1]),
            {"systemMessage": "advisory warning"},
        )
        self.assertEqual(
            json.loads(adapter.format_response("antigravity", "stop", stop_adv)[1]),
            {"decision": "allow", "reason": "advisory warning"},
        )
        self.assertEqual(
            json.loads(adapter.format_response("cursor", "stop", stop_adv)[1]),
            {"user_message": "advisory warning"},
        )

    def test_setup_shared_scripts_tree_installs_lean_hooks_subdir(self):
        setup_mod = _load("bmad_setup_hooks_test", BMAD_SCRIPTS_DIR / "setup.py")
        tree = setup_mod.shared_scripts_tree(BMAD_SCRIPTS_DIR)
        installed_rel = {p.as_posix() for p, _ in tree.files}
        for name in ("adapter.py", "cli.py", "config.py", "engine.py", "sync_hooks.py"):
            self.assertIn(f"hooks/{name}", installed_rel)
        self.assertNotIn("hooks/checks_core.py", installed_rel)


class ConsumerLifecycleEngineTest(unittest.TestCase):
    def setUp(self) -> None:
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("BMAD_HOOKS_", "GIT_", "BMAD_SUBAGENT_"))}
        patcher = mock.patch.dict(os.environ, clean, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_dynamic_plugin_lifecycle_3_layer_stop_and_subagent_bypass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)

            # With zero plugins installed, Stop is a fast allow.
            (root / "app.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
            cfg = config_mod.load_hooks_config(root)["config"]
            ev_no_plug = adapter.parse_event("claude", "stop", {"session_id": "s0", "cwd": str(root)})
            self.assertEqual(engine.run_stop_gate(ev_no_plug, root, cfg, []).action, "allow")

            # Install a dynamic plugin under `_bmad/demo-mod/scripts/hooks/hook_checks_demo.py`.
            plugin_dir = root / "_bmad" / "demo-mod" / "scripts" / "hooks"
            plugin_dir.mkdir(parents=True)
            (plugin_dir / "hook_checks_demo.py").write_text(
                'PLUGIN_NAME = "demo"\n'
                "def on_session_start(event, ctx):\n"
                '    if getattr(event, "source", "") == "compact":\n'
                '        return {"context": ["restored capsule"], "check_id": "demo-resume"}\n'
                "    return {}\n"
                "def on_pre_compact(event, ctx):\n"
                '    return {"context": ["compact:" + ",".join(ctx.get("session_edits") or [])], "check_id": "demo-compact"}\n'
                "def on_stop(event, ctx):\n"
                '    return {"failures": ["demo plugin failure"], "advisories": [], "check_id": "demo-check"}\n',
                encoding="utf-8",
                newline="\n",
            )
            plugins = engine.discover_plugins(root)
            self.assertEqual(len(plugins), 1)

            # SessionStart establishes baseline and injects capsule on compact.
            ev_ss = adapter.parse_event(
                "claude", "session_start", {"session_id": "s1", "cwd": str(root), "source": "compact"}
            )
            res_ss = engine.run_session_start(ev_ss, root, cfg, plugins)
            self.assertEqual(res_ss.action, "advise")
            self.assertEqual(res_ss.additional_context, "restored capsule")

            # PreCompact passes baseline-detected changed files without needing PostToolUse!
            (root / "changed.py").write_text("y = 2\n", encoding="utf-8", newline="\n")
            ev_pc = adapter.parse_event("claude", "pre_compact", {"session_id": "s1", "cwd": str(root)})
            res_pc = engine.run_pre_compact(ev_pc, root, cfg, plugins)
            self.assertEqual(res_pc.action, "advise")
            self.assertIn("changed.py", res_pc.plain_stdout)

            # Active-subagent bypass (Antigravity fullyIdle: false) -> instant allow.
            ev_sub = adapter.parse_event(
                "antigravity",
                "stop",
                {"conversationId": "s-agy", "cwd": str(root), "fullyIdle": False},
            )
            res_sub = engine.run_stop_gate(ev_sub, root, cfg, plugins)
            self.assertEqual(res_sub.action, "allow")
            self.assertEqual(res_sub.check_id, "subagent-active-bypass")

            # 3-layer Stop termination across Antigravity `continuationActive: false` (max_loops=2):
            ev_agy = adapter.parse_event(
                "antigravity",
                "stop",
                {"conversationId": "s-agy", "cwd": str(root), "continuationActive": False, "fullyIdle": True},
            )
            r1 = engine.run_stop_gate(ev_agy, root, cfg, plugins)
            self.assertEqual(r1.action, "block")
            self.assertIn("demo plugin failure", r1.reason)

            # Unchanged tree -> Layer 2 zero-progress circuit breaker allows immediately.
            r1_same = engine.run_stop_gate(ev_agy, root, cfg, plugins)
            self.assertEqual(r1_same.action, "allow")
            self.assertEqual(r1_same.check_id, "unchanged-tree-bypass")

            # Modify file -> Block #2.
            (root / "changed.py").write_text("y = 3\n", encoding="utf-8", newline="\n")
            r2 = engine.run_stop_gate(ev_agy, root, cfg, plugins)
            self.assertEqual(r2.action, "block")

            # Modify file a 3rd time -> max_loops=2 exhausted -> ALLOW with advisory!
            (root / "changed.py").write_text("y = 4\n", encoding="utf-8", newline="\n")
            r3 = engine.run_stop_gate(ev_agy, root, cfg, plugins)
            self.assertEqual(r3.action, "advise")
            self.assertEqual(r3.check_id, "stop-max-loops")

            # Advisory profile downgrades plugin failures to non-blocking advisories.
            (root / "changed.py").write_text("y = 5\n", encoding="utf-8", newline="\n")
            adv_cfg = {**cfg, "profile": "advisory"}
            r_adv = engine.run_stop_gate(ev_agy, root, adv_cfg, plugins)
            self.assertEqual(r_adv.action, "advise")
            self.assertIn("demo plugin failure", r_adv.system_message)

            # Runtime files live under .git/bmad-hooks/, never dirtying working tree!
            self.assertTrue((root / ".git" / "bmad-hooks" / "sessions").is_dir())
            self.assertFalse(any("bmad-hooks" in p for p in engine.git_porcelain_z(root)[1]))

    def test_post_commit_stop_verifies_committed_changes_and_tracks_head_sha(self):
        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)

            seen_scopes: list[list[str]] = []

            class SpyPlugin:
                PLUGIN_NAME = "spy"

                @staticmethod
                def on_stop(event, ctx):
                    seen_scopes.append(list(ctx.get("scoped_paths") or []))
                    marker = root / "app.py"
                    if "BROKEN" in marker.read_text(encoding="utf-8"):
                        return {"failures": ["committed build still broken"], "advisories": [], "check_id": "spy"}
                    return {"failures": [], "advisories": [], "check_id": "spy"}

            cfg = {"profile": "block", "max_loops": 2}
            ev_start = adapter.parse_event(
                "claude", "session_start", {"session_id": "commit-s", "cwd": str(root), "source": "startup"}
            )
            engine.run_session_start(ev_start, root, cfg, [SpyPlugin()])

            rec = engine.load_session_baseline_record(root, "commit-s", "claude")
            self.assertIsNotNone(rec)
            assert rec is not None
            self.assertTrue(rec["head_sha"])
            self.assertIsNotNone(rec["created_at"])

            # Edit and commit locally so `git status --porcelain` is completely empty.
            (root / "app.py").write_text("STATUS = 'BROKEN'\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "app.py"], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "feat: add app"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )
            self.assertEqual(engine.git_porcelain_z(root)[0], "")

            # Stop must NOT short-circuit to allow; it must inspect files committed since baseline.head_sha.
            ev_stop = adapter.parse_event("claude", "stop", {"session_id": "commit-s", "cwd": str(root)})
            res_block = engine.run_stop_gate(ev_stop, root, cfg, [SpyPlugin()])
            self.assertEqual(res_block.action, "block")
            self.assertIn("committed build still broken", res_block.reason)
            self.assertIn("app.py", seen_scopes[-1])

            # Commit a fix -> HEAD changes -> tree_hash changes -> Stop re-evaluates and allows.
            (root / "app.py").write_text("STATUS = 'OK'\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "app.py"], cwd=root, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "fix: resolve app"],
                cwd=root,
                env=git_env,
                check=True,
                capture_output=True,
            )
            res_pass = engine.run_stop_gate(ev_stop, root, cfg, [SpyPlugin()])
            self.assertEqual(res_pass.action, "allow")

    def test_session_start_compact_and_resume_preserve_existing_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)
            cfg = {"profile": "block", "max_loops": 2}

            seen_scopes: list[list[str]] = []

            class ScopeSpy:
                PLUGIN_NAME = "spy"

                @staticmethod
                def on_stop(event, ctx):
                    seen_scopes.append(list(ctx.get("scoped_paths") or []))
                    return {"failures": ["needs plan update"], "advisories": [], "check_id": "spy"}

            # 1. Fresh startup creates baseline on clean repo.
            ev_start = adapter.parse_event(
                "claude", "session_start", {"session_id": "comp-s", "cwd": str(root), "source": "startup"}
            )
            engine.run_session_start(ev_start, root, cfg, [ScopeSpy()])

            # 2. Pre-compaction work dirties plan file.
            plan = root / "_bmad-output" / "story-1-plan.md"
            plan.parent.mkdir(parents=True)
            plan.write_text("---\nstatus: in-progress\n---\n", encoding="utf-8", newline="\n")

            # 3. Compaction and resume must NOT clobber the existing session baseline.
            for src in ("compact", "resume"):
                ev_re = adapter.parse_event(
                    "claude", "session_start", {"session_id": "comp-s", "cwd": str(root), "source": src}
                )
                engine.run_session_start(ev_re, root, cfg, [ScopeSpy()])

            # 4. Post-compaction edit to another file; Stop must STILL include the pre-compaction dirty plan!
            (root / "other.py").write_text("z = 1\n", encoding="utf-8", newline="\n")
            ev_stop = adapter.parse_event("claude", "stop", {"session_id": "comp-s", "cwd": str(root)})
            res = engine.run_stop_gate(ev_stop, root, cfg, [ScopeSpy()])
            self.assertEqual(res.action, "block")
            self.assertIn("_bmad-output/story-1-plan.md", seen_scopes[-1])
            self.assertIn("other.py", seen_scopes[-1])

    def test_plan_only_recognizes_output_toml_and_rejects_root_manifests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertTrue(
                engine._is_plan_or_doc_only(
                    ["_bmad-output/epic-1/tickets/story-1-plan.md", "_bmad-output/epic-1/tickets/tickets.toml"],
                    repo_root=root,
                )
            )
            # Production repo manifests remain non-doc edits.
            self.assertFalse(
                engine._is_plan_or_doc_only(
                    ["pyproject.toml", "_bmad-output/epic-1/tickets/story-1-plan.md"],
                    repo_root=root,
                )
            )
            self.assertFalse(engine._is_plan_or_doc_only(["Cargo.toml"], repo_root=root))

            # Custom configured core.output_folder `.toml` is also recognized.
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "config.toml").write_text(
                '[core]\noutput_folder = "planning-out"\n', encoding="utf-8", newline="\n"
            )
            self.assertTrue(
                engine._is_plan_or_doc_only(
                    ["planning-out/epic-1/tickets/tickets.toml", "planning-out/epic-1/tickets/story-1-plan.md"],
                    repo_root=root,
                )
            )

    def test_malformed_config_and_unknown_profile_fail_safe_to_advisory_with_details(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)
            (root / "app.py").write_text("x = 1\n", encoding="utf-8", newline="\n")

            plugin_dir = root / "_bmad" / "demo-mod" / "scripts" / "hooks"
            plugin_dir.mkdir(parents=True)
            (plugin_dir / "hook_checks_demo.py").write_text(
                'PLUGIN_NAME = "demo"\n'
                "def on_stop(event, ctx):\n"
                '    return {"failures": ["plugin check failed"], "advisories": [], "check_id": "demo"}\n',
                encoding="utf-8",
                newline="\n",
            )
            plugins = engine.discover_plugins(root)

            # Direct engine call with unknown profile typo (e.g. "disabled") fails safe to advisory.
            ev_stop = adapter.parse_event("claude", "stop", {"session_id": "bad-prof", "cwd": str(root)})
            res_unknown = engine.run_stop_gate(ev_stop, root, {"profile": "disabled", "max_loops": 2}, plugins)
            self.assertEqual(res_unknown.action, "advise")
            self.assertEqual(res_unknown.check_id, "config-error")
            self.assertIn("disabled", res_unknown.system_message)
            self.assertIn("plugin check failed", res_unknown.system_message)

            # CLI with malformed TOML in hooks.toml fails safe to advisory across harnesses (never blocks!).
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "hooks.toml").write_text("[hooks\nbroken = \n", encoding="utf-8", newline="\n")
            for harness, expected_key in (
                ("claude", "systemMessage"),
                ("antigravity", "reason"),
                ("cursor", "user_message"),
            ):
                proc = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(HOOKS_DIR / "cli.py"),
                        "--harness",
                        harness,
                        "--event",
                        "stop",
                        "--project-root",
                        str(root),
                    ],
                    input=json.dumps({"session_id": f"bad-toml-{harness}", "cwd": str(root)}),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                out = json.loads(proc.stdout)
                self.assertNotEqual(out.get("decision"), "block")
                self.assertNotEqual(out.get("decision"), "continue")
                self.assertNotIn("followup_message", out)
                self.assertIn("failed to parse TOML", out[expected_key])

            # CLI with unknown profile typo `profile = "disabled"` also fails safe to advisory.
            (custom / "hooks.toml").write_text('[hooks]\nprofile = "disabled"\n', encoding="utf-8", newline="\n")
            proc_typo = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(HOOKS_DIR / "cli.py"),
                    "--harness",
                    "claude",
                    "--event",
                    "stop",
                    "--project-root",
                    str(root),
                ],
                input=json.dumps({"session_id": "bad-typo", "cwd": str(root)}),
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc_typo.returncode, 0, proc_typo.stderr)
            out_typo = json.loads(proc_typo.stdout)
            self.assertNotEqual(out_typo.get("decision"), "block")
            self.assertIn("disabled", out_typo["systemMessage"])


class SetupHooksOfferTest(unittest.TestCase):
    def _make_project(self, base: Path, *, harness_dirs: tuple[str, ...] = ()) -> tuple[Path, Path, Path]:
        project = base / "project"
        project.mkdir(parents=True, exist_ok=True)
        for folder in harness_dirs:
            (project / folder).mkdir(parents=True, exist_ok=True)
        # Keep the skills root outside harness_dirs so tests control detected harnesses independently.
        skills_root = base / "external-skills"
        bmad_skill = skills_root / "bmad"
        shutil.copytree(BMAD_SKILL_DIR, bmad_skill)
        record_dir = skills_root / "bmod-core-tools"
        record_dir.mkdir(parents=True, exist_ok=True)
        (record_dir / "bmod.toml").write_text(
            '[bmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "plugin:demo"\nskills = ["bmad"]\n',
            encoding="utf-8",
            newline="\n",
        )
        return project, bmad_skill, skills_root

    def test_offer_setup_true_when_harness_present_without_config_or_shims_and_current_unaffected(self):
        setup_mod = _load("bmad_setup_hooks_offer_test", BMAD_SCRIPTS_DIR / "setup.py")
        with tempfile.TemporaryDirectory() as tmp:
            project, bmad_skill, skills_root = self._make_project(
                Path(tmp).resolve(), harness_dirs=(".claude", ".agents")
            )
            setup_res = setup_mod.setup(project, bmad_skill, roots=(skills_root,))
            self.assertTrue(setup_res["current"])
            self.assertEqual(
                setup_res["hooks"],
                {
                    "detected_harnesses": ["antigravity", "claude"],
                    "config_exists": False,
                    "synced_harnesses": [],
                    "offer_setup": True,
                },
            )

            status_res = setup_mod.status_report(project, bmad_skill, roots=(skills_root,))
            self.assertTrue(status_res["current"])
            self.assertEqual(status_res["hooks"], setup_res["hooks"])

    def test_offer_setup_false_when_hooks_toml_exists(self):
        setup_mod = _load("bmad_setup_hooks_offer_test", BMAD_SCRIPTS_DIR / "setup.py")
        with tempfile.TemporaryDirectory() as tmp:
            project, bmad_skill, skills_root = self._make_project(Path(tmp).resolve(), harness_dirs=(".claude",))
            setup_mod.setup(project, bmad_skill, roots=(skills_root,))
            (project / "_bmad" / "custom" / "hooks.toml").write_text(
                '[hooks]\nprofile = "off"\n',
                encoding="utf-8",
                newline="\n",
            )
            setup_res = setup_mod.setup(project, bmad_skill, roots=(skills_root,))
            status_res = setup_mod.status_report(project, bmad_skill, roots=(skills_root,))
            expected = {
                "detected_harnesses": ["claude"],
                "config_exists": True,
                "synced_harnesses": [],
                "offer_setup": False,
            }
            self.assertEqual(setup_res["hooks"], expected)
            self.assertEqual(status_res["hooks"], expected)

    def test_offer_setup_false_when_shims_already_synced(self):
        setup_mod = _load("bmad_setup_hooks_offer_test", BMAD_SCRIPTS_DIR / "setup.py")
        with tempfile.TemporaryDirectory() as tmp:
            project, bmad_skill, skills_root = self._make_project(
                Path(tmp).resolve(), harness_dirs=(".claude", ".agents")
            )
            setup_mod.setup(project, bmad_skill, roots=(skills_root,))
            self.assertEqual(
                sync_hooks.main(["--project-root", str(project), "--harnesses", "claude", "--write"]),
                0,
            )

            setup_res = setup_mod.setup(project, bmad_skill, roots=(skills_root,))
            status_res = setup_mod.status_report(project, bmad_skill, roots=(skills_root,))
            expected_partial = {
                "detected_harnesses": ["antigravity", "claude"],
                "config_exists": False,
                "synced_harnesses": ["claude"],
                "offer_setup": False,
            }
            self.assertEqual(setup_res["hooks"], expected_partial)
            self.assertEqual(status_res["hooks"], expected_partial)

            self.assertEqual(sync_hooks.main(["--project-root", str(project), "--write"]), 0)
            status_all = setup_mod.status_report(project, bmad_skill, roots=(skills_root,))
            self.assertEqual(
                status_all["hooks"],
                {
                    "detected_harnesses": ["antigravity", "claude"],
                    "config_exists": False,
                    "synced_harnesses": ["antigravity", "claude"],
                    "offer_setup": False,
                },
            )

    def test_offer_setup_false_when_no_harness_folders_exist(self):
        setup_mod = _load("bmad_setup_hooks_offer_test", BMAD_SCRIPTS_DIR / "setup.py")
        with tempfile.TemporaryDirectory() as tmp:
            project, bmad_skill, skills_root = self._make_project(Path(tmp).resolve(), harness_dirs=())
            setup_res = setup_mod.setup(project, bmad_skill, roots=(skills_root,))
            status_res = setup_mod.status_report(project, bmad_skill, roots=(skills_root,))
            expected = {
                "detected_harnesses": [],
                "config_exists": False,
                "synced_harnesses": [],
                "offer_setup": False,
            }
            self.assertEqual(setup_res["hooks"], expected)
            self.assertEqual(status_res["hooks"], expected)


if __name__ == "__main__":
    unittest.main()
