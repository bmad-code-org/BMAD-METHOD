"""Repo-wide deterministic file-I/O and cross-platform hygiene checks over `skills/` and `tools/`.

Each check enforces a context-free invariant (no cross-variable dataflow heuristics):
- `Path.write_text()` and text-mode write `open()` specify `newline=` so Windows writes LF/controlled EOLs.
- Text-mode `open()` and `subprocess.*(..., text=True)` specify explicit `encoding=` (no Windows `cp1252` default).
- No binary `tomllib.load()`, and inline `tomllib.loads()` / `json.loads()` reads decode with `utf-8-sig`.
- Every shipped CLI entry point (`if __name__ == "__main__":`) reconfigures stdout for UTF-8 on Windows
  while preserving its `errors=` handler.
- No fixed `.with_suffix("*.tmp")` temp filenames in `skills/`.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import repo_invariants as inv


class FileIoHygieneTest(unittest.TestCase):
    def test_scripts_set_newline_on_write_text(self):
        files = inv.production_py_files()
        violations = [v for path in files for v in inv.check_write_text_newline(path)]
        self.assertGreater(len(files), 0, "no scripts found")
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_set_encoding_and_newline_on_text_open(self):
        violations = [v for path in inv.production_py_files() for v in inv.check_text_open_encoding_and_newline(path)]
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_set_encoding_on_subprocess_text_mode(self):
        violations = [v for path in inv.production_py_files() for v in inv.check_subprocess_text_encoding(path)]
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_read_toml_and_json_with_utf8_sig(self):
        violations = [v for path in inv.production_py_files() for v in inv.check_toml_and_json_utf8_sig(path)]
        self.assertEqual(violations, [], "\n".join(violations))

    def test_shipped_cli_scripts_reconfigure_stdout_with_errors_preserved(self):
        violations = [
            v for path in sorted(inv.SKILLS_DIR.rglob("*.py")) for v in inv.check_cli_stdout_reconfigure(path)
        ]
        self.assertEqual(violations, [], "\n".join(violations))

    def test_shipped_scripts_do_not_use_fixed_tmp_suffix(self):
        violations = [v for path in sorted(inv.SKILLS_DIR.rglob("*.py")) for v in inv.check_fixed_tmp_suffix(path)]
        self.assertEqual(violations, [], "\n".join(violations))


if __name__ == "__main__":
    unittest.main()
