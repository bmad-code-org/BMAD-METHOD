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
    CleanRoomPool,
    account_transcript,
    build_argv,
    build_case_env,
    detect_load,
    extract_assistant_text,
    extract_transcript_text,
    install_browser_blocker_shims,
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


class BuildArgvTest(unittest.TestCase):
    def test_placeholders_in_the_prompt_reach_the_cli_as_written(self):
        harness = {"command": ["agent", "--cd={cwd}", "-p", "{prompt}"]}
        prompt = "Record the harness as claude -p {prompt} in {cwd}; ask for {query}."
        self.assertEqual(build_argv(harness, prompt, "/room/cwd"), ["agent", "--cd=/room/cwd", "-p", prompt])
        self.assertEqual(build_argv({"command": ["agent", "{query}"]}, "hi", "/room/cwd"), ["agent", "hi"])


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

    @unittest.skipIf(sys.platform == "win32", "POSIX open/xdg-open blocker shims")
    def test_browser_blocker_shims_prepend_path_and_block_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = install_browser_blocker_shims(Path(tmp) / "no-browser")
            assert blocker is not None
            env = build_case_env({"env": {"PATH": ""}}, HOME, HOST_ENV, blocker_bin=blocker)
            self.assertTrue(env["PATH"].startswith(f"{blocker}{os.pathsep}"))
            for cmd in ("open", "xdg-open"):
                proc = subprocess.run([cmd, "https://example.com"], capture_output=True, text=True, env=env)
                self.assertEqual(proc.returncode, 1)
                self.assertIn("blocked browser launcher", proc.stderr)
            # Clean-room subprocess inherits blocker shim and BROWSER/NO_BROWSER automatically.
            harness = {
                "command": [
                    sys.executable,
                    "-c",
                    "import os, subprocess, sys; "
                    "assert os.environ.get('NO_BROWSER') == '1' and os.environ.get('BROWSER') == '/usr/bin/false'; "
                    "r = subprocess.run(['open', 'https://example.com'], capture_output=True, text=True); "
                    "sys.exit(0 if r.returncode == 1 and 'blocked browser launcher' in r.stderr else 2)",
                    "{prompt}",
                ]
            }
            res = run_in_clean_room(harness, Path(tmp) / "case", "p", 10, lambda cwd: None)
            self.assertEqual(res["return_code"], 0, res["stderr"])

    def test_validation(self):
        good = {"command": ["x", "{prompt}"], "skill_dir": ".custom/skills", "env": {"A": ""}, "home_files": []}
        self.assertIs(validate_harness(good), good)
        for bad in (
            {"command": ["x"]},
            {"command": "x {prompt}"},
            {"command": ["x", "{prompt}"], "env": ["A"]},
            {"command": ["x", "{prompt}"], "home_files": "a"},
            {"command": ["x", "{prompt}"], "skill_dir": ""},
            {"command": ["x", "{prompt}"], "skill_dir": "   "},
            {"command": ["x", "{prompt}"], "skill_dir": None},
            {"command": ["x", "{prompt}"], "skill_dir": 123},
            {"command": ["x", "{prompt}"], "skill_dir": "/etc/skills"},
            {"command": ["x", "{prompt}"], "skill_dir": "~/skills"},
            {"command": ["x", "{prompt}"], "skill_dir": "C:\\skills"},
            {"command": ["x", "{prompt}"], "skill_dir": "../outside"},
            {"command": ["x", "{prompt}"], "skill_dir": ".agents/../../outside"},
        ):
            with self.assertRaises(ValueError, msg=bad):
                validate_harness(bad)


