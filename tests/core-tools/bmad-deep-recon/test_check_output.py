"""Transcript formats accepted by the Deep Recon eval grader."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "evals/core-tools/bmad-deep-recon"))

from check_output import closing_json  # noqa: E402


class ClosingJsonTest(unittest.TestCase):
    def test_result_formats_preserve_embedded_line_separators(self):
        expected = {"status": "complete", "open_questions": ["first\u2028second"]}
        raw = json.dumps(expected, ensure_ascii=False)
        events = [
            {"type": "result", "result": raw},
            {"event": "result", "result": {"response": raw}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": raw}},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "transcript.jsonl"
            for event in events:
                with self.subTest(event=event):
                    transcript.write_text(json.dumps(event, ensure_ascii=False) + "\n", encoding="utf-8")
                    self.assertEqual(closing_json(transcript), expected)
