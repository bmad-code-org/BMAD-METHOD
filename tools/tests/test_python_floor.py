"""Every shipped script declares the same Python floor as pyproject.toml.

Scripts run through `uv run`, which reads their inline (PEP 723) metadata,
while ruff reads only pyproject.toml. Keeping the two equal means lint
targets exactly the runtime the scripts advertise.
"""

import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import repo_invariants as inv

SCAN_DIRS = ("skills", "tools")


class PythonFloorTest(unittest.TestCase):
    def test_inline_metadata_matches_project(self):
        config = tomllib.loads((inv.REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8-sig"))
        project_floor = config["project"]["requires-python"]
        target = config["tool"]["ruff"]["target-version"]
        self.assertEqual(target, "py" + project_floor.removeprefix(">=").replace(".", ""))
        mismatches = []
        seen = 0
        for scan in SCAN_DIRS:
            for path in sorted((inv.REPO_ROOT / scan).rglob("*.py")):
                floor = inv.declared_python_floor(path)
                if floor is None:
                    continue
                seen += 1
                if floor != project_floor:
                    mismatches.append(f"{path.relative_to(inv.REPO_ROOT).as_posix()}: {floor}")
        self.assertGreater(seen, 0, "no scripts with inline metadata found")
        self.assertEqual(mismatches, [], "\n".join(mismatches))

    def test_pep723_parser_handles_crlf_and_single_quoted_toml(self):
        crlf_single = (
            "#!/usr/bin/env python3\r\n"
            "# /// script\r\n"
            "# requires-python = '>=3.11'\r\n"
            "# dependencies = [\r\n"
            "#   'pyyaml>=6',\r\n"
            "# ]\r\n"
            "# ///\r\n"
            "print('ok')\r\n"
        )
        meta = inv.read_pep723_metadata(crlf_single)
        self.assertEqual(meta, {"requires-python": ">=3.11", "dependencies": ["pyyaml>=6"]})

    def test_pep723_parser_handles_blank_comment_lines_and_multiple_blocks(self):
        with_blank = "# /// script\n#\n# requires-python = '>=3.11'\n# ///\n"
        self.assertEqual(inv.read_pep723_metadata(with_blank), {"requires-python": ">=3.11"})

        duplicate = (
            "# /// script\n# requires-python = '>=3.11'\n# ///\n# /// script\n# requires-python = '>=3.12'\n# ///\n"
        )
        with self.assertRaises(ValueError):
            inv.read_pep723_metadata(duplicate)


if __name__ == "__main__":
    unittest.main()
