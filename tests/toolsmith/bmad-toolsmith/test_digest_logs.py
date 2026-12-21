"""Tests for digest_logs.py: Claude/generic JSONL parsing, --since filtering, and error reporting."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-toolsmith/scripts/digest_logs.py"


def run(*args):
    res = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    data = json.loads(res.stdout) if res.stdout.strip().startswith("{") else None
    return res.returncode, data, res.stderr


class DigestLogsTest(unittest.TestCase):
    def test_digests_claude_and_generic_jsonl_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            claude_log = root / "2026-10-05-claude.jsonl"
            claude_log.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "type": "user",
                                "timestamp": "2026-10-05T10:00:00Z",
                                "message": {"role": "user", "content": "/bmad-review check src/app.py"},
                            }
                        ),
                        json.dumps(
                            {
                                "type": "assistant",
                                "message": {
                                    "role": "assistant",
                                    "content": [
                                        {"type": "tool_use", "name": "Read", "input": {"file_path": "src/app.py"}},
                                        {"type": "tool_use", "name": "Skill", "input": {"skill": "bmad-build"}},
                                    ],
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "type": "user",
                                "message": {"role": "user", "content": "No, only check SQL queries."},
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            generic_log = root / "2026-10-01-generic.jsonl"
            generic_log.write_text(
                "\n".join(
                    [
                        json.dumps({"role": "user", "timestamp": "2026-10-01T08:00:00Z", "content": "Format notes"}),
                        json.dumps(
                            {
                                "role": "assistant",
                                "tool_calls": [
                                    {"function": {"name": "edit_file", "arguments": '{"path": "docs/notes.md"}'}}
                                ],
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            code, data, err = run(root)
            self.assertEqual(code, 0, err)
            self.assertEqual(len(data["sessions"]), 2)
            by_name = {Path(s["path"]).name: s for s in data["sessions"]}
            claude = by_name["2026-10-05-claude.jsonl"]
            self.assertEqual(claude["skills_invoked"], ["bmad-build", "bmad-review"])
            self.assertEqual(claude["files_touched"], ["src/app.py"])
            self.assertEqual(claude["turns"][0]["next_user"], "No, only check SQL queries.")
            self.assertEqual(by_name["2026-10-01-generic.jsonl"]["files_touched"], ["docs/notes.md"])

            code, filtered, err = run(root, "--since", "2026-10-03")
            self.assertEqual(code, 0, err)
            self.assertEqual([Path(s["path"]).name for s in filtered["sessions"]], ["2026-10-05-claude.jsonl"])

            # Undated log is reported in unsupported under --since rather than silently dropped.
            undated = root / "uuid-session.jsonl"
            undated.write_text(json.dumps({"role": "user", "content": "hello"}) + "\n", encoding="utf-8")
            code, filtered, err = run(root, "--since", "2026-10-03")
            self.assertEqual(code, 0, err)
            self.assertTrue(any("uuid-session.jsonl" in u["path"] for u in filtered["unsupported"]))

    def test_fails_nonzero_when_no_supported_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.jsonl"
            bad.write_text("{not valid json\n", encoding="utf-8")
            note = Path(tmp) / "note.txt"
            note.write_text("plain text\n", encoding="utf-8")
            code, data, err = run(bad, note)
            self.assertEqual(code, 1)
            self.assertEqual(data["sessions"], [])
            self.assertEqual(len(data["unsupported"]), 2)
            self.assertIn("no supported session logs", err)

    def test_preserves_full_text_by_default_and_flags_max_chars_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            long_prompt = "Check this spec carefully: " + ("alpha " * 200)
            log = Path(tmp) / "2026-10-08-long.jsonl"
            log.write_text(
                "\n".join(
                    [
                        json.dumps({"role": "user", "timestamp": "2026-10-08T10:00:00Z", "content": long_prompt}),
                        json.dumps({"role": "user", "timestamp": "2026-10-08T10:01:00Z", "content": "x" * 950}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            code, full, err = run(log)
            self.assertEqual(code, 0, err)
            self.assertEqual(full["sessions"][0]["turns"][0]["user"], long_prompt.strip())
            self.assertNotIn("user_truncated", full["sessions"][0]["turns"][0])

            code, clipped, err = run(log, "--max-chars", "100")
            self.assertEqual(code, 0, err)
            turn0 = clipped["sessions"][0]["turns"][0]
            self.assertEqual(len(turn0["user"]), 100)
            self.assertTrue(turn0["user_truncated"])
            self.assertEqual(len(turn0["next_user"]), 100)
            self.assertTrue(turn0["next_user_truncated"])

    def test_codex_and_claude_real_formats_and_line_separator_safety(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            codex_dir = root / "2026" / "10" / "09"
            codex_dir.mkdir(parents=True)
            codex_log = codex_dir / "rollout-abc.jsonl"
            codex_log.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "type": "event_msg",
                                "payload": {"type": "user_message", "message": "/bmad inspect /my-project/src/app.py"},
                            }
                        ),
                        json.dumps(
                            {
                                "type": "response_item",
                                "payload": {
                                    "type": "message",
                                    "role": "user",
                                    "content": [{"type": "input_text", "text": "/bmad inspect /my-project/src/app.py"}],
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "type": "response_item",
                                "payload": {
                                    "type": "function_call",
                                    "name": "read_file",
                                    "arguments": '{"path": "src/app.py"}',
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "type": "response_item",
                                "payload": {
                                    "type": "custom_tool_call",
                                    "name": "apply_patch",
                                    "input": "*** Begin Patch\n*** Update File: src/util.py\n@@\n*** End Patch\n",
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            claude_log = root / "2026-10-09-claude.jsonl"
            claude_log.write_text(
                "\n".join(
                    [
                        json.dumps({"type": "user", "isMeta": True, "message": {"role": "user", "content": "meta"}}),
                        json.dumps(
                            {
                                "type": "user",
                                "timestamp": "2026-10-09T11:00:00Z",
                                "message": {
                                    "role": "user",
                                    "content": "<command-name>/bmad-review</command-name>\nAudit line\u2028break",
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "type": "user",
                                "message": {
                                    "role": "user",
                                    "content": [
                                        {"type": "tool_result", "tool_use_id": "1", "content": "ok"},
                                        {"type": "text", "text": "<system-reminder>ignore me</system-reminder>"},
                                    ],
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            code, data, err = run(root, "--since", "2026-10-09")
            self.assertEqual(code, 0, err)
            by_name = {Path(s["path"]).name: s for s in data["sessions"]}
            codex = by_name["rollout-abc.jsonl"]
            self.assertEqual(len(codex["turns"]), 1)
            self.assertEqual(codex["skills_invoked"], ["bmad"])
            self.assertEqual(codex["files_touched"], ["src/app.py", "src/util.py"])
            claude = by_name["2026-10-09-claude.jsonl"]
            self.assertEqual(len(claude["turns"]), 1)
            self.assertEqual(claude["skills_invoked"], ["bmad-review"])
            self.assertIn("Audit line\u2028break", claude["turns"][0]["user"])

    def test_command_args_move_to_patch_and_filename_date_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive" / "2026-01-01"
            archive.mkdir(parents=True)
            log = archive / "2026-10-09-session.jsonl"
            log.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "type": "user",
                                "message": {
                                    "role": "user",
                                    "content": (
                                        "<command-name>/bmad-review</command-name>"
                                        "<command-message>bmad-review</command-message>"
                                        "<command-args>check src/auth.py</command-args>"
                                    ),
                                },
                            }
                        ),
                        json.dumps(
                            {
                                "type": "response_item",
                                "payload": {
                                    "type": "custom_tool_call",
                                    "name": "apply_patch",
                                    "input": (
                                        "*** Begin Patch\n"
                                        "*** Update File: src/old.py\n"
                                        "*** Move to: src/new.py\n"
                                        "*** End Patch\n"
                                    ),
                                },
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            code, data, err = run(root, "--since", "2026-10-08")
            self.assertEqual(code, 0, err)
            self.assertEqual(len(data["sessions"]), 1)
            session = data["sessions"][0]
            self.assertEqual(session["skills_invoked"], ["bmad-review"])
            self.assertEqual(session["turns"][0]["user"], "check src/auth.py")
            self.assertEqual(session["files_touched"], ["src/new.py", "src/old.py"])

    @unittest.skipIf(sys.platform == "win32", "POSIX symlink loop test")
    def test_symlink_loop_and_broken_symlink_are_reported_in_unsupported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            loop_a = root / "loop-a.jsonl"
            loop_b = root / "loop-b.jsonl"
            loop_a.symlink_to(loop_b)
            loop_b.symlink_to(loop_a)
            broken = root / "broken.jsonl"
            broken.symlink_to(root / "nonexistent.jsonl")

            # Direct CLI target on symlink loop reports symlink loop (not "path does not exist").
            code_direct, data_direct, _ = run(loop_a)
            self.assertEqual(code_direct, 1)
            self.assertEqual(data_direct["sessions"], [])
            self.assertEqual(len(data_direct["unsupported"]), 1)
            self.assertIn("symlink loop", data_direct["unsupported"][0]["reason"])

            # Directory walk digests valid logs and reports both symlink loops and broken .jsonl symlinks.
            valid = root / "2026-10-10-valid.jsonl"
            valid.write_text(json.dumps({"role": "user", "content": "hello"}) + "\n", encoding="utf-8")
            code_dir, data_dir, err_dir = run(root)
            self.assertEqual(code_dir, 0, err_dir)
            self.assertEqual([Path(s["path"]).name for s in data_dir["sessions"]], ["2026-10-10-valid.jsonl"])
            by_name = {Path(u["path"]).name: u["reason"] for u in data_dir["unsupported"]}
            self.assertIn("symlink loop", by_name.get("loop-a.jsonl", ""))
            self.assertIn("symlink loop", by_name.get("loop-b.jsonl", ""))
            self.assertIn("broken symlink", by_name.get("broken.jsonl", ""))


if __name__ == "__main__":
    unittest.main()