class EachHarnessTest(unittest.TestCase):
    def test_preview_uses_exact_name_without_disclosing_environment_or_creating_a_run(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            scripts = project / "_bmad/scripts"
            scripts.mkdir(parents=True)
            core = SCRIPTS_DIR.parents[1].parent / "core-tools/bmad/scripts"
            for name in ("config_utils.py", "resolve_customization.py", "bmod_utils.py"):
                (scripts / name).write_bytes((core / name).read_bytes())
            (project / "_bmad/config.toml").write_text("[core]\n")
            custom = project / "_bmad/custom"
            custom.mkdir()
            (custom / "bmad-eval.user.toml").write_text(
                '[workflow.harnesses."model-2.1"]\ncommand=["runner","{prompt}"]\nenv={TOKEN="Private"}\n'
                '[workflow.harnesses.model-2.1]\ncommand=["other","{prompt}"]\n'
            )
            env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
            before = set(project.rglob("*"))
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    SCRIPTS_DIR / "eval_common.py",
                    "--project-root",
                    project,
                    "--harness-name",
                    "model-2.1",
                ],
                capture_output=True,
                text=True,
                cwd=project,
                env=env,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), ["runner", "{prompt}"])
            self.assertNotIn("Private", result.stdout + result.stderr)
            self.assertEqual(set(project.rglob("*")), before)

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

        codex_jsonl = "\n".join(
            [
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"type": "command_execution", "command": "ls", "aggregated_output": "a.txt"},
                    }
                ),
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"type": "command_execution", "command": "pwd", "aggregated_output": "/tmp"},
                    }
                ),
                json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "Done"}}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 40, "output_tokens": 10}}),
            ]
        )
        cx_acc = account_transcript(codex_jsonl)
        self.assertTrue(cx_acc["tokens_reported"])
        self.assertEqual(cx_acc["total_tokens"], 50)
        self.assertEqual(cx_acc["total_steps"], 1)
        self.assertEqual(cx_acc["tool_calls"], {"command_execution": 2})
        self.assertEqual(cx_acc["total_tool_calls"], 2)

    def test_extract_transcript_text_supports_stream_json_step_update_codex_and_plain(self):
        stream = "\n".join(
            [
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "content": [
                                {"type": "tool_use", "id": "t1", "name": "Read", "input": {"path": "a.md"}},
                                {"type": "text", "text": "Final answer"},
                            ]
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "user",
                        "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "file body"}]},
                    }
                ),
            ]
        )
        res = extract_transcript_text(stream)
        self.assertEqual(res["final_response"], "Final answer")
        self.assertEqual(len(res["tool_calls"]), 1)
        self.assertEqual(res["tool_calls"][0]["output_preview"], "file body")

        agy = "\n".join(
            [
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 1,
                            "step_type": "tool",
                            "state": "DONE",
                            "tool_name": "read_file",
                            "tool_info": {"name": "read_file", "parameters": {"path": "x.md"}, "output": "contents"},
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 2,
                            "step_type": "agent_response",
                            "state": "DONE",
                            "text_delta": "Agy delta",
                            "usage": {"input_tokens": 100, "output_tokens": 25},
                        },
                    }
                ),
                json.dumps({"event": "result", "result": {"response": "Agy final response"}}),
            ]
        )
        agy_res = extract_transcript_text(agy)
        self.assertEqual(agy_res["final_response"], "Agy final response")
        self.assertEqual(len(agy_res["tool_calls"]), 1)
        self.assertEqual(agy_res["tool_calls"][0]["name"], "read_file")
        self.assertEqual(agy_res["tool_calls"][0]["output_preview"], "contents")
        self.assertEqual(agy_res["usage"]["total_tokens"], 125)

        gemini_delta = "\n".join(
            [
                json.dumps({"type": "message", "role": "user", "content": "ignored user prompt"}),
                json.dumps({"type": "message", "role": "assistant", "content": "Hello ", "delta": True}),
                json.dumps({"type": "message", "role": "assistant", "content": "Gemini!", "delta": True}),
            ]
        )
        self.assertEqual(extract_transcript_text(gemini_delta)["final_response"], "Hello Gemini!")

        gemini_model = json.dumps({"type": "message", "role": "model", "content": "Model reply"})
        self.assertEqual(extract_transcript_text(gemini_model)["final_response"], "Model reply")

        sse = "\n".join(
            [
                json.dumps(
                    {
                        "type": "stream_event",
                        "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Part 1 "}},
                    }
                ),
                json.dumps(
                    {
                        "type": "stream_event",
                        "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Part 2"}},
                    }
                ),
            ]
        )
        self.assertEqual(extract_transcript_text(sse)["final_response"], "Part 1 Part 2")

        openai_stream = "\n".join(
            [
                json.dumps({"type": "response.output_text.delta", "delta": "Hi "}),
                json.dumps({"type": "response.output_text.delta", "delta": "there"}),
                json.dumps({"type": "response.output_text.done", "text": "Hi there"}),
            ]
        )
        self.assertEqual(extract_transcript_text(openai_stream)["final_response"], "Hi there")

        pretty_result = json.dumps({"type": "result", "subtype": "success", "result": "Pretty JSON reply"}, indent=2)
        self.assertEqual(extract_transcript_text(pretty_result)["final_response"], "Pretty JSON reply")

        pretty_dict_result = json.dumps({"type": "result", "result": {"response": "Dict result reply"}}, indent=2)
        self.assertEqual(extract_transcript_text(pretty_dict_result)["final_response"], "Dict result reply")

        codex = "\n".join(
            [
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"type": "command_execution", "command": "echo hi", "aggregated_output": "hi"},
                    }
                ),
                json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "Codex reply"}}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 40, "output_tokens": 10}}),
            ]
        )
        cx = extract_transcript_text(codex)
        self.assertEqual(cx["final_response"], "Codex reply")
        self.assertEqual(len(cx["tool_calls"]), 1)
        self.assertEqual(cx["tool_calls"][0]["name"], "command_execution")
        self.assertEqual(cx["usage"]["total_tokens"], 50)

        self.assertEqual(
            extract_transcript_text(json.dumps({"text": "Fallback assistant"}))["final_response"], "Fallback assistant"
        )
        self.assertEqual(extract_transcript_text("plain text")["final_response"], "plain text")

    def test_extract_assistant_text_and_detect_load_edge_cases(self):
        token = "TRIGGER-LOADED-11223344"
        # Pretty-printed single JSON object (non-streaming --output-format json)
        pretty_result = json.dumps({"type": "result", "subtype": "success", "result": f"{token} ok"}, indent=2)
        self.assertTrue(detect_load(pretty_result, token))

        pretty_tool_result = json.dumps(
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": token}]}}, indent=2
        )
        self.assertFalse(detect_load(pretty_tool_result, token))

        # Anthropic SSE stream_event deltas rejoined across chunks
        sse_stream = "\n".join(
            [
                json.dumps(
                    {
                        "type": "stream_event",
                        "event": {
                            "type": "content_block_delta",
                            "delta": {"type": "text_delta", "text": "TRIGGER-LOAD"},
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "stream_event",
                        "event": {
                            "type": "content_block_delta",
                            "delta": {"type": "text_delta", "text": "ED-11223344 hi"},
                        },
                    }
                ),
            ]
        )
        self.assertIn(token, extract_assistant_text(sse_stream))
        self.assertTrue(detect_load(sse_stream, token))

        # Empty token never triggers
        self.assertFalse(detect_load(f"{token}", ""))


class CleanRoomPoolIsolationTest(unittest.TestCase):
    def test_pool_captures_nested_files_and_resets_staged_committed_and_ignored_mutations(self):
        harness = {
            "command": [
                sys.executable,
                "-c",
                "import pathlib, subprocess, sys; p = pathlib.Path('tracked.txt'); "
                "mode = sys.argv[1]; "
                "assert p.read_text() == 'clean' and not pathlib.Path('nested').exists() and not pathlib.Path('ign.tmp').exists(); "
                "(pathlib.Path('nested/out.txt').parent.mkdir(exist_ok=True), pathlib.Path('nested/out.txt').write_text('x')) if mode == 'nest' else None; "
                "pathlib.Path('ign.tmp').write_text('leak') if mode == 'ign' else None; "
                "(p.write_text('mutated'), subprocess.run(['git', 'add', 'tracked.txt'], check=True), subprocess.run(['git', 'commit', '-qm', 'dirty'], check=True)) if mode == 'commit' else None",
                "{prompt}",
            ]
        }

        def stage(cwd: Path) -> None:
            (cwd / "tracked.txt").write_text("clean", encoding="utf-8")
            (cwd / ".gitignore").write_text("*.tmp\n", encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with CleanRoomPool(harness, workers=1) as pool:
                r1 = pool.run("fp", root / "c1", "nest", 15, stage)
                self.assertIn("nested/out.txt", r1["workspace_mutations"])
                self.assertTrue((root / "c1" / "cwd" / "nested" / "out.txt").is_file())

                r2 = pool.run("fp", root / "c2", "ign", 15, stage)
                self.assertIn("ign.tmp", r2["workspace_mutations"])

                r3 = pool.run("fp", root / "c3", "commit", 15, stage)
                self.assertEqual(r3["return_code"], 0, r3["stderr"])
                self.assertTrue(r3["workspace_mutations"])

                r4 = pool.run("fp", root / "c4", "verify", 15, stage)
                self.assertEqual(r4["return_code"], 0, r4["stderr"])
                self.assertEqual(r4["workspace_mutations"], [])

    def test_pool_raises_on_baseline_git_failure_and_resets_even_if_copy_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            harness = {
                "command": [
                    sys.executable,
                    "-c",
                    "import pathlib; pathlib.Path('tracked.txt').write_text('dirty')",
                    "{prompt}",
                ]
            }

            def stage(cwd: Path) -> None:
                (cwd / "tracked.txt").write_text("clean", encoding="utf-8")

            with CleanRoomPool(harness, workers=1) as pool:
                with mock.patch("eval_common._run_git", side_effect=RuntimeError("commit failed")):
                    with self.assertRaises(RuntimeError):
                        pool.run("fp-bad", root / "bad", "p", 10, stage)

                with mock.patch("eval_common.shutil.copy2", side_effect=OSError("disk full")):
                    with self.assertRaises(OSError):
                        pool.run("fp-ok", root / "failcopy", "p", 10, stage)
                # Next trial in the same slot still sees clean baseline because reset ran in finally.
                harness_check = {
                    "command": [
                        sys.executable,
                        "-c",
                        "import pathlib; assert pathlib.Path('tracked.txt').read_text() == 'clean'",
                        "{prompt}",
                    ]
                }
                pool._harness = harness_check
                res = pool.run("fp-ok", root / "after", "p", 10, stage)
                self.assertEqual(res["return_code"], 0, res["stderr"])

    @unittest.skipIf(sys.platform == "win32", "POSIX open/xdg-open blocker shims")
    def test_pool_enforces_browser_blocker_shims(self):
        harness = {
            "command": [
                sys.executable,
                "-c",
                "import os, subprocess, sys; "
                "assert os.environ.get('NO_BROWSER') == '1' and os.environ.get('BROWSER') == '/usr/bin/false'; "
                "r = subprocess.run(['open', 'https://example.com'], capture_output=True, text=True); "
                "sys.exit(0 if r.returncode == 1 and 'blocked browser launcher' in r.stderr else 2)",
                "{prompt}",
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            with CleanRoomPool(harness, workers=1) as pool:
                res = pool.run("fp-browser", Path(tmp) / "c1", "p", 10, lambda cwd: None)
                self.assertEqual(res["return_code"], 0, res["stderr"])

    @unittest.skipIf(sys.platform == "win32", "POSIX symlink escape test")
    def test_pool_skips_symlinks_when_capturing_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "host-secret.txt"
            secret.write_text("TOP_SECRET_VALUE", encoding="utf-8")
            harness = {
                "command": [
                    sys.executable,
                    "-c",
                    f"import pathlib; "
                    f"pathlib.Path('leak.txt').symlink_to({str(secret)!r}); "
                    f"pathlib.Path('normal.txt').write_text('safe', encoding='utf-8')",
                    "{prompt}",
                ]
            }
            with CleanRoomPool(harness, workers=1) as pool:
                res = pool.run("fp-sym", root / "c1", "p", 10, lambda cwd: None)
                self.assertEqual(res["return_code"], 0, res["stderr"])
                self.assertTrue((root / "c1" / "cwd" / "normal.txt").is_file())
                self.assertFalse((root / "c1" / "cwd" / "leak.txt").exists())
                self.assertFalse((root / "c1" / "cwd" / "leak.txt").is_symlink())


if __name__ == "__main__":
    unittest.main()
