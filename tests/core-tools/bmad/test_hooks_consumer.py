#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Comprehensive tests for the consumer offline polyglot hooks engine under skills/core-tools/bmad/scripts/hooks/."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
HOOKS_DIR = REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts" / "hooks"
BMAD_SCRIPTS_DIR = REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts"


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
checks_core = _load("consumer_hooks_checks", HOOKS_DIR / "checks_core.py")
sync_hooks = _load("consumer_hooks_sync", HOOKS_DIR / "sync_hooks.py")
cli = _load("consumer_hooks_cli", HOOKS_DIR / "cli.py")


def _init_git_repo(root: Path) -> None:
    for cmd in (
        ["git", "init", "-q", "-b", "feat/demo"],
        ["git", "config", "user.email", "test@example.com"],
        ["git", "config", "user.name", "Test"],
        ["git", "config", "commit.gpgsign", "false"],
    ):
        subprocess.run(cmd, cwd=root, check=True, capture_output=True)
    (root / "README.md").write_text("# demo\n", encoding="utf-8", newline="\n")
    subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-q", "--no-verify", "-m", "chore: init"], cwd=root, check=True, capture_output=True
    )


class ConsumerConfigAndProfilesTest(unittest.TestCase):
    def setUp(self) -> None:
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("BMAD_HOOKS_", "GIT_"))}
        patcher = mock.patch.dict(os.environ, clean, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_profiles_defaults_and_layer_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)

            # Default without hooks.toml -> standard profile.
            default_res = config_mod.load_hooks_config(root)
            self.assertTrue(default_res["ok"])
            self.assertEqual(default_res["config"]["profile"], "standard")
            self.assertEqual(default_res["config"]["stop"]["max_loops"], 2)
            self.assertEqual(default_res["config"]["quality"]["typecheck_mode"], "advisory")

            # Strict profile escalates max_loops=3 and typecheck_mode=block.
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "strict"\n\n'
                '[[hooks.checks]]\nid = "lint"\nkind = "lint"\nmode = "block"\nfilter = "diff_hunks"\n'
                'extensions = [".py"]\ncmd = ["ruff", "check", "{files}"]\ntimeout_secs = 10\n',
                encoding="utf-8",
                newline="\n",
            )
            strict_res = config_mod.load_hooks_config(root)
            self.assertTrue(strict_res["ok"], strict_res["errors"])
            self.assertEqual(strict_res["config"]["stop"]["max_loops"], 3)
            self.assertEqual(strict_res["config"]["quality"]["typecheck_mode"], "block")

            # Personal hooks.user.toml overrides profile & merges [[hooks.checks]] by `id`.
            (custom / "hooks.user.toml").write_text(
                '[hooks]\nprofile = "light"\nskip = ["linter_configs"]\n\n'
                '[[hooks.checks]]\nid = "lint"\nmode = "advisory"\n',
                encoding="utf-8",
                newline="\n",
            )
            merged = config_mod.load_hooks_config(root)
            self.assertTrue(merged["ok"], merged["errors"])
            self.assertEqual(merged["config"]["profile"], "light")
            self.assertEqual(merged["config"]["stop"]["max_loops"], 1)
            self.assertIn("linter_configs", merged["config"]["skip"])
            self.assertEqual(len(merged["config"]["checks"]), 1)
            self.assertEqual(merged["config"]["checks"][0]["mode"], "advisory")
            self.assertEqual(merged["config"]["checks"][0]["cmd"], ["ruff", "check", "{files}"])

            # Off profile disables checks.
            (custom / "hooks.user.toml").write_text('[hooks]\nprofile = "off"\n', encoding="utf-8", newline="\n")
            off_res = config_mod.load_hooks_config(root)
            self.assertTrue(off_res["ok"])
            self.assertEqual(off_res["config"]["stop"]["max_loops"], 0)

    def test_rejects_booleans_and_invalid_enums(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "standard"\n\n[hooks.safety]\nno_verify = true\n\n[hooks.quality]\n'
                'suppression_guard = "maybe"\n',
                encoding="utf-8",
                newline="\n",
            )
            res = config_mod.load_hooks_config(root)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("boolean", joined)
            self.assertIn("suppression_guard", joined)

            # CLI --check exits non-zero on invalid config.
            proc = subprocess.run(
                [sys.executable, "-B", str(HOOKS_DIR / "config.py"), "--project-root", str(root), "--check"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 1)


class ConsumerAdapterAndSyncTest(unittest.TestCase):
    def test_cursor_dedup_and_codex_cursor_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Sync static shims for all 4 harnesses.
            rc = sync_hooks.main(["--project-root", str(root), "--write"])
            self.assertEqual(rc, 0)
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--check"]), 0)

            # Cursor dedup triggers for --harness claude when CURSOR_PROJECT_DIR or CURSOR_VERSION is set.
            self.assertTrue(adapter.should_dedup_cursor_claude("claude", root, {"CURSOR_PROJECT_DIR": str(root)}))
            self.assertTrue(adapter.should_dedup_cursor_claude("claude", root, {"CURSOR_VERSION": "2.1.0"}))
            self.assertFalse(adapter.should_dedup_cursor_claude("cursor", root, {"CURSOR_VERSION": "2.1.0"}))
            self.assertFalse(adapter.should_dedup_cursor_claude("claude", root, {}))

            # Codex SessionStart & PostToolUse emit model-visible hookSpecificOutput.additionalContext.
            dec = adapter.HookDecision(action="advise", additional_context="active capsule")
            _, ss_out, _ = adapter.format_response("codex", "session_start", dec)
            self.assertEqual(
                json.loads(ss_out),
                {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "active capsule"}},
            )
            _, pt_out, _ = adapter.format_response("codex", "post_tool_use", dec)
            self.assertEqual(
                json.loads(pt_out),
                {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "active capsule"}},
            )

            # Cursor postToolUse emits additional_context (not silent afterFileEdit).
            _, cur_out, _ = adapter.format_response("cursor", "post_tool_use", dec)
            self.assertEqual(json.loads(cur_out), {"additional_context": "active capsule"})
            cursor_cfg = json.loads((root / ".cursor" / "hooks.json").read_text(encoding="utf-8-sig"))
            self.assertIn("postToolUse", cursor_cfg["hooks"])
            self.assertNotIn("afterFileEdit", cursor_cfg["hooks"])

            # Codex static shim stays byte-identical after editing hooks.toml (preserving trusted_hash!).
            codex_before = (root / ".codex" / "hooks.json").read_text(encoding="utf-8")
            (root / "_bmad" / "custom").mkdir(parents=True)
            (root / "_bmad" / "custom" / "hooks.toml").write_text(
                '[hooks]\nprofile = "strict"\n', encoding="utf-8", newline="\n"
            )
            self.assertEqual(sync_hooks.main(["--project-root", str(root), "--write"]), 0)
            codex_after = (root / ".codex" / "hooks.json").read_text(encoding="utf-8")
            self.assertEqual(codex_before, codex_after)

    def test_setup_shared_scripts_tree_installs_hooks_subdir(self):
        setup_mod = _load("bmad_setup_hooks_test", BMAD_SCRIPTS_DIR / "setup.py")
        tree = setup_mod.shared_scripts_tree(BMAD_SCRIPTS_DIR)
        installed_rel = {p.as_posix() for p, _ in tree.files}
        for name in ("adapter.py", "checks_core.py", "cli.py", "config.py", "engine.py", "sync_hooks.py"):
            self.assertIn(f"hooks/{name}", installed_rel)


