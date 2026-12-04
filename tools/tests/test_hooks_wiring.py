"""Parity, schema, gitignore, and dogfood safety tests for all 4 agent platform hook configs."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from tools.hooks.checks._lint import VENDORED_FRONTMATTER_PATHS
from tools.hooks.sync_hooks import (
    ANTIGRAVITY_HOOK_KEY,
    BMAD_COMMAND_MARKER,
    PLATFORM_FILES,
    merge_platform_config,
)
from tools.tests.test_vendored_frontmatter import VENDORED_PATHS

REPO_ROOT = Path(__file__).resolve().parents[2]


def _extract_commands(node: object) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        cmd = node.get("command")
        if isinstance(cmd, str):
            found.append(cmd)
        for val in node.values():
            found.extend(_extract_commands(val))
    elif isinstance(node, list):
        for item in node:
            found.extend(_extract_commands(item))
    return found


class HooksWiringTest(unittest.TestCase):
    def test_all_four_platform_configs_exist_valid_utf8_no_bom(self):
        self.assertEqual(set(PLATFORM_FILES.keys()), {"claude", "antigravity", "codex", "cursor"})
        for platform, path in PLATFORM_FILES.items():
            with self.subTest(platform=platform):
                self.assertTrue(path.is_file(), f"missing hook config: {path}")
                raw = path.read_bytes()
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"{path} must not contain a UTF-8 BOM")
                text = raw.decode("utf-8")
                self.assertTrue(text.endswith("\n"), f"{path} must end with a trailing newline")
                data = json.loads(text)
                self.assertIsInstance(data, dict)

    def test_platform_schemas_and_script_references(self):
        # Claude Code: {"hooks": {"SessionStart", "PreToolUse", "PostToolUse", "Stop"}}
        claude = json.loads(PLATFORM_FILES["claude"].read_text(encoding="utf-8-sig"))
        self.assertIn("hooks", claude)
        self.assertEqual(set(claude["hooks"].keys()), {"SessionStart", "PreToolUse", "PostToolUse", "Stop"})

        # Antigravity: named top-level entry; flat SessionStart/Stop arrays; grouped PreToolUse/PostToolUse
        ag = json.loads(PLATFORM_FILES["antigravity"].read_text(encoding="utf-8-sig"))
        self.assertIn(ANTIGRAVITY_HOOK_KEY, ag)
        entry = ag[ANTIGRAVITY_HOOK_KEY]
        self.assertEqual(set(entry.keys()), {"SessionStart", "PreToolUse", "PostToolUse", "Stop"})
        for flat_event in ("SessionStart", "Stop"):
            self.assertIsInstance(entry[flat_event], list)
            self.assertTrue(all("command" in h and "hooks" not in h for h in entry[flat_event]))
        for grouped_event in ("PreToolUse", "PostToolUse"):
            self.assertIsInstance(entry[grouped_event], list)
            self.assertTrue(all("matcher" in g and "hooks" in g for g in entry[grouped_event]))
            matcher = entry[grouped_event][0]["matcher"]
            for tool in (
                "edit_file",
                "write_file",
                "write_to_file",
                "replace_file_content",
                "multi_replace_file_content",
            ):
                self.assertIn(tool, matcher)

        # Codex: strict HooksFile (`#[serde(deny_unknown_fields)]`: only `hooks` / optional `description`)
        codex = json.loads(PLATFORM_FILES["codex"].read_text(encoding="utf-8-sig"))
        self.assertTrue(set(codex.keys()).issubset({"hooks", "description"}))
        self.assertEqual(set(codex["hooks"].keys()), {"SessionStart", "PreToolUse", "PostToolUse", "Stop"})

        # Cursor: version 1, hooks map, stop loop_limit == 1, preToolUse excludes Shell
        cursor = json.loads(PLATFORM_FILES["cursor"].read_text(encoding="utf-8-sig"))
        self.assertEqual(cursor.get("version"), 1)
        self.assertEqual(
            set(cursor["hooks"].keys()),
            {"sessionStart", "beforeShellExecution", "preToolUse", "afterFileEdit", "stop"},
        )
        self.assertEqual(cursor["hooks"]["stop"][0].get("loop_limit"), 1)
        self.assertNotIn("Shell", cursor["hooks"]["preToolUse"][0].get("matcher", ""))

        # Every command across all 4 configs resolves to an existing tools/hooks/*.py script.
        for platform, path in PLATFORM_FILES.items():
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            commands = _extract_commands(data)
            self.assertGreaterEqual(len(commands), 4, f"{platform} missing expected lifecycle hook commands")
            base_dir = path.parent if platform == "antigravity" else REPO_ROOT
            for cmd in commands:
                self.assertIn(BMAD_COMMAND_MARKER, cmd)
                if platform in ("claude", "codex"):
                    self.assertIn('">=3.11"', cmd)
                    self.assertTrue((REPO_ROOT / BMAD_COMMAND_MARKER).is_file())
                    continue
                script_tokens = [tok for tok in cmd.split() if tok.endswith(".py")]
                self.assertEqual(len(script_tokens), 1, f"expected one .py script in {cmd!r}")
                tok_path = Path(script_tokens[0])
                resolved = tok_path.resolve() if tok_path.is_absolute() else (base_dir / tok_path).resolve()
                self.assertTrue(resolved.is_file(), f"{platform} references missing script: {resolved}")

    def test_codex_and_claude_shim_commands_work_from_subdirectory(self):
        # Verify real subdirectory execution (`docs-site/`) for both Codex and Claude (even with CLAUDE_PROJECT_DIR unset).
        import os

        clean_env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        for platform in ("codex", "claude"):
            with self.subTest(platform=platform):
                cfg = json.loads(PLATFORM_FILES[platform].read_text(encoding="utf-8-sig"))
                cmd = cfg["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
                res = subprocess.run(
                    cmd,
                    shell=True,
                    cwd=REPO_ROOT / "docs-site",
                    env=clean_env,
                    input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git commit --no-verify -m x"}}),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(res.returncode, 2, res.stderr or res.stdout)
                self.assertIn("--no-verify", res.stderr)

    def test_pre_commit_config_isolates_default_stages(self):
        text = (REPO_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8-sig")
        self.assertIn("default_stages: [pre-commit]", text)
        self.assertIn("default_install_hook_types: [pre-commit, commit-msg, pre-push]", text)

    def test_sync_hooks_check_passes(self):
        res = subprocess.run(
            [sys.executable, "-B", str(REPO_ROOT / "tools" / "hooks" / "sync_hooks.py"), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(res.returncode, 0, res.stderr or res.stdout)

    def test_non_destructive_merge_preserves_user_config_and_is_idempotent(self):
        claude_user = {
            "permissions": {"allow": ["Read(README.md)"]},
            "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo user-hook"}]}]},
        }
        merged_once = merge_platform_config("claude", claude_user)
        merged_twice = merge_platform_config("claude", merged_once)
        self.assertEqual(merged_once, merged_twice)
        self.assertEqual(merged_once["permissions"], claude_user["permissions"])
        pre_cmds = _extract_commands(merged_once["hooks"]["PreToolUse"])
        self.assertIn("echo user-hook", pre_cmds)
        self.assertEqual(sum(1 for c in pre_cmds if BMAD_COMMAND_MARKER in c), 1)

        ag_user = {"custom-user-hook": {"Stop": [{"type": "command", "command": "echo mine"}]}}
        ag_merged = merge_platform_config("antigravity", ag_user)
        self.assertIn("custom-user-hook", ag_merged)
        self.assertIn(ANTIGRAVITY_HOOK_KEY, ag_merged)

        cursor_user = {
            "version": 1,
            "hooks": {"beforeShellExecution": [{"command": "echo user-cursor"}]},
        }
        cursor_merged = merge_platform_config("cursor", cursor_user)
        cursor_cmds = _extract_commands(cursor_merged["hooks"]["beforeShellExecution"])
        self.assertIn("echo user-cursor", cursor_cmds)
        self.assertEqual(sum(1 for c in cursor_cmds if BMAD_COMMAND_MARKER in c), 1)

    def test_gitignore_tracks_only_hook_configs_not_dogfood_skills(self):
        for tracked in (".agents/hooks.json", ".claude/settings.json", ".codex/hooks.json", ".cursor/hooks.json"):
            res = subprocess.run(
                ["git", "check-ignore", tracked],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(res.returncode, 0, f"{tracked} should NOT be gitignored")

        for ignored in (
            ".agents/skills/bmad/SKILL.md",
            ".claude/skills/bmad/SKILL.md",
            ".claude/settings.local.json",
            ".codex/skills/bmad/SKILL.md",
            ".cursor/skills/bmad/SKILL.md",
        ):
            res = subprocess.run(
                ["git", "check-ignore", ignored],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(res.returncode, 0, f"{ignored} MUST stay gitignored")

    def test_dogfood_reset_glob_never_matches_hook_configs(self):
        # Mirror tools/dogfood.py reset(): `project_root.glob(f".*/skills/{name}")`
        matched = {p.resolve() for p in REPO_ROOT.glob(".*/skills/*")}
        for path in PLATFORM_FILES.values():
            self.assertNotIn(path.resolve(), matched)

    def test_vendored_frontmatter_list_matches_canonical_test(self):
        expected = tuple(p.relative_to(REPO_ROOT).as_posix() for p in VENDORED_PATHS)
        self.assertEqual(VENDORED_FRONTMATTER_PATHS, expected)


if __name__ == "__main__":
    unittest.main()
