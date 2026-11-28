"""The clean-room contract in eval_common.build_case_env, shared by both runners.

The eval result is only honest if nothing from the host shell leaks into the subprocess: exactly
PATH, a fresh HOME, and the harness's `env` table, where a value is set as given with "~" meaning
the fresh HOME and an empty value forwards the host's only when the host has it. Nothing else.
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from eval_common import (  # noqa: E402
    PLATFORM_ENV,
    account_transcript,
    build_case_env,
    run_each_harness,
    run_in_clean_room,
    validate_harness,
)

HOST_ENV = {
    "PATH": "/usr/bin:/bin",
    "HOME": "/Users/host",
    "MY_API_KEY": "sk-test-123",
    "AWS_SECRET_ACCESS_KEY": "host-secret-must-not-leak",
    "AGENT_CONFIG_DIR": "/Users/host/.agent",
    "EXTRA_VAR": "extra",
}

HOME = Path("/tmp/eval-case/.home")


def keys(env: dict) -> set[str]:
    return set(env) - set(PLATFORM_ENV) - {"USERPROFILE"}


class EnvIsolationTest(unittest.TestCase):
    def test_set_forward_and_expand(self):
        harness = {"env": {"MY_API_KEY": "", "AGENT_CONFIG_DIR": "~/.agent", "MODE": "quiet"}}
        env = build_case_env(harness, HOME, HOST_ENV)
        self.assertEqual(keys(env), {"PATH", "HOME", "AGENT_CONFIG_DIR", "MY_API_KEY", "MODE"})
        self.assertEqual(env["PATH"], HOST_ENV["PATH"])
        self.assertEqual(env["HOME"], str(HOME), "HOME must be the fresh case home")
        self.assertEqual(env["AGENT_CONFIG_DIR"], str(HOME / ".agent"), "~ points into the fresh home, not the host's")
        self.assertEqual(env["MY_API_KEY"], "sk-test-123", "an empty value forwards the host's")
        self.assertEqual(env["MODE"], "quiet")
        self.assertNotIn("AWS_SECRET_ACCESS_KEY", env, "host secrets leaked")

    def test_forwarded_var_absent_when_host_lacks_it(self):
        # An empty credential would override the CLI's own login; the key must be absent, never empty.
        for host in ({}, {"MY_API_KEY": ""}):
            env = build_case_env({"env": {"MY_API_KEY": ""}}, HOME, {"PATH": "/bin", **host})
            self.assertNotIn("MY_API_KEY", env)

    def test_no_harness_still_minimal(self):
        self.assertEqual(keys(build_case_env(None, HOME, HOST_ENV)), {"PATH", "HOME"})

    def test_validation(self):
        good = {"command": ["x", "{prompt}"], "env": {"A": ""}, "home_files": []}
        self.assertIs(validate_harness(good), good)
        for bad in (
            {"command": ["x"]},
            {"command": "x {prompt}"},
            {"command": ["x", "{prompt}"], "env": ["A"]},
            {"command": ["x", "{prompt}"], "home_files": "a"},
        ):
            with self.assertRaises(ValueError, msg=bad):
                validate_harness(bad)


class EachHarnessTest(unittest.TestCase):
    def test_runs_once_per_name_and_returns_the_worst_code(self):
        seen = []

        def main(argv):
            seen.append(argv)
            print(json.dumps({"name": argv[-1]}))
            return {"a": 0, "b": 1, "c": 3}[argv[-1]]

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = run_each_harness(
                main,
                ["--x", "1", "--harness-name", "a", "--harness-name=b", "--harness-name", "c", "--harness-name", "a"],
                ["a", "b", "c", "a"],
            )
        self.assertEqual(
            seen, [["--x", "1", "--harness-name", n] for n in ("a", "b", "c")], "a repeated name runs once"
        )
        self.assertEqual(json.loads(out.getvalue()), {"harnesses": {n: {"name": n} for n in ("a", "b", "c")}})
        self.assertEqual(code, 3, "no harness outranks a failed attempt")


class CleanRoomGitTest(unittest.TestCase):
    def test_git_init_leaves_a_hooks_repository_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clean_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            subprocess.run(["git", "init", "-q", str(root / "repo")], check=True, env=clean_env)
            # A linked worktree's git dir: not named .git, so an inherited GIT_DIR reads as bare to git init.
            git_dir = root / "hook-git-dir"
            (root / "repo" / ".git").rename(git_dir)
            before = (git_dir / "config").read_text(encoding="utf-8")
            harness = {"command": ["no-such-harness-xyz", "{prompt}"]}
            with mock.patch.dict(os.environ, {"GIT_DIR": str(git_dir)}):
                run_in_clean_room(harness, root / "case", "prompt", 5, lambda cwd: None)
            self.assertEqual((git_dir / "config").read_text(encoding="utf-8"), before)


class AccountTranscriptTest(unittest.TestCase):
    def test_counts_claude_and_agy_transcripts(self):
        claude_jsonl = "\n".join(
            [
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "usage": {"input_tokens": 120, "output_tokens": 30},
                            "content": [
                                {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}},
                                {"type": "text", "text": "Done."},
                            ],
                        },
                    }
                )
            ]
        )
        c = account_transcript(claude_jsonl)
        self.assertTrue(c["tokens_reported"])
        self.assertEqual(c["total_tokens"], 150)
        self.assertEqual(c["total_steps"], 1)
        self.assertEqual(c["tool_calls"], {"Bash": 1})

        agy_jsonl = "\n".join(
            [
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 1,
                            "step_type": "agent_response",
                            "state": "DONE",
                            "usage": {"input_tokens": 1000, "output_tokens": 200},
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 2,
                            "step_type": "tool",
                            "state": "ACTIVE",
                            "tool_name": "run_command",
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 2,
                            "step_type": "tool",
                            "state": "DONE",
                            "tool_name": "run_command",
                            "tool_info": {"name": "run_command", "output": "ok"},
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 3,
                            "step_type": "agent_response",
                            "state": "DONE",
                            "usage": {"input_tokens": 1500, "output_tokens": 300},
                        },
                    }
                ),
            ]
        )
        a = account_transcript(agy_jsonl)
        self.assertTrue(a["tokens_reported"])
        self.assertEqual(a["input_tokens"], 2500)
        self.assertEqual(a["output_tokens"], 500)
        self.assertEqual(a["total_tokens"], 3000)
        self.assertEqual(a["total_steps"], 2)
        self.assertEqual(a["tool_calls"], {"run_command": 1})
        self.assertEqual(a["total_tool_calls"], 1)


if __name__ == "__main__":
    unittest.main()