class ConsumerPreToolAndQualityTest(unittest.TestCase):
    def setUp(self) -> None:
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("BMAD_HOOKS_", "GIT_", "BMAD_SUBAGENT_"))}
        patcher = mock.patch.dict(os.environ, clean, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_pre_tool_config_tamper_and_bmad_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = config_mod.load_hooks_config(root)["config"]

            # Creating a brand-new ruff.toml is ALLOWED (ENOENT).
            ev_new = adapter.parse_event(
                "claude",
                "pre_tool_use",
                {
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(root / "ruff.toml"), "content": "line-length = 100\n"},
                    "cwd": str(root),
                },
            )
            self.assertEqual(checks_core.run_pre_tool_use(ev_new, root, cfg, []).action, "allow")

            # Editing an EXISTING ruff.toml or eslint.config.mjs is BLOCKED.
            (root / "ruff.toml").write_text("line-length = 100\n", encoding="utf-8", newline="\n")
            res_block = checks_core.run_pre_tool_use(ev_new, root, cfg, [])
            self.assertEqual(res_block.action, "block")
            self.assertEqual(res_block.check_id, "linter-configs")

            # Editing managed _bmad/scripts/cli.py is BLOCKED; _bmad/custom/foo.toml is ALLOWED.
            ev_rt = adapter.parse_event(
                "claude",
                "pre_tool_use",
                {
                    "tool_name": "Edit",
                    "tool_input": {"file_path": str(root / "_bmad/scripts/hooks/cli.py")},
                    "cwd": str(root),
                },
            )
            self.assertEqual(checks_core.run_pre_tool_use(ev_rt, root, cfg, []).action, "block")
            ev_cust = adapter.parse_event(
                "claude",
                "pre_tool_use",
                {
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(root / "_bmad/custom/foo.toml"), "content": "a = 1\n"},
                    "cwd": str(root),
                },
            )
            self.assertEqual(checks_core.run_pre_tool_use(ev_cust, root, cfg, []).action, "allow")

    def test_polyglot_suppression_guard_blocks_unjustified_and_allows_justified(self):
        unjustified = (
            "x = 1  # noqa",
            "x = 1  # noqa: E501",
            "x = 1  # noqa: E501 -- short",
            "x: int = 'a'  # type: ignore",
            "fn() //nolint",
            "fn() //nolint:errcheck",
            "#[allow(dead_code)]",
            "#pragma warning disable CS8602",
            "# rubocop:disable Metrics/AbcSize",
            "// eslint-disable-next-line no-eval",
            "// @ts-ignore",
            '@SuppressWarnings("all") // -- hiding every single warning here',
            "int x = 1; // NOSONAR",
        )
        for line in unjustified:
            with self.subTest(block=line):
                self.assertTrue(checks_core.is_unexplained_suppression(line, "required"), f"should block: {line}")

        justified = (
            "x = 1  # noqa: S603 -- validated fixed CLI argv tuple",
            "x = 1  # noqa: S603 - validated fixed CLI argv tuple",
            "x = 1  # noqa: S603 reason: validated fixed CLI argv tuple",
            "x: int = 'a'  # type: ignore[arg-type] -- third-party stub omits str",
            "fn() //nolint:errcheck -- best-effort close during shutdown",
            "#[allow(dead_code)] // -- public FFI entry point invoked from C",
            "#pragma warning disable CS8602 // reason: guaranteed non-null after guard",
            "# rubocop:disable Metrics/AbcSize -- state table mirrors wire protocol",
            "// eslint-disable-next-line no-eval -- sandboxed expression evaluator",
            "// @ts-expect-error TS2345 -- legacy widget API widens event payload",
            '@SuppressWarnings("deprecation") // -- legacy JDK 17 shim until v2',
            "int x = 1; // NOSONAR S1234 -- validated constant lookup table",
        )
        for line in justified:
            with self.subTest(allow=line):
                self.assertFalse(checks_core.is_unexplained_suppression(line, "required"), f"should allow: {line}")

        # PreToolUse blocks unexplained suppression immediately on Edit tool input.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = config_mod.load_hooks_config(root)["config"]
            ev = adapter.parse_event(
                "claude",
                "pre_tool_use",
                {
                    "tool_name": "Edit",
                    "tool_input": {
                        "file_path": str(root / "src/app.py"),
                        "old_string": "x = 1\n",
                        "new_string": "x = 1  # noqa\n",
                    },
                    "cwd": str(root),
                },
            )
            res = checks_core.run_pre_tool_use(ev, root, cfg, [])
            self.assertEqual(res.action, "block")
            self.assertEqual(res.check_id, "suppression-guard")

    def test_stop_gate_3_layer_termination_subagent_bypass_advisories_and_plugins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)

            # Seed a 510-LOC legacy file in HEAD to verify legacy god-file immunity.
            src_dir = root / "src"
            src_dir.mkdir()
            legacy = src_dir / "legacy.py"
            legacy.write_text("\n".join(f"L{i} = {i}" for i in range(510)) + "\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "."], cwd=root, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "chore: seed legacy"],
                cwd=root,
                check=True,
                capture_output=True,
            )

            # Configure a pluggable check with a nonexistent binary (must fail-open gracefully!).
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "hooks.toml").write_text(
                '[hooks]\nprofile = "standard"\n\n[hooks.stop]\nmax_loops = 2\n\n'
                '[[hooks.checks]]\nid = "missing-cli"\nkind = "lint"\nmode = "block"\nfilter = "none"\n'
                'extensions = [".py"]\ncmd = ["definitely-not-installed-bmad-tool-xyz", "{files}"]\ntimeout_secs = 5\n',
                encoding="utf-8",
                newline="\n",
            )
            cfg = config_mod.load_hooks_config(root)["config"]

            # 1. Small 2-line edit to 510-LOC legacy file -> 0 god-file advisories, missing CLI fails open cleanly!
            legacy.write_text(
                legacy.read_text(encoding="utf-8") + "EXTRA_A = 1\nEXTRA_B = 2\n", encoding="utf-8", newline="\n"
            )
            engine.record_session_edits(root, "s-leg", "claude", ["src/legacy.py"])
            ev_leg = adapter.parse_event("claude", "stop", {"session_id": "s-leg", "cwd": str(root)})
            res_leg = checks_core.run_stop_gate(ev_leg, root, cfg, [])
            self.assertEqual(res_leg.action, "advise")  # Only the fail-open SKIPPED advisory for missing CLI
            self.assertIn("SKIPPED missing-cli", res_leg.system_message)
            self.assertNotIn("GOD_FILE", res_leg.system_message)
            # Runtime files live under .git/bmad-hooks/, never dirtying working tree!
            adv_file = root / ".git" / "bmad-hooks" / "advisory.md"
            self.assertTrue(adv_file.is_file())
            self.assertNotIn("advisory.md", engine.git_porcelain_z(root)[1])

            # 2. Active-subagent bypass (agy fullyIdle: false) -> instant allow even with broken stub!
            bad = src_dir / "broken.py"
            bad.write_text("def f():\n    # TODO: implement\n    pass\n", encoding="utf-8", newline="\n")
            engine.record_session_edits(root, "s-agy", "antigravity", ["src/broken.py"])
            ev_sub = adapter.parse_event(
                "antigravity",
                "stop",
                {"conversationId": "s-agy", "cwd": str(root), "fullyIdle": False},
            )
            res_sub = checks_core.run_stop_gate(ev_sub, root, cfg, [])
            self.assertEqual(res_sub.action, "allow")
            self.assertEqual(res_sub.check_id, "subagent-active-bypass")

            # 3. 3-layer Stop termination across agy `continuationActive: false`:
            #    Blocks loop 1 (hash 1), blocks loop 2 (hash 2), allows on attempt 3 (max_loops=2 reached)!
            ev_agy = adapter.parse_event(
                "antigravity",
                "stop",
                {"conversationId": "s-agy", "cwd": str(root), "continuationActive": False, "fullyIdle": True},
            )
            r1 = checks_core.run_stop_gate(ev_agy, root, cfg, [])
            self.assertEqual(r1.action, "block")
            # Unchanged tree -> Layer 2 zero-progress breaker allows immediately.
            r1_same = checks_core.run_stop_gate(ev_agy, root, cfg, [])
            self.assertEqual(r1_same.action, "allow")
            self.assertEqual(r1_same.check_id, "unchanged-tree-bypass")

            # Modify file (still broken with test-skip) -> Block #2.
            bad.write_text("@pytest.mark.skip\ndef test_x():\n    pass\n", encoding="utf-8", newline="\n")
            r2 = checks_core.run_stop_gate(ev_agy, root, cfg, [])
            self.assertEqual(r2.action, "block")

            # Modify file a 3rd time (still broken) -> max_loops=2 exhausted -> ALLOW with advisory!
            bad.write_text("def t():\n    t.Skip('nope')\n", encoding="utf-8", newline="\n")
            r3 = checks_core.run_stop_gate(ev_agy, root, cfg, [])
            self.assertEqual(r3.action, "advise")
            self.assertEqual(r3.check_id, "stop-max-loops")

    def test_god_file_and_all_non_public_single_caller_anti_shredding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)
            src = root / "src"
            src.mkdir()

            # New >500 LOC file triggers GOD_FILE advisory.
            big = src / "big.py"
            big.write_text("\n".join(f"X_{i} = {i}" for i in range(520)) + "\n", encoding="utf-8", newline="\n")
            god_hits = checks_core.scan_god_files(root, ["src/big.py"], loc_threshold=500, growth_delta=100)
            self.assertEqual(len(god_hits), 1)
            self.assertIn("GOD_FILE src/big.py", god_hits[0])

            # 4 tiny <=5 NLOC helpers WITHOUT leading `_` (closing the Suite H-B bypass!) trigger FRAGMENTATION.
            shred = src / "shred.py"
            shred.write_text(
                "__all__ = ['process']\n\n"
                "def step_one(x):\n    return x + 1\n\n"
                "def step_two(x):\n    return x * 2\n\n"
                "def step_three(x):\n    return x - 3\n\n"
                "def step_four(x):\n    return x // 2\n\n"
                "def process(x):\n    return step_four(step_three(step_two(step_one(x))))\n",
                encoding="utf-8",
                newline="\n",
            )
            frag_all = checks_core.scan_fragmentation(
                root, ["src/shred.py"], scope="all_non_public_single_caller", min_helpers=4, max_median_nloc=5
            )
            self.assertEqual(len(frag_all), 1)
            self.assertIn("FRAGMENTATION src/shred.py", frag_all[0])

            # Under private_only scope, non-underscore helpers are NOT flagged.
            frag_priv = checks_core.scan_fragmentation(
                root, ["src/shred.py"], scope="private_only", min_helpers=4, max_median_nloc=5
            )
            self.assertEqual(frag_priv, [])

    def test_dynamic_plugin_discovery_without_hardcoded_module_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git_repo(root)
            plugin_dir = root / "_bmad" / "demo-mod" / "scripts" / "hooks"
            plugin_dir.mkdir(parents=True)
            (plugin_dir / "hook_checks_demo.py").write_text(
                'PLUGIN_NAME = "demo"\n'
                "def on_stop(event, ctx):\n"
                '    return {"failures": ["demo plugin failure"], "advisories": [], "check_id": "demo-check"}\n',
                encoding="utf-8",
                newline="\n",
            )
            plugins = engine.discover_plugins(root)
            self.assertEqual(len(plugins), 1)

            (root / "app.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
            engine.record_session_edits(root, "p1", "claude", ["app.py"])
            cfg = config_mod.load_hooks_config(root)["config"]
            ev = adapter.parse_event("claude", "stop", {"session_id": "p1", "cwd": str(root)})
            res = checks_core.run_stop_gate(ev, root, cfg, plugins)
            self.assertEqual(res.action, "block")
            self.assertIn("demo plugin failure", res.reason)


if __name__ == "__main__":
    unittest.main()
