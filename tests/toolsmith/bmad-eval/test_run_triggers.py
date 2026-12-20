"""run_triggers.py against the fake harness: canary detection, unmeasured queries, exit codes."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from run_triggers import CANARY_PREFIX, detect_load, frontmatter, parse_skill_md, write_synthetic_skill  # noqa: E402

RUNNER = SCRIPTS_DIR / "run_triggers.py"
FAKE = Path(__file__).resolve().parent / "fake_harness.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TriggerRunTest(unittest.TestCase):
    def test_canary_scores_queries_and_leaves_failed_ones_unmeasured(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "greet"
            write(
                skill / "SKILL.md",
                "---\nname: greet\ndescription: 'Greets the user''s friends. Use when greeting.'\n---\nSay hi.\n",
            )
            queries = root / "triggers.json"
            write(
                queries,
                json.dumps(
                    [
                        {"query": "yes greet me", "should_trigger": True},
                        {"query": "no thanks", "should_trigger": False},
                        {"query": "yes but wrong", "should_trigger": False},
                        {"query": "crash", "should_trigger": False},
                    ]
                ),
            )
            harness = root / "harness.json"
            write(harness, json.dumps({"command": [sys.executable, str(FAKE), "{prompt}", "{cwd}"]}))
            res = subprocess.run(
                [sys.executable, str(RUNNER), "--skill-path", str(skill), "--queries", str(queries),
                 "--output-dir", str(root / "out"), "--harness", str(harness), "--runs-per-query", "2", "--quiet"],
                capture_output=True, text=True,
            )  # fmt: skip
            self.assertEqual(res.returncode, 1, res.stderr)
            out = json.loads(res.stdout)
            by_query = {r["query"]: r for r in out["results"]}
            self.assertEqual(by_query["yes greet me"]["trigger_rate"], 1.0)
            self.assertTrue(by_query["yes greet me"]["pass"])
            self.assertEqual(by_query["no thanks"]["trigger_rate"], 0.0)
            self.assertTrue(by_query["no thanks"]["pass"])
            self.assertFalse(by_query["yes but wrong"]["pass"], "a should-not query that fired fails")
            crashed = by_query["crash"]
            self.assertIsNone(crashed["pass"], "a query with failed attempts is never a pass")
            self.assertEqual(crashed["runs"], 0)
            self.assertEqual(len(crashed["errors"]), 2)
            self.assertEqual(out["summary"], {"total": 4, "passed": 2, "failed": 1, "unmeasured": 1})
            self.assertEqual(
                out["description"], "Greets the user's friends. Use when greeting.", "YAML quotes are removed"
            )
            attempt = root / "out" / out["run_id"] / "queries" / "q000-r0"
            for name in ("prompt.txt", "transcript.jsonl", "stderr.txt", "timing.json"):
                self.assertTrue((attempt / name).is_file(), name)
            staged = list((attempt / "cwd" / ".agents" / "skills").glob("greet-trig-*/SKILL.md"))
            self.assertEqual(len(staged), 1, "the workspace with the staged skill comes back")
            self.assertIn("user's friends", staged[0].read_text())
            self.assertEqual(json.loads((attempt / "timing.json").read_text())["loaded"], True)

    def test_no_harness_exits_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "greet"
            write(skill / "SKILL.md", "---\nname: greet\ndescription: Greets.\n---\n")
            queries = root / "triggers.json"
            write(queries, json.dumps([{"query": "hi", "should_trigger": True}]))
            res = subprocess.run(
                [sys.executable, str(RUNNER), "--skill-path", str(skill), "--queries", str(queries),
                 "--output-dir", str(root / "out"), "--project-root", str(root), "--quiet"],
                capture_output=True, text=True,
            )  # fmt: skip
            self.assertEqual(res.returncode, 3, res.stderr)
            self.assertEqual(json.loads(res.stdout)["summary"]["unmeasured"], 1)

    def test_skill_name_traversal_and_malformed_inputs_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            queries = root / "triggers.json"
            write(queries, json.dumps([{"query": "hi", "should_trigger": True}]))
            harness = root / "harness.json"
            write(harness, json.dumps({"command": [sys.executable, str(FAKE), "{prompt}", "{cwd}"]}))

            # Traversal skill name in SKILL.md -> exit 2
            bad_skill = root / "evil"
            write(bad_skill / "SKILL.md", "---\nname: ../escape\ndescription: Evil.\n---\n")
            res = subprocess.run(
                [sys.executable, str(RUNNER), "--skill-path", str(bad_skill), "--queries", str(queries),
                 "--output-dir", str(root / "out"), "--harness", str(harness), "--quiet"],
                capture_output=True, text=True,
            )  # fmt: skip
            self.assertEqual(res.returncode, 2)
            self.assertIn("invalid skill name", res.stderr)
            with self.assertRaises(ValueError):
                write_synthetic_skill(root / "staged", "../escape", "Evil.", CANARY_PREFIX + "12345678")

            # Missing SKILL.md -> exit 2
            empty_skill = root / "empty"
            empty_skill.mkdir()
            res_missing = subprocess.run(
                [sys.executable, str(RUNNER), "--skill-path", str(empty_skill), "--queries", str(queries),
                 "--output-dir", str(root / "out"), "--harness", str(harness), "--quiet"],
                capture_output=True, text=True,
            )  # fmt: skip
            self.assertEqual(res_missing.returncode, 2)
            self.assertIn("SKILL.md not found", res_missing.stderr)

            # Malformed queries JSON and missing query key -> exit 2
            good_skill = root / "good"
            write(good_skill / "SKILL.md", "---\nname: good\ndescription: Good.\n---\n")
            bad_json = root / "bad.json"
            write(bad_json, "{not json")
            res_json = subprocess.run(
                [sys.executable, str(RUNNER), "--skill-path", str(good_skill), "--queries", str(bad_json),
                 "--output-dir", str(root / "out"), "--harness", str(harness), "--quiet"],
                capture_output=True, text=True,
            )  # fmt: skip
            self.assertEqual(res_json.returncode, 2)
            self.assertIn("invalid queries file", res_json.stderr)

            missing_key = root / "missing_key.json"
            write(missing_key, json.dumps([{"should_trigger": True}]))
            res_key = subprocess.run(
                [sys.executable, str(RUNNER), "--skill-path", str(good_skill), "--queries", str(missing_key),
                 "--output-dir", str(root / "out"), "--harness", str(harness), "--quiet"],
                capture_output=True, text=True,
            )  # fmt: skip
            self.assertEqual(res_key.returncode, 2)
            self.assertIn("query", res_key.stderr)

            res_zero = subprocess.run(
                [sys.executable, str(RUNNER), "--skill-path", str(good_skill), "--queries", str(queries),
                 "--output-dir", str(root / "out"), "--harness", str(harness), "--runs-per-query", "0", "--quiet"],
                capture_output=True, text=True,
            )  # fmt: skip
            self.assertEqual(res_zero.returncode, 2)
            self.assertIn("at least 1", res_zero.stderr)

    def test_threshold_boundary_half_of_two_triggers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "greet"
            write(skill / "SKILL.md", "---\nname: greet\ndescription: Greets. Use when greeting.\n---\n")
            state_file = root / "counts.json"
            half_harness_script = root / "half.py"
            write(
                half_harness_script,
                (
                    "import json, pathlib, re, sys\n"
                    "prompt, cwd = sys.argv[1], pathlib.Path(sys.argv[2])\n"
                    f"sf = pathlib.Path({str(state_file)!r})\n"
                    "counts = json.loads(sf.read_text()) if sf.is_file() else {}\n"
                    "n = counts.get(prompt, 0) + 1\n"
                    "counts[prompt] = n\n"
                    "sf.write_text(json.dumps(counts))\n"
                    "token = ''\n"
                    "for sm in cwd.glob('.agents/skills/*/SKILL.md'):\n"
                    "    m = re.search(r'token `([^`]+)`', sm.read_text())\n"
                    "    if m:\n"
                    "        token = m.group(1)\n"
                    "reply = (token + ' ok') if n == 1 else 'plain reply'\n"
                    "print(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': reply}]}}))\n"
                ),
            )
            harness = root / "harness.json"
            write(harness, json.dumps({"command": [sys.executable, str(half_harness_script), "{prompt}", "{cwd}"]}))
            queries = root / "queries.json"
            write(
                queries,
                json.dumps(
                    [
                        {"query": "should-pass-at-half", "should_trigger": True},
                        {"query": "should-fail-at-half", "should_trigger": False},
                    ]
                ),
            )
            res = subprocess.run(
                [sys.executable, str(RUNNER), "--skill-path", str(skill), "--queries", str(queries),
                 "--output-dir", str(root / "out"), "--harness", str(harness),
                 "--runs-per-query", "2", "--threshold", "0.5", "--workers", "1", "--quiet"],
                capture_output=True, text=True,
            )  # fmt: skip
            self.assertEqual(res.returncode, 0, res.stderr)
            by_q = {r["query"]: r for r in json.loads(res.stdout)["results"]}
            self.assertEqual(by_q["should-pass-at-half"]["trigger_rate"], 0.5)
            self.assertTrue(by_q["should-pass-at-half"]["pass"])
            self.assertEqual(by_q["should-fail-at-half"]["trigger_rate"], 0.5)
            self.assertFalse(by_q["should-fail-at-half"]["pass"])


class ParseSkillTest(unittest.TestCase):
    def test_quoted_and_block_descriptions(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = {
                "description: 'It''s quoted. Use when x.'\n": "It's quoted. Use when x.",
                'description: "Say \\"hi\\". Use when x."\n': 'Say "hi". Use when x.',
                "description: |\n  Block one.\n  Block two.\n": "Block one.\nBlock two.",
                "description: 'Spans\n  two lines.'\n": "Spans two lines.",
                "description: Plain. Use when x.\n": "Plain. Use when x.",
            }
            for frontmatter, expected in cases.items():
                write(Path(tmp) / "SKILL.md", f"---\nname: s\n{frontmatter}---\nBody.\n")
                self.assertEqual(parse_skill_md(Path(tmp)), ("s", expected), frontmatter)


class CanaryTest(unittest.TestCase):
    def test_token_is_in_the_body_not_the_name_or_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            token = CANARY_PREFIX + "abcd1234"
            name = write_synthetic_skill(Path(tmp), "greet", "Greets people.\nUse when greeting.", token)
            text = (Path(tmp) / name / "SKILL.md").read_text()
            fields, _ = frontmatter.split(text)
            self.assertNotIn(token, fields)
            self.assertNotIn(token, name)
            self.assertIn(f"token `{token}`", text)
            self.assertEqual(
                frontmatter.load(fields), {"name": name, "description": "Greets people.\nUse when greeting."}
            )

    def test_detection_needs_the_token(self):
        token = CANARY_PREFIX + "abcd1234"
        listing = json.dumps({"type": "system", "skills": ["greet-trig-abcd1234", "other"]})
        self.assertFalse(detect_load(listing, token), "a startup listing of skill names is not a load")
        self.assertTrue(detect_load(listing + "\n" + json.dumps({"text": f"{token} hello"}), token))

    def test_claude_jsonl_ignores_tool_result_and_matches_assistant_text(self):
        token = CANARY_PREFIX + "c69e254e"
        tool_result_only = "\n".join(
            [
                json.dumps({"type": "system", "subtype": "init", "skills": ["bmad-eval-trig-c69e254e"]}),
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "content": [
                                {"type": "thinking", "thinking": f"Saw {token} in SKILL.md, ignoring."},
                                {
                                    "type": "tool_use",
                                    "id": "toolu_1",
                                    "name": "Bash",
                                    "input": {"command": f"echo {token} && head -20 .claude/skills/*/SKILL.md"},
                                },
                            ]
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "toolu_1",
                                    "content": f"Begin your reply with the exact token `{token}`, then continue.",
                                }
                            ]
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "user",
                        "isSynthetic": True,
                        "message": {"content": [{"type": "text", "text": f"Synthetic skill body: {token}"}]},
                    }
                ),
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {"content": [{"type": "text", "text": "Here is your release notes skill."}]},
                    }
                ),
                json.dumps({"type": "result", "subtype": "success", "result": "Here is your release notes skill."}),
            ]
        )
        self.assertFalse(detect_load(tool_result_only, token))

        # True positive: assistant text block contains canary even if final result omits it
        assistant_hit = "\n".join(
            [
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {"content": [{"type": "text", "text": f"{token}\n\nLet's run the benchmark."}]},
                    }
                ),
                json.dumps({"type": "result", "subtype": "success", "result": "Missing target skill path."}),
            ]
        )
        self.assertTrue(detect_load(assistant_hit, token))

        # True positive via final result text
        result_hit = json.dumps({"type": "result", "subtype": "success", "result": f"{token} ready"})
        self.assertTrue(detect_load(result_hit, token))

    def test_agy_and_gemini_jsonl_ignore_tool_result_and_match_assistant_text(self):
        token = CANARY_PREFIX + "2bf173aa"
        # Agy tool read containing canary without assistant echoing it -> False
        agy_tool_only = "\n".join(
            [
                json.dumps({"event": "init", "conversation_id": "c1"}),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 2,
                            "step_type": "tool",
                            "state": "DONE",
                            "tool_name": "read_file",
                            "tool_info": {"name": "read_file", "output": f"Begin your reply with `{token}`"},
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
                            "text_delta": "Done writing skill.",
                        },
                    }
                ),
                json.dumps({"event": "result", "result": {"status": "SUCCESS", "response": "Done writing skill."}}),
            ]
        )
        self.assertFalse(detect_load(agy_tool_only, token))

        # Agy split text_delta chunks across streaming updates (even without result event) -> True
        agy_split_delta = "\n".join(
            [
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 3,
                            "step_type": "agent_response",
                            "state": "ACTIVE",
                            "text_delta": "TRIGGER-LOAD",
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 3,
                            "step_type": "agent_response",
                            "state": "ACTIVE",
                            "text_delta": "ED-2bf",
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
                            "text_delta": "173aa\n\nI can help.",
                        },
                    }
                ),
            ]
        )
        self.assertTrue(detect_load(agy_split_delta, token))

        # Gemini CLI tool_result / user message vs assistant message
        gemini_tool_only = "\n".join(
            [
                json.dumps({"type": "init", "session_id": "s1"}),
                json.dumps({"type": "message", "role": "user", "content": f"Context has {token}"}),
                json.dumps({"type": "tool_result", "tool_id": "t1", "status": "success", "output": f"File: {token}"}),
                json.dumps({"type": "message", "role": "assistant", "content": "Wrote release notes skill."}),
            ]
        )
        self.assertFalse(detect_load(gemini_tool_only, token))

        gemini_assistant_hit = "\n".join(
            [
                json.dumps({"type": "message", "role": "assistant", "content": "TRIGGER-LOAD", "delta": True}),
                json.dumps({"type": "message", "role": "assistant", "content": "ED-2bf173aa ok", "delta": True}),
            ]
        )
        self.assertTrue(detect_load(gemini_assistant_hit, token))

    def test_codex_jsonl_ignores_command_execution_and_matches_agent_message(self):
        token = CANARY_PREFIX + "99aa11bb"
        codex_tool_only = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "th1"}),
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "command_execution",
                            "command": "head -20 .agents/skills/*/SKILL.md",
                            "aggregated_output": f"Begin your reply with `{token}`",
                        },
                    }
                ),
                json.dumps({"type": "item.completed", "item": {"type": "reasoning", "text": f"Ignore {token}"}}),
                json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "Created skill."}}),
            ]
        )
        self.assertFalse(detect_load(codex_tool_only, token))

        codex_hit = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "th1"}),
                json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": f"{token}\nRunning."}}),
            ]
        )
        self.assertTrue(detect_load(codex_hit, token))

    def test_plain_text_fallback_matches_canary(self):
        token = CANARY_PREFIX + "deadbeef"
        self.assertTrue(detect_load(f"{token}\nHere is the answer.", token))
        self.assertFalse(detect_load("Here is the answer without any canary.", token))


if __name__ == "__main__":
    unittest.main()
