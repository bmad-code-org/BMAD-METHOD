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


if __name__ == "__main__":
    unittest.main()
