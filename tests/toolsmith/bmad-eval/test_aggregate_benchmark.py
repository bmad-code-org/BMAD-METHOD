"""aggregate_benchmark.py leaves incomplete runs out of the numbers."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from aggregate_benchmark import load_records, summarize_config  # noqa: E402


class AggregateTest(unittest.TestCase):
    def test_incomplete_runs_are_excluded_and_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = [
                ("a", {"status": "ok", "elapsed_s": 10.0}),
                ("b", {"status": "ok", "elapsed_s": 12.0}),
                ("c", {"status": "timeout", "elapsed_s": 600.0}),
                ("d", {"status": "harness-missing", "elapsed_s": 0.01}),
            ]
            for name, data in rows:
                (root / name).mkdir()
                (root / name / "timing.json").write_text(json.dumps(data))
            records, excluded = load_records(root)
            self.assertEqual(excluded, 2)
            self.assertEqual(summarize_config(records)["metrics"]["elapsed_s"]["mean"], 11.0)

    def test_a_timing_file_in_a_run_workspace_is_not_a_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, elapsed in (("a", 10.0), ("cwd", 12.0)):  # a case may be named cwd
                (root / name / "cwd" / "fixtures").mkdir(parents=True)
                (root / name / "timing.json").write_text(json.dumps({"status": "ok", "elapsed_s": elapsed}))
                (root / name / "cwd" / "fixtures" / "timing.json").write_text(json.dumps({"elapsed_s": 900.0}))
            records, excluded = load_records(root)
            self.assertEqual((len(records), excluded), (2, 0))
            self.assertEqual(summarize_config(records)["metrics"]["elapsed_s"]["mean"], 11.0)

    def test_records_without_status_count_as_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "runs.json"
            f.write_text(json.dumps({"runs": [{"elapsed_s": 1.0}, {"elapsed_s": 3.0}]}))
            records, excluded = load_records(f)
            self.assertEqual((len(records), excluded), (2, 0))

    def test_unmeasured_tokens_and_the_return_code_are_not_metrics(self):
        records = [
            {"status": "ok", "elapsed_s": 10.0, "return_code": 0, "total_tokens": 0, "tokens_reported": False},
            {"status": "ok", "elapsed_s": 12.0, "return_code": 0, "total_tokens": 900, "tokens_reported": True},
        ]
        metrics = summarize_config(records)["metrics"]
        self.assertEqual(sorted(metrics), ["elapsed_s", "total_tokens"])
        self.assertEqual((metrics["total_tokens"]["n"], metrics["total_tokens"]["mean"]), (1, 900.0))


if __name__ == "__main__":
    unittest.main()
