"""Correctness and edge-case tests for log_parser.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from log_parser import generate_sample_log, summarize_log


class TestLogParser(unittest.TestCase):
    def test_messy_edge_cases(self) -> None:
        raw = (
            b"# leading comment\n"
            b"\n"
            b'ts=2026-10-01T00:00:00Z level=ERROR service=billing msg="card \\"declined\\" level=INFO"\n'
            b'ts=2026-10-01T00:00:01Z level=INFO service=auth msg="bad byte \xff here"\n'
            b'ts=2026-10-01T00:00:02Z level=ERROR service=auth msg="timeout"\n'
            b'ts=2026-10-01T00:00:03Z level=ERROR service=billing msg="retry"\n'
            b'ts=2026-10-01T00:00:04Z service=edge msg="missing level"\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "edge.log"
            p.write_bytes(raw)
            res = summarize_log(p)
        self.assertEqual(res["total_records"], 5)
        self.assertEqual(res["level_counts"], {"ERROR": 3, "INFO": 1, "UNKNOWN": 1})
        self.assertEqual(res["top_error_services"], [("billing", 2), ("auth", 1)])

    def test_large_sample_consistency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.log"
            generate_sample_log(p, num_lines=7000)
            res = summarize_log(p)
        self.assertEqual(res["total_records"], 6972)
        self.assertEqual(res["level_counts"]["ERROR"], 996)


if __name__ == "__main__":
    unittest.main()
