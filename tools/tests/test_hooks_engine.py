"""Unit tests for the cross-platform hook adapter, guards, commit-msg, pre-push, and Stop gate."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from tools.hooks.adapter import (
    HookDecision,
    extract_apply_patch_paths,
    format_response,
    parse_event,
    should_dedup_cursor_claude,
)
from tools.hooks.checks._lint import check_custom_toml, check_skill_script_hygiene
from tools.hooks.checks.post_tool import run_post_tool_use
from tools.hooks.checks.pre_tool import (
    _BASH_PARSER,
    _parse_shell_shlex,
    check_file_edit,
    check_shell_command,
    run_pre_tool_use,
)
from tools.hooks.checks.session import run_session_start
from tools.hooks.checks.stop_gate import run_stop_gate
from tools.hooks.cli import _attach_venv_site_packages
from tools.hooks.commit_msg import find_attribution_violations, validate_commit_message
from tools.hooks.engine import (
    atomic_write_json,
    get_session_edits,
    is_plan_only_paths,
    lexical_relpath,
    load_session_state,
    record_session_edits,
)
from tools.hooks.pre_push import ZERO_SHA, _pushed_files, check_push, parse_push_updates, updates_from_pre_commit_env

REPO_ROOT = Path(__file__).resolve().parents[2]


class AdapterDialectTest(unittest.TestCase):
    def test_claude_dialects(self):
        ev = parse_event(
            "claude",
            "pre_tool_use",
            {"tool_name": "Bash", "tool_input": {"command": "git status"}, "session_id": "s1", "cwd": "/repo"},
        )
        self.assertEqual(ev.canonical_tool, "shell")
        self.assertEqual(ev.command, "git status")

        code, out, err = format_response("claude", "pre_tool_use", HookDecision(action="block", reason="nope"))
        self.assertEqual((code, out, err), (2, "", "nope\n"))

        code, out, _ = format_response(
            "claude", "post_tool_use", HookDecision(action="advise", additional_context="tip")
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["additionalContext"], "tip")

        # Stop advisory uses systemMessage (never decision: block) so it doesn't force continuation.
        code, out, _ = format_response("claude", "stop", HookDecision(action="advise", system_message="note"))
        self.assertEqual(code, 0)
        parsed = json.loads(out)
        self.assertEqual(parsed, {"systemMessage": "note"})

    def test_antigravity_dialects(self):
        ev = parse_event(
            "antigravity",
            "pre_tool_use",
            {
                "conversationId": "c1",
                "cwd": "/repo",
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "git push origin main", "Cwd": "/worktree/feat"},
                },
            },
        )
        self.assertEqual(ev.canonical_tool, "shell")
        self.assertEqual(ev.command, "git push origin main")
        self.assertEqual(ev.cwd, "/worktree/feat")
        self.assertEqual(ev.session_id, "c1")

        code, out, _ = format_response("antigravity", "pre_tool_use", HookDecision(action="block", reason="bad"))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"decision": "deny", "reason": "bad"})

        # Antigravity PostToolUse must ALWAYS return {} and never emit overwriteResult.
        code, out, _ = format_response(
            "antigravity", "post_tool_use", HookDecision(action="advise", additional_context="should stay silent")
        )
        self.assertEqual((code, out), (0, "{}\n"))

        code, out, _ = format_response("antigravity", "stop", HookDecision(action="block", reason="fix tests"))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"decision": "continue", "reason": "fix tests"})

        # B19: Antigravity Stop advisories are preserved with decision=allow (never dropped to {}).
        code, out, _ = format_response(
            "antigravity", "stop", HookDecision(action="advise", system_message="stop advisory note")
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"decision": "allow", "reason": "stop advisory note"})

    def test_codex_apply_patch_header_only_parsing(self):
        patch = (
            "*** Begin Patch\n"
            "*** Update File: tools/hooks/checks/pre_tool.py\n"
            "@@\n"
            "+BLOCKED = ['.claude/skills/', '_bmad/scripts/']\n"
            "*** Move to: tools/hooks/checks/pre_tool_v2.py\n"
            "*** End Patch\n"
        )
        paths = extract_apply_patch_paths(patch)
        self.assertEqual(paths, ["tools/hooks/checks/pre_tool.py", "tools/hooks/checks/pre_tool_v2.py"])

        ev = parse_event(
            "codex",
            "pre_tool_use",
            {"tool_name": "apply_patch", "tool_input": {"input": patch}, "cwd": str(REPO_ROOT)},
        )
        self.assertEqual(ev.canonical_tool, "edit")
        # Editing pre_tool.py whose hunk mentions `.claude/skills/` must NOT self-block!
        self.assertEqual(run_pre_tool_use(ev, REPO_ROOT).action, "allow")

        # Codex apply_patch sent under `tool_input.command` containing `git push origin main` must NOT be parsed as shell!
        patch_with_cmd_key = (
            "*** Begin Patch\n*** Update File: docs/notes.md\n@@\n+git push origin main\n*** End Patch\n"
        )
        ev_cmd_key = parse_event(
            "codex",
            "pre_tool_use",
            {"tool_name": "apply_patch", "tool_input": {"command": patch_with_cmd_key}, "cwd": str(REPO_ROOT)},
        )
        self.assertEqual(ev_cmd_key.command, "")
        self.assertEqual(run_pre_tool_use(ev_cmd_key, REPO_ROOT).action, "allow")

        code, out, err = format_response("codex", "pre_tool_use", HookDecision(action="block", reason="blocked"))
        self.assertEqual((code, out, err), (2, "", "blocked\n"))

        # Codex SessionStart & PostToolUse emit model-visible hookSpecificOutput.additionalContext.
        code, ss_out, _ = format_response(
            "codex", "session_start", HookDecision(action="advise", additional_context="setup hint")
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            json.loads(ss_out),
            {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "setup hint"}},
        )
        code, pt_out, _ = format_response(
            "codex", "post_tool_use", HookDecision(action="advise", additional_context="jit tip")
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            json.loads(pt_out),
            {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "jit tip"}},
        )

    def test_cursor_dialects(self):
        ev = parse_event(
            "cursor",
            "pre_tool_use",
            {"hook_event_name": "beforeShellExecution", "command": "git commit -n -m x", "conversation_id": "cur1"},
        )
        self.assertEqual(ev.canonical_tool, "shell")
        self.assertEqual(ev.session_id, "cur1")

        code, out, _ = format_response("cursor", "pre_tool_use", HookDecision(action="block", reason="no"))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["permission"], "deny")

        code, out, _ = format_response("cursor", "stop", HookDecision(action="block", reason="fix ruff"))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"followup_message": "fix ruff"})

        # B19: Cursor Stop advisories are preserved via user_message (never dropped to {}).
        code, out, _ = format_response(
            "cursor", "stop", HookDecision(action="advise", system_message="cursor stop note")
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"user_message": "cursor stop note"})

        # Cursor postToolUse emits additional_context (not silent afterFileEdit).
        code, pt_out, _ = format_response(
            "cursor", "post_tool_use", HookDecision(action="advise", additional_context="cursor jit")
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(pt_out), {"additional_context": "cursor jit"})

        # Cursor double-firing dedup short-circuits --harness claude when CURSOR_PROJECT_DIR/CURSOR_VERSION is set.
        self.assertTrue(should_dedup_cursor_claude("claude", REPO_ROOT, {"CURSOR_PROJECT_DIR": str(REPO_ROOT)}))
        self.assertTrue(should_dedup_cursor_claude("claude", REPO_ROOT, {"CURSOR_VERSION": "2.0.0"}))
        self.assertFalse(should_dedup_cursor_claude("cursor", REPO_ROOT, {"CURSOR_VERSION": "2.0.0"}))
        self.assertFalse(should_dedup_cursor_claude("claude", REPO_ROOT, {}))

        # CR-69: Corrupt UTF-8 bytes in `.cursor/hooks.json` fail open to False.
        with tempfile.TemporaryDirectory() as tmp:
            bad_root = Path(tmp)
            (bad_root / ".cursor").mkdir()
            (bad_root / ".cursor" / "hooks.json").write_bytes(b"\xff\xfe\x80")
            self.assertFalse(should_dedup_cursor_claude("claude", bad_root, {"CURSOR_VERSION": "2.0.0"}))

        # Event-scoped dedup: Cursor `sessionStart`-only handler must NOT suppress Claude `stop` or `pre_compact`.
        with tempfile.TemporaryDirectory() as tmp:
            part_root = Path(tmp)
            (part_root / ".cursor").mkdir()
            (part_root / ".cursor" / "hooks.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "hooks": {
                            "sessionStart": [
                                {"command": "uv run tools/hooks/cli.py --harness cursor --event session_start"}
                            ]
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )
            env = {"CURSOR_VERSION": "2.0.0"}
            self.assertTrue(should_dedup_cursor_claude("claude", part_root, env, event="session_start"))
            self.assertFalse(should_dedup_cursor_claude("claude", part_root, env, event="stop"))
            self.assertFalse(should_dedup_cursor_claude("claude", part_root, env, event="pre_compact"))


class ShellGuardTest(unittest.TestCase):
    def test_blocks_no_verify_variants(self):
        self.assertIsNotNone(_BASH_PARSER, "tree-sitter-bash should be loaded in dev/.venv")
        cmds, _ = _parse_shell_shlex('echo "<<EOF"\ngit commit --no-verify -m "fix: x"')
        self.assertEqual(len(cmds), 2)
        with mock.patch("tools.hooks.checks.pre_tool._BASH_PARSER", None):
            # Fallback preserves heredoc boundaries: docs heredoc allowed, PR attribution heredoc blocked.
            self.assertEqual(check_shell_command("cat <<'EOF'\ngit push origin main\nEOF", REPO_ROOT).action, "allow")
            self.assertEqual(
                check_shell_command(
                    "gh pr create --base dev --title x --body-file - <<'EOF'\nGenerated with Claude Code\nEOF",
                    REPO_ROOT,
                ).check_id,
                "attribution",
            )
            self.assertEqual(
                check_shell_command('echo "<<EOF"\ngit commit --no-verify -m "fix: x"', REPO_ROOT).check_id,
                "no-verify",
            )
        for cmd in (
            "git commit --no-verify -m 'feat: x'",
            "git commit --no-veri -m 'feat: x'",
            "git commit -n -m 'feat: x'",
            "git commit -anm 'feat: x'",
            "git commit -S --no-verify -m 'feat: x'",
            "git commit --gpg-sign --no-verify -m 'feat: x'",
            "git commit -aS -n -m 'feat: x'",
            "git -c core.hooksPath=/dev/null commit -m 'feat: x'",
            "git -C . commit --no-verify -m 'feat: x'",
            "git add . && git commit -n -m 'feat: x'",
            'echo "hello \\"" && git commit --no-verify -m x',
            'echo "<<EOF"\ngit commit --no-verify -m "fix: x"',
            "cat <<<EOF\ngit commit --no-verify -m x",
            "git push --no-verify origin feat/x",
            "git merge --no-verify feat/foo",
        ):
            with self.subTest(cmd=cmd):
                res = check_shell_command(cmd, REPO_ROOT)
                self.assertEqual(res.action, "block")
                self.assertEqual(res.check_id, "no-verify")

    def test_allows_false_positive_prone_commands(self):
        for cmd in (
            'git commit -m "docs(hooks): explain why --no-verify and -n are blocked"',
            "git commit -m-n",
            "git commit -uno -m 'feat: x'",
            "git commit -unormal -m 'feat: x'",
            'python -c "x = \\"a && git commit --no-verify -m y\\""',
            "cat <<'EOF'\ngit push origin main\nEOF",
            "git log -n 5 --oneline",
            "git cherry-pick -n abc123",
            "git revert -n abc123",
            "git add -n .",
            "pytest -k test_no_verify",
            "git push origin feat/maintain-hooks",
            "git push --dry-run origin main",
            'gh pr create --base dev --title "feat(hooks): add Claude, Codex, and Cursor shims"',
            "gh pr create -Bdev --title 'feat: ok'",
        ):
            with self.subTest(cmd=cmd):
                res = check_shell_command(cmd, REPO_ROOT)
                self.assertEqual(res.action, "allow", f"unexpected block: {res.reason}")

        # Outer shell env BMAD_ALLOW_MAIN_PUSH=1 is honored (inline command env is NOT).
        self.assertEqual(
            check_shell_command("BMAD_ALLOW_MAIN_PUSH=1 git push origin dev:main", REPO_ROOT).action, "block"
        )
        with mock.patch.dict(os.environ, {"BMAD_ALLOW_MAIN_PUSH": "1"}, clear=False):
            self.assertEqual(check_shell_command("git push origin dev:main", REPO_ROOT).action, "allow")

    def test_blocks_main_push_variants(self):
        for cmd in (
            "git push origin main",
            "git push origin dev:main",
            "git push origin +HEAD:refs/heads/main",
            "git push --repo=origin main",
            "git push -ono-ci origin main",
            "git push --all",
            "git push --branches",
            "git push --mirror",
            "sleep 0 & git push origin main",
            "bash -c 'git push origin main'",
            "if true; then git push origin main; fi",
            "cat <<'EOF'\nfix: don't break\nEOF\ngit push origin main",
        ):
            with self.subTest(cmd=cmd):
                res = check_shell_command(cmd, REPO_ROOT)
                self.assertEqual(res.action, "block")
                self.assertEqual(res.check_id, "main-push")

        with mock.patch("tools.hooks.checks.pre_tool._current_branch", return_value="main"):
            for cmd in ("git push", "git push origin HEAD", "git push origin @", "git push origin :"):
                with self.subTest(cmd=cmd):
                    res = check_shell_command(cmd, REPO_ROOT)
                    self.assertEqual(res.action, "block")
                    self.assertEqual(res.check_id, "main-push")

            commit_res = check_shell_command("git commit -m 'feat: x'", REPO_ROOT)
            self.assertEqual(commit_res.action, "block")
            self.assertEqual(commit_res.check_id, "main-commit")

    def test_no_verify_skip_and_composed_minus_c_and_remote_push_config(self):
        with mock.patch.dict(os.environ, {"BMAD_HOOKS_SKIP": "no-verify"}, clear=False):
            self.assertEqual(check_shell_command("git commit --no-verify -m 'feat: x'", REPO_ROOT).action, "allow")
            self.assertEqual(check_shell_command("git commit -n -m 'feat: x'", REPO_ROOT).action, "allow")

        clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        with mock.patch.dict(os.environ, clean_env, clear=True), tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # Foreign (non-BMAD) git repo on `main` must NOT be blocked by BMAD's `main` guard!
            foreign = base / "foreign"
            foreign.mkdir()
            subprocess.run(
                ["git", "init", "-q", "-b", "main"], cwd=foreign, env=clean_env, check=True, capture_output=True
            )
            self.assertEqual(check_shell_command("git commit -m 'feat: x'", REPO_ROOT, str(foreign)).action, "allow")

            # Simulated BMAD checkout at `base/a/b`: successive `-C a -C b` resolves to it and blocks `main`.
            nested = base / "a" / "b"
            (nested / "tools" / "hooks").mkdir(parents=True)
            (nested / "tools" / "hooks" / "cli.py").write_text("# marker\n", encoding="utf-8", newline="\n")
            for cmd in (
                ["git", "init", "-q", "-b", "main"],
                ["git", "config", "user.email", "t@e.com"],
                ["git", "config", "user.name", "T"],
            ):
                subprocess.run(cmd, cwd=nested, env=clean_env, check=True, capture_output=True)
            res = check_shell_command("git -C a -C b commit -m 'feat: x'", base, str(base))
            self.assertEqual(res.action, "block")
            self.assertEqual(res.check_id, "main-commit")

            # Feature branch with `remote.origin.push = HEAD:refs/heads/main` blocks bare `git push origin`.
            subprocess.run(
                ["git", "checkout", "-q", "-b", "feat/safe"], cwd=nested, env=clean_env, check=True, capture_output=True
            )
            subprocess.run(
                ["git", "config", "remote.origin.push", "HEAD:refs/heads/main"],
                cwd=nested,
                env=clean_env,
                check=True,
                capture_output=True,
            )
            push_res = check_shell_command("git push origin", nested, str(nested))
            self.assertEqual(push_res.action, "block")
            self.assertEqual(push_res.check_id, "main-push")

    def test_blocks_attribution_and_bad_pr_base(self):
        cmd = 'git commit -m "feat: add hooks\n\nCo-Authored-By: Claude <noreply@anthropic.com>"'
        self.assertEqual(check_shell_command(cmd, REPO_ROOT).check_id, "attribution")

        trailer_cmd = "git commit -m 'feat: x' --trailer 'Co-Authored-By: Claude <noreply@anthropic.com>'"
        self.assertEqual(check_shell_command(trailer_cmd, REPO_ROOT).check_id, "attribution")

        heredoc = "git commit -F - <<'EOF'\nfeat: add hooks\n\n🤖 Generated with Claude Code\nEOF"
        self.assertEqual(check_shell_command(heredoc, REPO_ROOT).check_id, "attribution")

        # Markdown heading in PR body with attribution must still be caught (strip_comments=False).
        pr_md = 'gh pr create --base dev --title x --body "# Generated with Claude Code"'
        self.assertEqual(check_shell_command(pr_md, REPO_ROOT).check_id, "attribution")

        # Human co-authors (including Devin Smith) are allowed.
        for human in (
            'git commit -m "feat: add hooks\n\nCo-Authored-By: Brian <bmadcode@gmail.com>"',
            'git commit -m "feat: add hooks\n\nCo-Authored-By: Devin Smith <devin@acme.com>"',
        ):
            self.assertEqual(check_shell_command(human, REPO_ROOT).action, "allow")

        for bad_pr in (
            "gh pr create --base main --title x",
            "gh pr create --title x",
            "gh pr edit 123 --base main",
            "gh -R bmad-code-org/BMAD-METHOD pr create --base main --title x",
            "gh pr create --repo bmad-code-org/bmad-method --base main --head feat --title x --body x",
        ):
            with self.subTest(cmd=bad_pr):
                self.assertEqual(check_shell_command(bad_pr, REPO_ROOT).check_id, "pr-base")

        # Explicit `--repo bmad-code-org/bmad-method` blocks even when run from a scratch directory outside BMAD.
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            self.assertEqual(
                check_shell_command(
                    "gh pr create --repo bmad-code-org/bmad-method --base main --head feat --title x --body x",
                    REPO_ROOT,
                    str(scratch),
                ).check_id,
                "pr-base",
            )
            # Explicit `--repo other-org/other-repo` targeting another repo is NOT blocked by BMAD's pr-base policy.
            self.assertEqual(
                check_shell_command(
                    "gh pr create --repo other-org/other-repo --base main --head feat --title x --body x",
                    REPO_ROOT,
                ).action,
                "allow",
            )

    def test_adversarial_argparse_flag_parsing_battery(self):
        # 1. git push audit bug #1 (bundled `-fo` consuming opt) + multi-refspec + `--` + intermixed flags.
        for cmd in (
            "git push -fo opt origin main",
            "git push -foopt origin main",
            "git push -uo opt origin main",
            "git push -uf origin main",
            "git push -4 -fo opt origin main",
            "git push -o -n origin main",
            "git push -o -- origin main",
            "git push origin dev main",
            "git push --repo=origin dev main",
            "git push --repo origin dev refs/heads/main",
            "git push -- origin main",
            "git push origin -- main",
            "git push -- -n main",
            "git push origin --atomic main",
            "git push origin --force-with-lease=feat:abc main",
            "git push --recurse-submodules check origin main",
            "git push origin main -f",
            "git push origin :main",
            "git push -d origin main",
            "echo hi | git push -fo opt origin main",
            "echo ok && (git push origin dev main)",
        ):
            with self.subTest(block_push=cmd):
                res = check_shell_command(cmd, REPO_ROOT)
                self.assertEqual(res.action, "block", f"expected main-push block for {cmd!r}")
                self.assertEqual(res.check_id, "main-push")

        # 2. git commit/push/merge/cherry-pick no-verify & attribution adversarial cases.
        for cmd, expected_id in (
            ("git push -fn --no-verify origin main", "no-verify"),
            ("git push origin --no-veri feat/x", "no-verify"),
            ("git --config-env=core.hooksPath=EVIL push origin feat/x", "no-verify"),
            ("git --config-env=core.hooksPath=EVIL commit -m 'feat: x'", "no-verify"),
            ("git -ccore.hooksPath=/dev/null commit -m 'feat: x'", "no-verify"),
            ("git commit -anm'feat: x'", "no-verify"),
            ("git commit -am'feat: x' -n", "no-verify"),
            ('git commit -m "--" -n', "no-verify"),
            ("git cherry-pick --no-verify abc123", "no-verify"),
            ("sh -c 'git commit -anm \"feat: x\"'", "no-verify"),
            ('git commit -am"feat: x\n\nGenerated with Claude Code"', "attribution"),
            ('git commit --message="feat: x\n\nGenerated with Claude Code"', "attribution"),
            ('git commit -m "- Generated with Claude Code"', "attribution"),
            (
                "gh pr create --base dev --title x --body-file - <<-'EOF'\n\tGenerated with Claude Code\n\tEOF",
                "attribution",
            ),
        ):
            with self.subTest(block_cmd=cmd):
                res = check_shell_command(cmd, REPO_ROOT)
                self.assertEqual(res.action, "block", f"expected {expected_id} block for {cmd!r}")
                self.assertEqual(res.check_id, expected_id)

        # 3. gh pr audit bug #2 (`--` end-of-options, value flags `-H`/`-F`/`-l`/`-r`, bundled `-dB`, attached `-Bmain`).
        for cmd in (
            "gh pr create -Bmain --title x",
            "gh pr create --base=main --title x",
            "gh pr create -dB main --title x",
            "gh pr create -dBmain --title x",
            "gh pr create --draft=true --base main --title x",
            "gh pr edit 123 -d=true --base main",
            "gh pr create --title x -- --base dev",
            "gh pr create -H -Bdev --title x",
            "gh pr create -F -Bdev --title x",
            "gh pr create -l -Bdev --title x",
            "gh pr create -r -Bdev --title x",
            'gh pr create --title "--" --base main',
            "gh pr create -F - --base main --title x",
            "gh pr -R bmad-code-org/BMAD-METHOD create --base main --title x",
            "gh pr create -Rbmad-code-org/bmad-method -Bmain -t x",
            "true; gh pr create -Bmain --title x",
        ):
            with self.subTest(block_gh=cmd):
                res = check_shell_command(cmd, REPO_ROOT)
                self.assertEqual(res.action, "block", f"expected pr-base block for {cmd!r}")
                self.assertEqual(res.check_id, "pr-base")

        # 4. Zero false-positives on tricky legitimate flags, dash-prefixed values, and `--`.
        for cmd in (
            "git push -fo main origin feat/safe",
            "git push -fn origin main",
            "git push origin main -n",
            "git push -o --no-verify origin feat/safe",
            "git push origin feat/a feat/b",
            'git commit -m "-n"',
            'git commit -m "--no-verify"',
            'git commit --message "--no-verify"',
            "git commit -- -n",
            "git commit -- --no-verify",
            "git commit -F --no-verify -m 'feat: x'",
            "git commit -aSkey123n -m 'feat: x'",
            "git commit -C HEAD -m 'feat: x'",
            'git merge -m "explain --no-verify" feat/foo',
            "git merge -- --no-verify",
            'gh pr create --base dev --title "- fix bug"',
            "gh pr create -d=true --base dev --title x",
            "gh pr create --base dev --title x -- --base main",
            'gh pr create --base dev -H feat -l bug -r alice -F - --title "ok"',
        ):
            with self.subTest(allow_cmd=cmd):
                res = check_shell_command(cmd, REPO_ROOT)
                self.assertEqual(res.action, "allow", f"unexpected block for {cmd!r}: {res.reason}")

        # 5. Attached `-C<dir>` targeting a BMAD checkout on `main` blocks `main-commit`.
        clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        with mock.patch.dict(os.environ, clean_env, clear=True), tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            nested = base / "repo"
            (nested / "tools" / "hooks").mkdir(parents=True)
            (nested / "tools" / "hooks" / "cli.py").write_text("# marker\n", encoding="utf-8", newline="\n")
            subprocess.run(
                ["git", "init", "-q", "-b", "main"], cwd=nested, env=clean_env, check=True, capture_output=True
            )
            res = check_shell_command(f"git -C{nested} commit -m 'feat: x'", base, str(base))
            self.assertEqual(res.action, "block")
            self.assertEqual(res.check_id, "main-commit")


class FileEditAndLintGuardTest(unittest.TestCase):
    def test_blocks_dogfood_runtime_and_vendored_paths(self):
        blocked = (
            (".agents/skills/bmad/SKILL.md", "dogfood-edit"),
            (".claude/skills/bmad-build/SKILL.md", "dogfood-edit"),
            (".codex/skills/bmad/SKILL.md", "dogfood-edit"),
            (".cursor/skills/bmad/SKILL.md", "dogfood-edit"),
            ("_bmad/scripts/setup_check.py", "bmad-runtime-edit"),
            ("_bmad/method/scripts/tickets.py", "bmad-runtime-edit"),
            ("_bmad/_rendered/bmad-build.md", "bmad-runtime-edit"),
            ("_bmad/config.toml", "bmad-runtime-edit"),
            ("skills/method/bmad-agent-po/scripts/frontmatter.py", "vendored-frontmatter"),
        )
        for rel, expected_id in blocked:
            with self.subTest(rel=rel):
                res = check_file_edit((rel,), REPO_ROOT)
                self.assertEqual(res.action, "block")
                self.assertEqual(res.check_id, expected_id)

        # Windows backslash and extended-length `\\?\` paths are normalized identically.
        win_root = Path("C:/work/bmad")
        self.assertEqual(
            lexical_relpath(r"\\?\C:\work\bmad\.Claude\Skills\bmad\SKILL.md", win_root),
            ".Claude/Skills/bmad/SKILL.md",
        )
        self.assertEqual(
            check_file_edit((r"\\?\C:\work\bmad\.Claude\Skills\bmad\SKILL.md",), win_root).check_id,
            "dogfood-edit",
        )

    def test_allows_custom_memory_canonical_and_hook_configs(self):
        allowed = (
            "skills/core-tools/bmad/scripts/frontmatter.py",
            "skills/method/bmad-build/SKILL.md",
            "_bmad/custom/config.toml",
            "_bmad/custom/config.user.toml",
            "_bmad/custom/bmad-build.toml",
            "_bmad/memory/notes.md",
            "_bmad/render/preview.md",
            "_bmad/knowledge/index.md",
            ".agents/hooks.json",
            ".claude/settings.json",
            ".codex/hooks.json",
            ".cursor/hooks.json",
        )
        for rel in allowed:
            with self.subTest(rel=rel):
                res = check_file_edit((rel,), REPO_ROOT)
                self.assertEqual(res.action, "allow", f"unexpected block for {rel}: {res.reason}")

    def test_lexical_check_does_not_dereference_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            canonical = root / "skills" / "core-tools" / "bmad"
            canonical.mkdir(parents=True)
            (canonical / "SKILL.md").write_text("hi\n", encoding="utf-8", newline="\n")
            link_parent = root / ".claude" / "skills"
            link_parent.mkdir(parents=True)
            try:
                (link_parent / "bmad").symlink_to(canonical, target_is_directory=True)
            except OSError:
                self.skipTest("symlinks unavailable in this environment")
            res = check_file_edit((str(link_parent / "bmad" / "SKILL.md"),), root)
            self.assertEqual(res.action, "block")
            self.assertEqual(res.check_id, "dogfood-edit")

            # Symlinked workspace parent (like macOS `/tmp` -> `/private/tmp`) still resolves cleanly!
            sym_ws = root.parent / f"{root.name}-symlink"
            try:
                sym_ws.symlink_to(root, target_is_directory=True)
            except OSError:
                return
            try:
                sym_res = check_file_edit(
                    (str(sym_ws / ".claude" / "skills" / "bmad" / "SKILL.md"),), root.resolve(), str(sym_ws)
                )
                self.assertEqual(sym_res.action, "block")
                self.assertEqual(sym_res.check_id, "dogfood-edit")
            finally:
                sym_ws.unlink(missing_ok=True)

    def test_custom_toml_lint_catches_syntax_and_schema_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom_dir = root / "_bmad" / "custom"
            custom_dir.mkdir(parents=True)
            bad = custom_dir / "config.user.toml"
            bad.write_text("[core\nbroken = true\n", encoding="utf-8", newline="\n")
            errs = check_custom_toml(root, ["_bmad/custom/config.user.toml"])
            self.assertTrue(errs)
            self.assertIn("invalid TOML", errs[0])

            good = custom_dir / "config.toml"
            good.write_text('[core]\noutput_folder = "_bmad-output"\n', encoding="utf-8", newline="\n")
            self.assertEqual(check_custom_toml(root, ["_bmad/custom/config.toml"]), [])

            # Real-boundary test invoking resolve_customization.py --check against a real skill schema.
            bmad_scripts_dst = root / "skills" / "core-tools" / "bmad" / "scripts"
            shutil.copytree(REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts", bmad_scripts_dst)
            skill_dst = root / "skills" / "method" / "bmad-walkthrough"
            skill_dst.mkdir(parents=True)
            shutil.copy2(
                REPO_ROOT / "skills" / "method" / "bmad-walkthrough" / "customize.toml", skill_dst / "customize.toml"
            )
            (custom_dir / "bmad-walkthrough.toml").write_text(
                'nonexistent_key_xyz = "bad"\n', encoding="utf-8", newline="\n"
            )
            schema_errs = check_custom_toml(root, ["_bmad/custom/bmad-walkthrough.toml"])
            self.assertTrue(schema_errs, "expected schema error from resolve_customization.py --check")
            self.assertIn("bmad-walkthrough.toml", schema_errs[0])

    def test_skill_script_hygiene_ast_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text(
                '[project]\nrequires-python = ">=3.11"\n', encoding="utf-8", newline="\n"
            )
            script = root / "skills" / "demo" / "s" / "scripts" / "bad.py"
            script.parent.mkdir(parents=True)
            script.write_text(
                '# /// script\n# requires-python = ">=3.10"\n# ///\n'
                "import tomllib\nfrom pathlib import Path\n"
                'Path("x").write_text("hi", encoding="utf-8")\n'
                'tomllib.loads(Path("y").read_text(encoding="utf-8"))\n',
                encoding="utf-8",
                newline="\n",
            )
            errs = check_skill_script_hygiene(root, ["skills/demo/s/scripts/bad.py"])
            joined = "\n".join(errs)
            self.assertIn("requires-python", joined)
            self.assertIn("missing explicit newline=", joined)
            self.assertIn('require "utf-8-sig"', joined)

            # Single-quoted TOML string and malformed TOML inside PEP 723 block are both caught via `tomllib.loads`.
            single_q = root / "skills" / "demo" / "s" / "scripts" / "single_q.py"
            single_q.write_text("# /// script\n# requires-python = '>=3.10'\n# ///\n", encoding="utf-8", newline="\n")
            sq_errs = check_skill_script_hygiene(root, ["skills/demo/s/scripts/single_q.py"])
            self.assertTrue(any("requires-python" in e for e in sq_errs), sq_errs)

            bad_toml = root / "skills" / "demo" / "s" / "scripts" / "bad_pep723.py"
            bad_toml.write_text(
                "# /// script\n# requires-python = [unterminated\n# ///\n", encoding="utf-8", newline="\n"
            )
            bt_errs = check_skill_script_hygiene(root, ["skills/demo/s/scripts/bad_pep723.py"])
            self.assertTrue(any("invalid PEP 723" in e for e in bt_errs), bt_errs)


class CommitMsgAndPrePushTest(unittest.TestCase):
    def test_commit_msg_valid_and_exempt(self):
        for msg in (
            "fix: x",
            "feat(hooks): add Claude, Codex, and Cursor hook shims",
            "fix: preserve Copilot mention in installer docs",
            "feat(core)!: breaking change\n\nCo-Authored-By: Brian <bmadcode@gmail.com>",
            "Merge branch 'dev' into feat/x",
            'Revert "feat: something"',
            "fixup! feat(hooks): initial commit",
            "squash! chore: tidy",
            "amend! docs: note",
        ):
            with self.subTest(msg=msg):
                self.assertEqual(validate_commit_message(msg), [])

    def test_commit_msg_truncates_git_commit_verbose_scissor(self):
        for eol in ("\n", "\r\n"):
            verbose_msg = (
                f"feat(hooks): add attribution guard tests{eol}"
                f"{eol}"
                f"# Please enter the commit message for your changes.{eol}"
                f"# ------------------------ >8 ------------------------{eol}"
                f"diff --git a/tools/tests/test_hooks.py b/tools/tests/test_hooks.py{eol}"
                f"+Co-Authored-By: Claude <noreply@anthropic.com>{eol}"
                f"+Generated with Claude Code{eol}"
            )
            self.assertEqual(validate_commit_message(verbose_msg), [])

    def test_commit_msg_rejects_bad_subject_and_ai_attribution(self):
        self.assertTrue(validate_commit_message("added some stuff"))
        self.assertTrue(find_attribution_violations("Co-Authored-By: Claude <noreply@anthropic.com>"))
        self.assertTrue(find_attribution_violations("🤖 Generated with [Claude Code](https://claude.com)"))
        self.assertEqual(find_attribution_violations("Co-Authored-By: Devin Smith <devin@acme.com>"), [])

    def test_pre_push_blocks_main_and_skips_deletes_and_tags(self):
        updates = parse_push_updates(f"refs/heads/dev {'a' * 40} refs/heads/main {'b' * 40}\n")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BMAD_ALLOW_MAIN_PUSH", None)
            self.assertEqual(check_push(updates, REPO_ROOT), 1)

            # Deleting `main` (`local_sha == ZERO_SHA`) MUST also be blocked!
            delete_main = parse_push_updates(f"(delete) {ZERO_SHA} refs/heads/main {'b' * 40}\n")
            self.assertEqual(check_push(delete_main, REPO_ROOT), 1)

        delete_updates = parse_push_updates(f"(delete) {ZERO_SHA} refs/heads/old {'b' * 40}\n")
        self.assertEqual(check_push(delete_updates, REPO_ROOT), 0)

        tag_updates = parse_push_updates(f"refs/tags/v7.2.0 {'a' * 40} refs/tags/v7.2.0 {ZERO_SHA}\n")
        self.assertEqual(check_push(tag_updates, REPO_ROOT), 0)

        # pre-commit 4.x consumes stdin and exposes push details via PRE_COMMIT_* env vars (end-to-end subprocess check).
        pre_commit_env = {
            **{k: v for k, v in os.environ.items() if k != "BMAD_ALLOW_MAIN_PUSH"},
            "PRE_COMMIT_LOCAL_BRANCH": "refs/heads/dev",
            "PRE_COMMIT_TO_REF": "a" * 40,
            "PRE_COMMIT_REMOTE_BRANCH": "refs/heads/main",
            "PRE_COMMIT_FROM_REF": "b" * 40,
        }
        env_updates = updates_from_pre_commit_env(pre_commit_env)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BMAD_ALLOW_MAIN_PUSH", None)
            self.assertEqual(check_push(env_updates, REPO_ROOT), 1)
        proc = subprocess.run(
            [sys.executable, "-B", str(REPO_ROOT / "tools" / "hooks" / "pre_push.py")],
            input="",
            cwd=REPO_ROOT,
            env=pre_commit_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("main", proc.stderr)

        # Missing docs-site/node_modules fails closed when docs-site/ is changed in the push.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs-site").mkdir()
            with (
                mock.patch("tools.hooks.pre_push.has_origin_dev", return_value=False),
                mock.patch("tools.hooks.pre_push._pushed_files", return_value={"docs-site/astro.config.mjs"}),
            ):
                feat_updates = parse_push_updates(f"refs/heads/feat {'a' * 40} refs/heads/feat {'b' * 40}\n")
                self.assertEqual(check_push(feat_updates, root), 1)

    def test_pre_push_pushed_files_uses_nul_delimited_diff_for_utf8_and_spaces(self):
        clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        with mock.patch.dict(os.environ, clean_env, clear=True), tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for cmd in (
                ["git", "init", "-q"],
                ["git", "config", "user.email", "test@example.com"],
                ["git", "config", "user.name", "Test"],
                ["git", "config", "commit.gpgsign", "false"],
            ):
                subprocess.run(cmd, cwd=root, env=clean_env, check=True, capture_output=True)
            (root / "README.md").write_text("# init\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "."], cwd=root, env=clean_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "chore: init"], cwd=root, env=clean_env, check=True
            )
            base_sha = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=root,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            ).stdout.strip()

            page = root / "docs-site" / "café page.md"
            page.parent.mkdir(parents=True)
            page.write_text("# café\n", encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", "."], cwd=root, env=clean_env, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-q", "--no-verify", "-m", "docs: add page"], cwd=root, env=clean_env, check=True
            )
            head_sha = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=root,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            ).stdout.strip()

            updates = [("refs/heads/feat", head_sha, "refs/heads/feat", base_sha)]
            touched = _pushed_files(updates, root)
            self.assertIn("docs-site/café page.md", touched)
            # Without docs-site/node_modules, check_push catches the unquoted `docs-site/` prefix and fails closed.
            self.assertEqual(check_push(updates, root), 1)


class RuntimeHardeningTest(unittest.TestCase):
    def test_atomic_write_json_cleans_up_tmp_on_replace_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "state.json"
            self.assertTrue(atomic_write_json(target, {"ok": True}))
            self.assertEqual(json.loads(target.read_text(encoding="utf-8-sig")), {"ok": True})
            self.assertEqual(list(root.glob("*.tmp")), [])

            with mock.patch("tools.hooks.engine.os.replace", side_effect=OSError("simulated replace error")):
                self.assertFalse(atomic_write_json(target, {"ok": False}))
            # Original file stays intact and zero `.tmp` files remain behind.
            self.assertEqual(json.loads(target.read_text(encoding="utf-8-sig")), {"ok": True})
            self.assertEqual(list(root.glob("*.tmp")), [])

    def test_attach_venv_site_packages_verifies_python_abi(self):
        cur_major, cur_minor = sys.version_info.major, sys.version_info.minor
        py_dir = f"python{cur_major}.{cur_minor}"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            venv = root / ".venv"
            unix_sp = venv / "lib" / py_dir / "site-packages"
            win_sp = venv / "Lib" / "site-packages"
            unix_sp.mkdir(parents=True)
            win_sp.mkdir(parents=True)

            # 1. Matching `pyvenv.cfg` -> attaches both matching site-packages paths.
            (venv / "pyvenv.cfg").write_text(
                f"implementation = {sys.implementation.name}\nversion_info = {cur_major}.{cur_minor}.0\n",
                encoding="utf-8",
                newline="\n",
            )
            fake_path: list[str] = []
            with mock.patch.object(sys, "path", fake_path):
                _attach_venv_site_packages(root)
            self.assertIn(str(unix_sp), fake_path)
            self.assertIn(str(win_sp), fake_path)

            # 2. Mismatched Python minor version -> attaches NOTHING (prevents C-extension ABI crash).
            (venv / "pyvenv.cfg").write_text(
                f"implementation = {sys.implementation.name}\nversion_info = {cur_major}.{cur_minor + 1}\n",
                encoding="utf-8",
                newline="\n",
            )
            fake_path = []
            with mock.patch.object(sys, "path", fake_path):
                _attach_venv_site_packages(root)
            self.assertEqual(fake_path, [])

            # 3. Mismatched implementation (e.g. PyPy vs CPython) -> attaches NOTHING.
            (venv / "pyvenv.cfg").write_text(
                f"implementation = PyPy\nversion_info = {cur_major}.{cur_minor}\n",
                encoding="utf-8",
                newline="\n",
            )
            fake_path = []
            with mock.patch.object(sys, "path", fake_path):
                _attach_venv_site_packages(root)
            self.assertEqual(fake_path, [])

            # 4. Missing `pyvenv.cfg` -> never attaches versionless Windows `Lib/site-packages`,
            #    only the version-qualified `lib/pythonX.Y/site-packages`.
            (venv / "pyvenv.cfg").unlink()
            fake_path = []
            with mock.patch.object(sys, "path", fake_path):
                _attach_venv_site_packages(root)
            self.assertEqual(fake_path, [str(unix_sp)])


class StopGateTest(unittest.TestCase):
    def setUp(self) -> None:
        # Scrub inherited GIT_*, BMAD_HOOKS_*, BMAD_SUBAGENT_*, and Cursor vars (CR-01, CR-76).
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("GIT_", "BMAD_HOOKS_", "BMAD_SUBAGENT_"))
            and k not in ("CURSOR_PROJECT_DIR", "CURSOR_VERSION", "XDG_CONFIG_HOME")
        }
        clean_env["GIT_CONFIG_GLOBAL"] = os.devnull
        clean_env["GIT_CONFIG_NOSYSTEM"] = "1"
        patcher = mock.patch.dict(os.environ, clean_env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _init_temp_repo(self, root: Path) -> None:
        clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "XDG_CONFIG_HOME"}
        clean_env["GIT_CONFIG_GLOBAL"] = os.devnull
        clean_env["GIT_CONFIG_NOSYSTEM"] = "1"
        for cmd in (
            ["git", "init", "-q"],
            ["git", "config", "user.email", "test@example.com"],
            ["git", "config", "user.name", "Test"],
            ["git", "config", "commit.gpgsign", "false"],
        ):
            subprocess.run(cmd, cwd=root, env=clean_env, check=True, capture_output=True)
        (root / "pyproject.toml").write_text('[project]\nrequires-python = ">=3.11"\n', encoding="utf-8", newline="\n")
        (root / "README.md").write_text("# demo\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "add", "."], cwd=root, env=clean_env, check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-q", "--no-verify", "-m", "chore: init"],
            cwd=root,
            env=clean_env,
            check=True,
            capture_output=True,
        )

    def test_stop_gate_clean_qa_subagent_and_loop_breaker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._init_temp_repo(root)

            # 1. Clean tree -> allow
            ev = parse_event("claude", "stop", {"session_id": "s1", "cwd": str(root)})
            self.assertEqual(run_stop_gate(ev, root).action, "allow")

            # 2. Pre-existing dirty file NOT edited in this session (Q&A turn) -> allow
            bad_py = root / "skills" / "demo" / "s" / "scripts" / "bad.py"
            bad_py.parent.mkdir(parents=True)
            bad_py.write_text(
                'from pathlib import Path\nPath("a").write_text("x", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(run_stop_gate(ev, root).action, "allow")

            # 3. Subagent stop -> allow even when session has edits
            record_session_edits(root, "s2", "claude", ["skills/demo/s/scripts/bad.py"])
            sub_ev = parse_event("claude", "stop", {"session_id": "s2", "agent_id": "sub1", "cwd": str(root)})
            self.assertEqual(run_stop_gate(sub_ev, root).action, "allow")

            # 4. 3-layer Stop termination: bounded retries up to max_loops=2 (blocks #1 and #2, then allows #3!).
            ev2 = parse_event("claude", "stop", {"session_id": "s2", "cwd": str(root)})
            first = run_stop_gate(ev2, root)
            self.assertEqual(first.action, "block")
            self.assertIn("newline=", first.reason)

            # Same unchanged hash -> Layer 2 zero-progress breaker allows immediately.
            self.assertEqual(run_stop_gate(ev2, root).action, "allow")

            # New broken edit (retry #2, hash 2) -> STILL BLOCKS (does not exit prematurely after 1 attempt!).
            bad_py.write_text(
                'from pathlib import Path\nPath("b").write_text("y", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(run_stop_gate(ev2, root).action, "block")

            # Third broken edit (hash 3) -> Layer 3 max_loops=2 reached -> allows with advisory!
            bad_py.write_text(
                'from pathlib import Path\nPath("c").write_text("z", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            third = run_stop_gate(ev2, root)
            self.assertEqual(third.action, "advise")
            self.assertEqual(third.check_id, "stop-max-loops")

            # Antigravity `continuationActive: false` across retries still honors max_loops=2 without looping forever!
            record_session_edits(root, "ag-loop", "antigravity", ["skills/demo/s/scripts/bad.py"])
            ev_ag = parse_event(
                "antigravity",
                "stop",
                {"conversationId": "ag-loop", "continuationActive": False, "fullyIdle": True, "cwd": str(root)},
            )
            bad_py.write_text(
                'from pathlib import Path\nPath("ag1").write_text("1", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(run_stop_gate(ev_ag, root).action, "block")
            bad_py.write_text(
                'from pathlib import Path\nPath("ag2").write_text("2", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(run_stop_gate(ev_ag, root).action, "block")
            bad_py.write_text(
                'from pathlib import Path\nPath("ag3").write_text("3", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            ag_third = run_stop_gate(ev_ag, root)
            self.assertEqual(ag_third.action, "advise")
            self.assertEqual(ag_third.check_id, "stop-max-loops")

            # Active-subagent bypass (`agy` `fullyIdle: false` & Claude `background_tasks`) + plan-mode bypass.
            ev_ag_sub = parse_event(
                "antigravity",
                "stop",
                {"conversationId": "ag-sub", "fullyIdle": False, "cwd": str(root)},
            )
            record_session_edits(root, "ag-sub", "antigravity", ["skills/demo/s/scripts/bad.py"])
            self.assertEqual(run_stop_gate(ev_ag_sub, root).action, "allow")

            ev_cl_bg = parse_event(
                "claude",
                "stop",
                {"session_id": "cl-bg", "background_tasks": ["task-1"], "cwd": str(root)},
            )
            record_session_edits(root, "cl-bg", "claude", ["skills/demo/s/scripts/bad.py"])
            self.assertEqual(run_stop_gate(ev_cl_bg, root).action, "allow")

            ev_plan = parse_event(
                "claude",
                "stop",
                {"session_id": "cl-plan", "permission_mode": "plan", "cwd": str(root)},
            )
            record_session_edits(root, "cl-plan", "claude", ["skills/demo/s/scripts/bad.py"])
            self.assertEqual(run_stop_gate(ev_plan, root).action, "allow")

    def test_stop_gate_catches_shell_edits_custom_toml_mutations_and_timeouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._init_temp_repo(root)

            # Capture session baseline at SessionStart (while a pre-existing dirty file exists).
            pre_dirty = root / "skills" / "demo" / "s" / "scripts" / "pre.py"
            pre_dirty.parent.mkdir(parents=True)
            pre_dirty.write_text(
                'from pathlib import Path\nPath("a").write_text("x", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            run_session_start(parse_event("claude", "session_start", {"session_id": "sh1", "cwd": str(root)}), root)

            # Pure Q&A turn without changing anything -> allow (pre-existing dirty file untouched).
            stop_ev = parse_event("claude", "stop", {"session_id": "sh1", "cwd": str(root)})
            self.assertEqual(run_stop_gate(stop_ev, root).action, "allow")

            # Shell command modifies a file (no PostToolUse file_paths!) -> baseline diff catches it!
            shell_py = root / "skills" / "demo" / "s" / "scripts" / "shell_edit.py"
            shell_py.write_text(
                'from pathlib import Path\nPath("b").write_text("y", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            res = run_stop_gate(stop_ev, root)
            self.assertEqual(res.action, "block")
            self.assertIn("shell_edit.py", res.reason)

            # Custom TOML passes once when valid, then mutating it to invalid MUST bust cache hash!
            (root / ".gitignore").write_text("_bmad\n", encoding="utf-8", newline="\n")
            custom_toml = root / "_bmad" / "custom" / "config.user.toml"
            custom_toml.parent.mkdir(parents=True)
            custom_toml.write_text('[core]\noutput_folder = "_bmad-output"\n', encoding="utf-8", newline="\n")
            record_session_edits(root, "ct1", "codex", ["_bmad/custom/config.user.toml"])
            ct_stop = parse_event("codex", "stop", {"session_id": "ct1", "cwd": str(root)})
            self.assertEqual(run_stop_gate(ct_stop, root).action, "allow")

            custom_toml.write_text("[core\nbroken = true\n", encoding="utf-8", newline="\n")
            ct_second = run_stop_gate(ct_stop, root)
            self.assertEqual(ct_second.action, "block")
            self.assertIn("invalid TOML", ct_second.reason)

            # Timed-out check must NOT save last_passed_hash, MUST save last_incomplete_hash so unchanged turns
            # do not thrash, and MUST re-run once a file actually changes.
            good_py = root / "tools" / "sample_ok.py"
            good_py.parent.mkdir(parents=True)
            good_py.write_text("x = 1\n", encoding="utf-8", newline="\n")
            record_session_edits(root, "to1", "claude", ["tools/sample_ok.py"])
            to_stop = parse_event("claude", "stop", {"session_id": "to1", "cwd": str(root)})
            with (
                mock.patch("tools.hooks.checks.stop_gate._ruff_exe", return_value=["ruff"]),
                mock.patch("tools.hooks.checks.stop_gate._run_cmd", return_value=None) as mock_run,
            ):
                to_res = run_stop_gate(to_stop, root)
                self.assertEqual(to_res.action, "advise")
                self.assertIn("did not complete", to_res.system_message)
                state = load_session_state(root, "to1", "claude")
                self.assertNotIn("last_passed_hash", state)
                self.assertIn("last_incomplete_hash", state)

                # Same unchanged tree -> short-circuits immediately without re-running commands.
                mock_run.reset_mock()
                self.assertEqual(run_stop_gate(to_stop, root).action, "allow")
                mock_run.assert_not_called()

                # Editing the file busts last_incomplete_hash and runs again.
                good_py.write_text("x = 2\n", encoding="utf-8", newline="\n")
                self.assertEqual(run_stop_gate(to_stop, root).action, "advise")
                self.assertGreaterEqual(mock_run.call_count, 1)

            # Stop gate stays fast and never invokes pytest (heavy test suites belong to quality.py / pre-commit).
            test_py = root / "tools" / "tests" / "test_sample_ok.py"
            test_py.parent.mkdir(parents=True, exist_ok=True)
            test_py.write_text("def test_ok():\n    assert True\n", encoding="utf-8", newline="\n")
            record_session_edits(root, "np1", "claude", ["tools/sample_ok.py", "tools/tests/test_sample_ok.py"])
            np_stop = parse_event("claude", "stop", {"session_id": "np1", "cwd": str(root)})
            ok_proc = subprocess.CompletedProcess(["ruff"], 0, "", "")
            with (
                mock.patch("tools.hooks.checks.stop_gate._ruff_exe", return_value=["ruff"]),
                mock.patch("tools.hooks.checks.stop_gate._run_cmd", return_value=ok_proc) as mock_run,
            ):
                self.assertEqual(run_stop_gate(np_stop, root).action, "allow")
                for call in mock_run.call_args_list:
                    self.assertNotIn("pytest", call.args[0])

            # Non-ASCII UTF-8 filename edited in session is tracked cleanly via `-z` porcelain without C-quoting corruption.
            utf8_py = root / "skills" / "demo" / "s" / "scripts" / "café.py"
            utf8_py.write_text(
                'from pathlib import Path\nPath("c").write_text("z", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            record_session_edits(root, "u8", "claude", ["skills/demo/s/scripts/café.py"])
            u8_res = run_stop_gate(parse_event("claude", "stop", {"session_id": "u8", "cwd": str(root)}), root)
            self.assertEqual(u8_res.action, "block")
            self.assertIn("café.py", u8_res.reason)

            # Without `.venv`, validate_skills degrades to advisory instead of blocking on missing modules.
            ok_skill = root / "skills" / "demo" / "s" / "SKILL.md"
            ok_skill.write_text("# skill\n", encoding="utf-8", newline="\n")
            record_session_edits(root, "nv1", "claude", ["skills/demo/s/SKILL.md"])
            nv_res = run_stop_gate(parse_event("claude", "stop", {"session_id": "nv1", "cwd": str(root)}), root)
            self.assertEqual(nv_res.action, "advise")
            self.assertIn(".venv missing", nv_res.system_message)

            # SessionStart flags missing docs-site/node_modules when docs-site/package.json exists.
            (root / "docs-site").mkdir()
            (root / "docs-site" / "package.json").write_text('{"name": "docs-site"}\n', encoding="utf-8", newline="\n")
            ss_missing = run_session_start(
                parse_event("claude", "session_start", {"session_id": "ds1", "cwd": str(root)}), root
            )
            self.assertIn("docs-site/node_modules", ss_missing.additional_context)
            (root / "docs-site" / "node_modules").mkdir()
            ss_present = run_session_start(
                parse_event("claude", "session_start", {"session_id": "ds2", "cwd": str(root)}), root
            )
            self.assertNotIn("docs-site/node_modules", ss_present.additional_context)

    def test_parallel_record_session_edits_does_not_drop_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._init_temp_repo(root)
            paths = [f"tools/f{i}.py" for i in range(12)]
            threads = [threading.Thread(target=record_session_edits, args=(root, "par1", "claude", [p])) for p in paths]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            recorded = set(get_session_edits(root, "par1", "claude"))
            self.assertEqual(recorded, set(paths))

    def test_post_tool_use_tracks_edits_and_reminds_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._init_temp_repo(root)
            ev = parse_event(
                "claude",
                "post_tool_use",
                {
                    "tool_name": "Edit",
                    "tool_input": {"file_path": str(root / "skills/method/bmad-build/SKILL.md")},
                    "session_id": "jit1",
                    "cwd": str(root),
                },
            )
            first = run_post_tool_use(ev, root)
            self.assertEqual(first.action, "advise")
            self.assertIn("evals/method/bmad-build/", first.additional_context)

            # Second edit in same session -> silent (no nagging!).
            second = run_post_tool_use(ev, root)
            self.assertEqual(second.action, "allow")

            # Codex and Cursor also receive PostToolUse advisories; Antigravity stays strictly silent.
            for harness, expected in (("codex", "advise"), ("cursor", "advise"), ("antigravity", "allow")):
                with self.subTest(harness=harness):
                    if harness == "antigravity":
                        p = {
                            "conversationId": f"jit-{harness}",
                            "cwd": str(root),
                            "toolCall": {
                                "name": "edit_file",
                                "args": {"Path": str(root / "skills/method/bmad-walkthrough/SKILL.md")},
                            },
                        }
                    else:
                        p = {
                            "tool_name": "Edit",
                            "tool_input": {"file_path": str(root / "skills/method/bmad-walkthrough/SKILL.md")},
                            "session_id": f"jit-{harness}",
                            "cwd": str(root),
                        }
                    res = run_post_tool_use(parse_event(harness, "post_tool_use", p), root)
                    self.assertEqual(res.action, expected)

    def test_cli_smoke_and_disable_switch(self):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git commit --no-verify -m x"}})
        res = subprocess.run(
            [
                sys.executable,
                "-B",
                str(REPO_ROOT / "tools" / "hooks" / "cli.py"),
                "--harness",
                "claude",
                "--event",
                "pre_tool_use",
            ],
            input=payload,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(res.returncode, 2)
        self.assertIn("--no-verify", res.stderr)

        env = {**os.environ, "BMAD_HOOKS_DISABLE": "1"}
        res_disabled = subprocess.run(
            [
                sys.executable,
                "-B",
                str(REPO_ROOT / "tools" / "hooks" / "cli.py"),
                "--harness",
                "claude",
                "--event",
                "pre_tool_use",
            ],
            input=payload,
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(res_disabled.returncode, 0)

        # Cursor double-firing dedup: --harness claude with CURSOR_PROJECT_DIR short-circuits to exit 0 allow!
        env_cursor = {**os.environ, "CURSOR_PROJECT_DIR": str(REPO_ROOT)}
        res_dedup = subprocess.run(
            [
                sys.executable,
                "-B",
                str(REPO_ROOT / "tools" / "hooks" / "cli.py"),
                "--harness",
                "claude",
                "--event",
                "pre_tool_use",
            ],
            input=payload,
            cwd=REPO_ROOT,
            env=env_cursor,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(res_dedup.returncode, 0)
        self.assertEqual(res_dedup.stderr, "")

    def test_stop_gate_resets_blocks_on_clean_stop_fails_open_on_unwritable_state_and_narrows_plan_only(self):
        # B21: Repo source templates ending in `-plan.md` MUST NOT be exempted as plan-only artifacts!
        self.assertFalse(is_plan_only_paths(["skills/method/bmod-method/doc-templates/template-prototype-plan.md"]))
        self.assertFalse(is_plan_only_paths(["docs/migration-plan.md"]))
        self.assertFalse(is_plan_only_paths(["tools/release-plan.md"]))
        self.assertFalse(is_plan_only_paths(["tests/test-plan.md"]))
        self.assertTrue(is_plan_only_paths(["_bmad-output/epic-1/story-1-plan.md"]))
        self.assertTrue(is_plan_only_paths(["plan-local-notes.md"]))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._init_temp_repo(root)

            # Editing `skills/.../template-prototype-plan.md` does NOT bypass Stop gate skill checks.
            tpl = root / "skills" / "method" / "bmod-method" / "doc-templates" / "template-prototype-plan.md"
            tpl.parent.mkdir(parents=True)
            tpl.write_text("# template\n", encoding="utf-8", newline="\n")
            record_session_edits(
                root, "tpl1", "claude", ["skills/method/bmod-method/doc-templates/template-prototype-plan.md"]
            )
            tpl_res = run_stop_gate(parse_event("claude", "stop", {"session_id": "tpl1", "cwd": str(root)}), root)
            self.assertEqual(tpl_res.action, "advise")
            self.assertIn(".venv missing", tpl_res.system_message)

            # B14 / CR-23: save_session_state() returning False fails open with advise instead of blocking.
            bad_py = root / "skills" / "demo" / "s" / "scripts" / "bad.py"
            bad_py.parent.mkdir(parents=True)
            bad_py.write_text(
                'from pathlib import Path\nPath("a").write_text("x", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            record_session_edits(root, "unw", "claude", ["skills/demo/s/scripts/bad.py"])
            ev_unw = parse_event("claude", "stop", {"session_id": "unw", "cwd": str(root)})
            with mock.patch("tools.hooks.checks.stop_gate.save_session_state", return_value=False):
                res_unw = run_stop_gate(ev_unw, root)
                self.assertEqual(res_unw.action, "advise")
                self.assertEqual(res_unw.check_id, "stop-state-unwritable")
                self.assertIn("newline=", res_unw.system_message)

            # B20 / CR-71: Clean Stop resets consecutive_blocks so a later turn gets full max_loops=2.
            record_session_edits(root, "rst", "claude", ["skills/demo/s/scripts/bad.py"])
            ev_rst = parse_event("claude", "stop", {"session_id": "rst", "cwd": str(root)})
            self.assertEqual(run_stop_gate(ev_rst, root).action, "block")
            self.assertEqual(load_session_state(root, "rst", "claude").get("consecutive_blocks"), 1)

            # Remove the dirty file -> clean Stop resets consecutive_blocks to 0.
            bad_py.unlink()
            self.assertEqual(run_stop_gate(ev_rst, root).action, "allow")
            self.assertEqual(load_session_state(root, "rst", "claude").get("consecutive_blocks"), 0)

            # Later broken edits get full max_loops=2 blocks before stop-max-loops!
            bad_py.write_text(
                'from pathlib import Path\nPath("b1").write_text("1", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(run_stop_gate(ev_rst, root).action, "block")
            bad_py.write_text(
                'from pathlib import Path\nPath("b2").write_text("2", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual(run_stop_gate(ev_rst, root).action, "block")
            bad_py.write_text(
                'from pathlib import Path\nPath("b3").write_text("3", encoding="utf-8")\n',
                encoding="utf-8",
                newline="\n",
            )
            cap = run_stop_gate(ev_rst, root)
            self.assertEqual(cap.action, "advise")
            self.assertEqual(cap.check_id, "stop-max-loops")


if __name__ == "__main__":
    unittest.main()
