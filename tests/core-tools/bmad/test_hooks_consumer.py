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


def _isolated_git_env(xdg_dir: Path | None = None) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "BMAD_HOOKS_", "BMAD_SUBAGENT_", "ANTIGRAVITY_", "CODEX_", "CURSOR_"))
        and k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_PROJECT_DIR", "XDG_CONFIG_HOME")
    }
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    if xdg_dir is not None:
        env["XDG_CONFIG_HOME"] = str(xdg_dir)
    return env


def _init_git_repo(root: Path, *, xdg_dir: Path | None = None) -> dict[str, str]:
    env = _isolated_git_env(xdg_dir)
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
    return env


class ConsumerConfigAndProfilesTest(unittest.TestCase):
    def setUp(self) -> None:
        clean = _isolated_git_env()
        patcher = mock.patch.dict(os.environ, clean, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_profiles_defaults_layer_merge_and_plugin_subtables(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)

            # Default without hooks.toml -> advisory profile, 3 top-level keys only.
            default_res = config_mod.load_hooks_config(root)
            self.assertTrue(default_res["ok"])
            self.assertEqual(default_res["config"]["profile"], "advisory")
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

    def test_config_cli_serializes_toml_dates_and_validates_plugin_subtables(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            plugin_dir = root / "_bmad" / "demo-mod" / "scripts" / "hooks"
            plugin_dir.mkdir(parents=True)
            (plugin_dir / "hook_checks_demo.py").write_text(
                'PLUGIN_NAME = "demo"\n'
                "def validate_config(table):\n"
                "    errs = []\n"
                '    if table.get("mode") not in (None, "block", "advisory", "off"):\n'
                "        errs.append(f\"hooks.demo.mode: invalid {table.get('mode')!r}\")\n"
                "    return errs\n",
                encoding="utf-8",
                newline="\n",
            )
            # Valid TOML date in plugin sub-table serializes cleanly without TypeError (CR-59).
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\n\n[hooks.demo]\nmode = "block"\nexpires = 2026-12-31\n',
                encoding="utf-8",
                newline="\n",
            )
            proc_ok = subprocess.run(
                [sys.executable, "-B", str(HOOKS_DIR / "config.py"), "--project-root", str(root), "--check"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
            parsed = json.loads(proc_ok.stdout)
            self.assertTrue(parsed["ok"])
            self.assertEqual(parsed["config"]["demo"]["expires"], "2026-12-31")

            # Invalid plugin sub-table setting fails `--check` via plugin's `validate_config` (B15).
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\n\n[hooks.demo]\nmode = "blcok"\n',
                encoding="utf-8",
                newline="\n",
            )
            proc_bad = subprocess.run(
                [sys.executable, "-B", str(HOOKS_DIR / "config.py"), "--project-root", str(root), "--check"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc_bad.returncode, 1)
            bad_parsed = json.loads(proc_bad.stdout)
            self.assertFalse(bad_parsed["ok"])
            self.assertTrue(any("hooks.demo.mode" in e for e in bad_parsed["errors"]))


class ConsumerAdapterAndSyncTest(unittest.TestCase):
    def setUp(self) -> None:
        clean = _isolated_git_env()
        patcher = mock.patch.dict(os.environ, clean, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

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

    def test_cli_pep723_declares_pyyaml_and_shims_resolve_cached_pyyaml(self):
        cli_text = (HOOKS_DIR / "cli.py").read_text(encoding="utf-8-sig")
        self.assertIn('dependencies = ["pyyaml>=6.0.2,<7"]', cli_text)
        for harness in ("claude", "antigravity", "codex", "cursor"):
            cmd = sync_hooks._cmd(harness, "stop")
            self.assertIn('--with "pyyaml>=6.0.2,<7"', cmd)
            self.assertNotIn("--no-cache", cmd)
            self.assertIn("--git-common-dir", cmd)
            self.assertIn(sync_hooks.BMAD_COMMAND_MARKER, cmd)

        # Corrupt UTF-8 bytes in pyvenv.cfg return False instead of raising UnicodeError (CR-63).
        with tempfile.TemporaryDirectory() as tmp:
            venv = Path(tmp) / ".venv"
            venv.mkdir()
            (venv / "pyvenv.cfg").write_bytes(b"\xff\xfe\x80invalid")
            self.assertFalse(cli._venv_abi_matches(venv))

    def test_deselected_harnesses_stripped_and_invalid_config_or_json_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\nharnesses = ["claude", "cursor"]\n',
                encoding="utf-8",
                newline="\n",
            )
            # Pre-seed a user-owned Cursor hook so we verify stripping preserves user entries.
            (root / ".cursor").mkdir()
            (root / ".cursor" / "hooks.json").write_text(
                json.dumps({"version": 1, "hooks": {"stop": [{"command": "echo user-cursor-stop"}]}}) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--write"]), 0)
            self.assertTrue((root / ".claude" / "settings.json").is_file())
            self.assertTrue((root / ".cursor" / "hooks.json").is_file())

            # Narrow harnesses to ["claude"] -> --check flags stale cursor hooks, --write strips only BMAD entries (B3).
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\nharnesses = ["claude"]\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--check"]), 1)
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--write"]), 0)
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--check"]), 0)
            cursor_after = json.loads((root / ".cursor" / "hooks.json").read_text(encoding="utf-8-sig"))
            self.assertEqual(cursor_after["hooks"], {"stop": [{"command": "echo user-cursor-stop"}]})
            self.assertFalse((root / ".codex" / "hooks.json").exists())
            self.assertFalse((root / ".agents" / "hooks.json").exists())

            # Invalid hooks.toml exits non-zero from sync_hooks.py (B17 / CR-57).
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\nharnesses = ["curosr"]\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--write"]), 1)
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--check"]), 1)

            # Non-object JSON array in platform config is rejected without overwriting (B17 / CR-58).
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\nharnesses = ["claude"]\n',
                encoding="utf-8",
                newline="\n",
            )
            (root / ".claude" / "settings.json").write_text("[]\n", encoding="utf-8", newline="\n")
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--write"]), 1)
            self.assertEqual((root / ".claude" / "settings.json").read_text(encoding="utf-8"), "[]\n")

    def test_cursor_dedup_preserves_pre_compact_unconfigured_events_and_handles_bad_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(
                sync_hooks.main(["--project-root", str(root), "--harnesses", "claude", "cursor", "--write"]),
                0,
            )
            env = {"CURSOR_VERSION": "2.1.0"}
            # Cursor has sessionStart & stop, NOT preCompact -> never drop Claude PreCompact (B16 / CR-21).
            self.assertTrue(adapter.should_dedup_cursor_claude("claude", root, env, event="session_start"))
            self.assertTrue(adapter.should_dedup_cursor_claude("claude", root, env, event="stop"))
            self.assertFalse(adapter.should_dedup_cursor_claude("claude", root, env, event="pre_compact"))

            # If `.cursor/hooks.json` only configures `sessionStart`, do NOT suppress `stop`.
            (root / ".cursor" / "hooks.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "hooks": {
                            "sessionStart": [
                                {"command": "uv run _bmad/scripts/hooks/cli.py --harness cursor --event session_start"}
                            ]
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )
            self.assertTrue(adapter.should_dedup_cursor_claude("claude", root, env, event="session_start"))
            self.assertFalse(adapter.should_dedup_cursor_claude("claude", root, env, event="stop"))

            # Invalid UTF-8 bytes in `.cursor/hooks.json` fail open to False (CR-69).
            (root / ".cursor" / "hooks.json").write_bytes(b"\xff\xfe\x80")
            self.assertFalse(adapter.should_dedup_cursor_claude("claude", root, env, event="stop"))


class ConsumerLifecycleEngineTest(unittest.TestCase):
    def setUp(self) -> None:
        clean = _isolated_git_env()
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
            block_cfg = {**cfg, "profile": "block"}
            ev_agy = adapter.parse_event(
                "antigravity",
                "stop",
                {"conversationId": "s-agy", "cwd": str(root), "continuationActive": False, "fullyIdle": True},
            )
            r1 = engine.run_stop_gate(ev_agy, root, block_cfg, plugins)
            self.assertEqual(r1.action, "block")
            self.assertIn("demo plugin failure", r1.reason)

            # Unchanged tree -> Layer 2 zero-progress circuit breaker allows immediately.
            r1_same = engine.run_stop_gate(ev_agy, root, block_cfg, plugins)
            self.assertEqual(r1_same.action, "allow")
            self.assertEqual(r1_same.check_id, "unchanged-tree-bypass")

            # Modify file -> Block #2.
            (root / "changed.py").write_text("y = 3\n", encoding="utf-8", newline="\n")
            r2 = engine.run_stop_gate(ev_agy, root, block_cfg, plugins)
            self.assertEqual(r2.action, "block")

            # Modify file a 3rd time -> max_loops=2 exhausted -> ALLOW with advisory!
            (root / "changed.py").write_text("y = 4\n", encoding="utf-8", newline="\n")
            r3 = engine.run_stop_gate(ev_agy, root, block_cfg, plugins)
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
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            root.mkdir()
            xdg = base / "xdg"
            xdg.mkdir()
            git_env = _init_git_repo(root, xdg_dir=xdg)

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

    def test_linked_worktree_bmad_lookup_keeps_git_scoped_to_active_worktree(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            main_repo = base / "main-repo"
            main_repo.mkdir()
            xdg = base / "xdg"
            xdg.mkdir()
            git_env = _init_git_repo(main_repo, xdg_dir=xdg)

            # Install consumer hook scripts, config, and a demo plugin ONLY in main_repo/_bmad/.
            shutil.copytree(HOOKS_DIR, main_repo / "_bmad" / "scripts" / "hooks")
            shutil.copy2(BMAD_SCRIPTS_DIR / "config_utils.py", main_repo / "_bmad" / "scripts" / "config_utils.py")
            custom = main_repo / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "block"\nmax_loops = 3\n', encoding="utf-8", newline="\n"
            )
            (custom / "hooks.user.toml").write_text(
                '[hooks]\nharnesses = ["claude", "antigravity", "codex", "cursor"]\n',
                encoding="utf-8",
                newline="\n",
            )
            plugin_dir = main_repo / "_bmad" / "demo-mod" / "scripts" / "hooks"
            plugin_dir.mkdir(parents=True)
            (plugin_dir / "hook_checks_demo.py").write_text(
                'PLUGIN_NAME = "demo"\n'
                "def on_stop(event, ctx):\n"
                '    scoped = ",".join(ctx.get("scoped_paths") or [])\n'
                '    return {"failures": [f"wt-failure:{scoped}"], "advisories": [], "check_id": "demo-wt"}\n',
                encoding="utf-8",
                newline="\n",
            )

            # Create BOTH a sibling linked worktree AND a nested linked worktree (neither has `_bmad/`).
            wt_dir = base / "linked-wt"
            nested_wt = main_repo / ".worktrees" / "nested-wt"
            nested_wt.parent.mkdir(parents=True)
            subprocess.run(
                ["git", "worktree", "add", "-q", "-b", "feat/wt", str(wt_dir)],
                cwd=main_repo,
                env=git_env,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "worktree", "add", "-q", "-b", "feat/nested", str(nested_wt)],
                cwd=main_repo,
                env=git_env,
                check=True,
                capture_output=True,
            )
            self.assertFalse((wt_dir / "_bmad").exists())
            self.assertFalse((nested_wt / "_bmad").exists())

            # find_project_root stays scoped to the active worktree (even when nested inside main_repo!).
            self.assertEqual(engine.find_project_root(wt_dir).resolve(), wt_dir.resolve())
            self.assertEqual(engine.find_project_root(nested_wt).resolve(), nested_wt.resolve())

            # Config & plugins fall back to main_repo/_bmad/ via commondir / git-common-dir.
            cfg_res = config_mod.load_hooks_config(wt_dir)
            self.assertTrue(cfg_res["ok"], cfg_res["errors"])
            self.assertEqual(cfg_res["config"]["max_loops"], 3)
            plugins = engine.discover_plugins(wt_dir)
            self.assertEqual(len(plugins), 1)
            self.assertEqual(getattr(plugins[0], "PLUGIN_NAME", ""), "demo")

            # Dirty a file ONLY in main_repo and a different file ONLY in wt_dir -> Stop in wt_dir sees ONLY wt_dir!
            (main_repo / "main_only.py").write_text("m = 1\n", encoding="utf-8", newline="\n")
            (wt_dir / "wt_only.py").write_text("w = 1\n", encoding="utf-8", newline="\n")
            ev_stop = adapter.parse_event("claude", "stop", {"session_id": "wt-s", "cwd": str(wt_dir)})
            res = engine.run_stop_gate(ev_stop, wt_dir, cfg_res["config"], plugins)
            self.assertEqual(res.action, "block")
            self.assertIn("wt_only.py", res.reason)
            self.assertNotIn("main_only.py", res.reason)

            # Verify generated shim command executes from a linked-worktree subdirectory & `.agents/` (B2).
            (wt_dir / ".agents").mkdir()
            (wt_dir / "sub").mkdir()
            for harness, run_cwd, payload in (
                ("claude", wt_dir / "sub", {"session_id": "wt-cli-cl", "cwd": str(wt_dir)}),
                ("antigravity", wt_dir / ".agents", {"conversationId": "wt-cli-ag", "workspacePaths": [str(wt_dir)]}),
            ):
                with self.subTest(harness=harness):
                    cmd = sync_hooks._cmd(harness, "stop")
                    proc = subprocess.run(
                        cmd,
                        shell=True,
                        cwd=run_cwd,
                        env=git_env,
                        input=json.dumps(payload),
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                    )
                    self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
                    out = json.loads(proc.stdout)
                    self.assertIn("wt_only.py", out.get("reason", ""))
                    self.assertNotIn("main_only.py", out.get("reason", ""))

    def test_deselected_harness_skipped_at_runtime_and_policy_change_busts_stop_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)
            (root / "app.py").write_text("x = 1\n", encoding="utf-8", newline="\n")

            class FailPlugin:
                PLUGIN_NAME = "demo"

                @staticmethod
                def on_session_start(event, ctx):
                    return {"context": ["note"], "check_id": "demo-ss"}

                @staticmethod
                def on_pre_compact(event, ctx):
                    return {"context": ["compact"], "check_id": "demo-pc"}

                @staticmethod
                def on_stop(event, ctx):
                    return {"failures": ["must fix"], "advisories": [], "check_id": "demo-stop"}

            plugins = [FailPlugin()]
            only_claude = {"profile": "block", "harnesses": ["claude"], "max_loops": 2}
            # Deselected cursor harness is skipped across all lifecycle events (B3).
            for ev_name, fn in (
                ("session_start", engine.run_session_start),
                ("pre_compact", engine.run_pre_compact),
                ("stop", engine.run_stop_gate),
            ):
                ev = adapter.parse_event("cursor", ev_name, {"conversation_id": "c-off", "cwd": str(root)})
                res = fn(ev, root, only_claude, plugins)
                self.assertEqual(res.action, "allow")
                self.assertEqual(res.check_id, "harness-deselected")

            # B13: Switching profile from advisory -> block on the exact same tree MUST bust Stop cache!
            ev_stop = adapter.parse_event("claude", "stop", {"session_id": "pol-s", "cwd": str(root)})
            res_adv = engine.run_stop_gate(ev_stop, root, {"profile": "advisory", "max_loops": 2}, plugins)
            self.assertEqual(res_adv.action, "advise")
            # Second advisory call hits unchanged-tree-bypass.
            res_adv_cached = engine.run_stop_gate(ev_stop, root, {"profile": "advisory", "max_loops": 2}, plugins)
            self.assertEqual(res_adv_cached.check_id, "unchanged-tree-bypass")
            # Switching to block (without editing any tracked file) invalidates cache and blocks!
            res_block = engine.run_stop_gate(ev_stop, root, {"profile": "block", "max_loops": 2}, plugins)
            self.assertEqual(res_block.action, "block")
            self.assertIn("must fix", res_block.reason)

            # Switching a plugin sub-table option also invalidates the cache hash.
            res_plugin_cfg = engine.run_stop_gate(
                ev_stop, root, {"profile": "block", "max_loops": 2, "demo": {"mode": "strict"}}, plugins
            )
            self.assertEqual(res_plugin_cfg.action, "block")

    def test_stop_fails_open_when_state_unwritable_and_resets_blocks_on_clean_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)
            (root / "app.py").write_text("x = 1\n", encoding="utf-8", newline="\n")

            class FailPlugin:
                PLUGIN_NAME = "demo"

                @staticmethod
                def on_stop(event, ctx):
                    return {"failures": ["still broken"], "advisories": [], "check_id": "demo-stop"}

            cfg = {"profile": "block", "max_loops": 2}
            ev_stop = adapter.parse_event("claude", "stop", {"session_id": "rw-s", "cwd": str(root)})

            # B14: When save_session_state returns False, fail open with advise instead of risking unbounded block loops.
            with mock.patch.object(engine, "save_session_state", return_value=False):
                res_unwritable = engine.run_stop_gate(ev_stop, root, cfg, [FailPlugin()])
                self.assertEqual(res_unwritable.action, "advise")
                self.assertEqual(res_unwritable.check_id, "stop-state-unwritable")
                self.assertIn("still broken", res_unwritable.system_message)

            # B20: Block once, revert edit (clean Stop resets consecutive_blocks), then later edits get full max_loops=2!
            r1 = engine.run_stop_gate(ev_stop, root, cfg, [FailPlugin()])
            self.assertEqual(r1.action, "block")
            self.assertEqual(engine.load_session_state(root, "rw-s", "claude").get("consecutive_blocks"), 1)

            (root / "app.py").unlink()
            r_clean = engine.run_stop_gate(ev_stop, root, cfg, [FailPlugin()])
            self.assertEqual(r_clean.action, "allow")
            self.assertEqual(engine.load_session_state(root, "rw-s", "claude").get("consecutive_blocks"), 0)

            (root / "app.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
            self.assertEqual(engine.run_stop_gate(ev_stop, root, cfg, [FailPlugin()]).action, "block")
            (root / "app.py").write_text("x = 3\n", encoding="utf-8", newline="\n")
            self.assertEqual(engine.run_stop_gate(ev_stop, root, cfg, [FailPlugin()]).action, "block")
            (root / "app.py").write_text("x = 4\n", encoding="utf-8", newline="\n")
            r_cap = engine.run_stop_gate(ev_stop, root, cfg, [FailPlugin()])
            self.assertEqual(r_cap.action, "advise")
            self.assertEqual(r_cap.check_id, "stop-max-loops")

    def test_unborn_branch_git_committed_since_retains_all_commits_and_bmad_workspace_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            xdg = base / "xdg"
            xdg.mkdir()
            git_env = _isolated_git_env(xdg)

            # B18: Unborn branch (baseline_head == "") retains commit 1 files even after commit 2 lands.
            unborn = base / "unborn"
            unborn.mkdir()
            for cmd in (
                ["git", "init", "-q", "-b", "feat/new"],
                ["git", "config", "user.email", "test@example.com"],
                ["git", "config", "user.name", "Test"],
                ["git", "config", "commit.gpgsign", "false"],
            ):
                subprocess.run(cmd, cwd=unborn, env=git_env, check=True, capture_output=True)
            self.assertEqual(engine.git_head_sha(unborn), "")

            (unborn / "first.py").write_text("a = 1\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "first.py"], cwd=unborn, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "feat: first"],
                cwd=unborn,
                env=git_env,
                check=True,
                capture_output=True,
            )
            (unborn / "second.py").write_text("b = 2\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "second.py"], cwd=unborn, env=git_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "feat: second"],
                cwd=unborn,
                env=git_env,
                check=True,
                capture_output=True,
            )
            head = engine.git_head_sha(unborn)
            committed = engine.git_committed_since(unborn, "", head)
            self.assertEqual(set(committed), {"first.py", "second.py"})

            # B12: `git config bmad.workspace` resolves workspace `core.output_folder` in engine._resolve_core_output_dir.
            ws = base / "workspace"
            (ws / "_bmad").mkdir(parents=True)
            (ws / "_bmad" / "config.toml").write_text(
                '[core]\noutput_folder = "shared-output"\n', encoding="utf-8", newline="\n"
            )
            subprocess.run(
                ["git", "config", "--local", "bmad.workspace", str(ws)],
                cwd=unborn,
                env=git_env,
                check=True,
                capture_output=True,
            )
            resolved_out = engine._resolve_core_output_dir(unborn)
            self.assertEqual(resolved_out.resolve(), (ws / "shared-output").resolve())
            self.assertTrue(
                engine._is_plan_or_doc_only(
                    [(ws / "shared-output" / "epic-1" / "tickets.toml").as_posix()],
                    repo_root=unborn,
                )
            )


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

    def test_detect_harnesses_avoids_agents_false_positive_and_empty_scaffolding_and_preserves_json_style(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Shared `.agents/skills/` + `.cursor/` must detect ONLY cursor (never Antigravity).
            (root / ".agents" / "skills" / "bmad").mkdir(parents=True)
            (root / ".cursor").mkdir()
            self.assertEqual(sync_hooks.detect_harnesses(root, env={}), ["cursor"])
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--write"]), 0)
            self.assertTrue((root / ".cursor" / "hooks.json").is_file())
            self.assertFalse((root / ".agents" / "hooks.json").exists())

            # Antigravity is detected by `.gemini/` or `.agent/` or existing `.agents/hooks.json`.
            (root / ".gemini").mkdir()
            self.assertEqual(sync_hooks.detect_harnesses(root, env={}), ["antigravity", "cursor"])

        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp)
            # No markers and no env -> empty list; `--write` creates zero dot-folders.
            self.assertEqual(sync_hooks.detect_harnesses(empty, env={}), [])
            with mock.patch.dict(os.environ, _isolated_git_env(), clear=True):
                self.assertEqual(sync_hooks.main(["--project-root", str(empty), "--write"]), 0)
            for folder in (".claude", ".agents", ".codex", ".cursor"):
                self.assertFalse((empty / folder).exists(), f"unexpected folder created: {folder}")

            # No markers with running harness env var -> falls back to only that harness.
            self.assertEqual(sync_hooks.detect_harnesses(empty, env={"CLAUDECODE": "1"}), ["claude"])
            self.assertEqual(sync_hooks.detect_harnesses(empty, env={"ANTIGRAVITY_CLI": "1"}), ["antigravity"])

        with tempfile.TemporaryDirectory() as tmp:
            win_root = Path(tmp)
            (win_root / ".claude").mkdir()
            settings = win_root / ".claude" / "settings.json"
            original = b'\xef\xbb\xbf{\r\n\t"theme": "dark"\r\n}\r\n'
            settings.write_bytes(original)
            self.assertEqual(sync_hooks.main(["--project-root", str(win_root), "--harnesses", "claude", "--write"]), 0)
            updated = settings.read_bytes()
            self.assertTrue(updated.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM must be preserved")
            self.assertIn(b"\r\n", updated, "CRLF line endings must be preserved")
            self.assertNotIn(b"\n", updated.replace(b"\r\n", b""), "must not mix LF into CRLF file")
            self.assertIn(b'\r\n\t"hooks":', updated, "tab indentation must be preserved")
            # `--check` passes cleanly on the preserved CRLF/tab/BOM file.
            self.assertEqual(sync_hooks.main(["--project-root", str(win_root), "--harnesses", "claude", "--check"]), 0)

    def test_offer_setup_true_when_harness_present_without_config_or_shims_and_current_unaffected(self):
        setup_mod = _load("bmad_setup_hooks_offer_test", BMAD_SCRIPTS_DIR / "setup.py")
        with mock.patch.dict(os.environ, _isolated_git_env(), clear=True):
            with tempfile.TemporaryDirectory() as tmp:
                project, bmad_skill, skills_root = self._make_project(
                    Path(tmp).resolve(), harness_dirs=(".claude", ".gemini")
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
        with mock.patch.dict(os.environ, _isolated_git_env(), clear=True):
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
        with mock.patch.dict(os.environ, _isolated_git_env(), clear=True):
            with tempfile.TemporaryDirectory() as tmp:
                project, bmad_skill, skills_root = self._make_project(
                    Path(tmp).resolve(), harness_dirs=(".claude", ".gemini")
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
        with mock.patch.dict(os.environ, _isolated_git_env(), clear=True):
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

    def test_sync_ignores_user_harnesses_subdir_git_paths_and_uncached_advisory_or_plugin_error(self):
        with mock.patch.dict(os.environ, _isolated_git_env(), clear=True):
            self._run_sync_subdir_and_cache_checks()

    def _run_sync_subdir_and_cache_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. Personal `hooks.user.toml` narrowing harnesses must NOT strip shared team shims.
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "advisory"\nharnesses = ["claude", "cursor"]\n',
                encoding="utf-8",
                newline="\n",
            )
            (custom / "hooks.user.toml").write_text(
                '[hooks]\nharnesses = ["claude"]\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--write"]), 0)
            self.assertTrue((root / ".claude" / "settings.json").is_file())
            self.assertTrue((root / ".cursor" / "hooks.json").is_file())
            # Running again keeps Cursor shim intact and `--check` stays clean.
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--check"]), 0)

        # 2. Subdirectory BMad project resolves Git status and committed paths relative to `repo/sub`.
        with tempfile.TemporaryDirectory() as tmp:
            git_top = Path(tmp)
            env = _init_git_repo(git_top)
            sub = git_top / "sub"
            sub.mkdir()
            (git_top / "outside.py").write_text("o = 1\n", encoding="utf-8", newline="\n")
            (sub / "inside.py").write_text("v = 1\n", encoding="utf-8", newline="\n")
            snaps_before = engine.snapshot_dirty_fingerprints(sub)
            self.assertIn("inside.py", snaps_before)
            self.assertNotIn("outside.py", snaps_before)
            self.assertNotEqual(snaps_before["inside.py"], "missing")
            # Editing the already-untracked file inside `sub` changes its fingerprint and puts it in session scope.
            (sub / "inside.py").write_text("v = 2\n", encoding="utf-8", newline="\n")
            changed = engine.detect_changed_since_baseline(sub, snaps_before)
            self.assertEqual(changed, ["inside.py"])
            # Committing files at top-level and inside `sub` returns only `sub`-relative paths.
            base_head = engine.git_head_sha(sub)
            subprocess.run(["git", "add", "."], cwd=git_top, env=env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "feat: sub"],
                cwd=git_top,
                env=env,
                check=True,
                capture_output=True,
            )
            new_head = engine.git_head_sha(sub)
            self.assertEqual(engine.git_committed_since(sub, base_head, new_head), ["inside.py"])

        # 3. Neither a throwing plugin nor an advisory Stop caches `last_passed_hash`.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)
            cfg = {"profile": "block", "max_loops": 2}
            ev_start = adapter.parse_event("claude", "session_start", {"session_id": "s-cache", "cwd": str(root)})
            engine.run_session_start(ev_start, root, cfg, [])
            (root / "work.py").write_text("a = 1\n", encoding="utf-8", newline="\n")

            state_box = {"mode": "crash"}

            class FlakyPlugin:
                PLUGIN_NAME = "flaky"

                @staticmethod
                def cache_key(_event, _ctx):
                    # Mode transition changes the plugin cache key; crash vs block shares key to prove crashes never cache.
                    return {"mode": "advise" if state_box["mode"] == "advise" else "enforce"}

                @staticmethod
                def on_stop(_event, _ctx):
                    if state_box["mode"] == "crash":
                        raise RuntimeError("transient error")
                    if state_box["mode"] == "advise":
                        return {"failures": [], "advisories": ["interactive pause"], "check_id": "flaky"}
                    return {"failures": ["must block now"], "advisories": [], "check_id": "flaky"}

            ev_stop = adapter.parse_event("claude", "stop", {"session_id": "s-cache", "cwd": str(root)})
            # Crash fails open WITHOUT caching pass (same `enforce` cache_key as subsequent block!).
            r_crash = engine.run_stop_gate(ev_stop, root, cfg, [FlakyPlugin])
            self.assertEqual(r_crash.action, "allow")
            # Switching to block on the exact same tree and cache_key MUST block (proving crash was not cached).
            state_box["mode"] = "block"
            r_block_after_crash = engine.run_stop_gate(ev_stop, root, cfg, [FlakyPlugin])
            self.assertEqual(r_block_after_crash.action, "block")
            # Advisory mode has its own cache_key and runs cleanly.
            state_box["mode"] = "advise"
            r_adv = engine.run_stop_gate(ev_stop, root, cfg, [FlakyPlugin])
            self.assertEqual(r_adv.action, "advise")
            # Switching back to block busts the advisory cache via `cache_key` (fresh session_id without prior block hash).
            ev_stop2 = adapter.parse_event("claude", "stop", {"session_id": "s-cache-2", "cwd": str(root)})
            engine.run_session_start(
                adapter.parse_event("claude", "session_start", {"session_id": "s-cache-2", "cwd": str(root)}),
                root,
                cfg,
                [],
            )
            (root / "work.py").write_text("a = 2\n", encoding="utf-8", newline="\n")
            state_box["mode"] = "advise"
            self.assertEqual(engine.run_stop_gate(ev_stop2, root, cfg, [FlakyPlugin]).action, "advise")
            state_box["mode"] = "block"
            r_block = engine.run_stop_gate(ev_stop2, root, cfg, [FlakyPlugin])
            self.assertEqual(r_block.action, "block")
            self.assertIn("must block now", r_block.reason)


if __name__ == "__main__":
    unittest.main()
