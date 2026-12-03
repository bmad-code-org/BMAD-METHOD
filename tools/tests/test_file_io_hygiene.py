"""Every shipped script writes platform-independent line endings and reads TOML with UTF-8 BOM tolerance.

On Windows, `Path.write_text()` defaults to CRLF (producing whole-file diffs) unless `newline=` is explicit,
and editors / PowerShell 5.1 can save TOML files with a UTF-8 BOM that `tomllib.loads()` rejects unless read
with `encoding="utf-8-sig"`.
"""

import ast
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = REPO_ROOT / "skills"


class FileIoHygieneTest(unittest.TestCase):
    def test_shipped_scripts_set_newline_on_write_text(self):
        violations: list[str] = []
        seen = 0
        for path in sorted(SKILLS_DIR.rglob("*.py")):
            seen += 1
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            rel = path.relative_to(REPO_ROOT).as_posix()
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "write_text"
                ):
                    kw_names = {kw.arg for kw in node.keywords}
                    if "newline" not in kw_names:
                        violations.append(f"{rel}:{node.lineno}: Path.write_text() missing explicit newline=")
        self.assertGreater(seen, 0, "no shipped scripts found")
        self.assertEqual(violations, [], "\n".join(violations))

    def test_shipped_scripts_read_toml_with_utf8_sig(self):
        violations: list[str] = []
        for path in sorted(SKILLS_DIR.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            rel = path.relative_to(REPO_ROOT).as_posix()
            for node in ast.walk(tree):
                if not (
                    isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "loads"
                ):
                    continue
                if not (isinstance(node.func.value, ast.Name) and node.func.value.id == "tomllib"):
                    continue
                for sub in ast.walk(node):
                    if not (
                        isinstance(sub, ast.Call)
                        and isinstance(sub.func, ast.Attribute)
                        and sub.func.attr in ("read_text", "decode")
                    ):
                        continue
                    encoding = None
                    if sub.args and isinstance(sub.args[0], ast.Constant) and isinstance(sub.args[0].value, str):
                        encoding = sub.args[0].value
                    for kw in sub.keywords:
                        if (
                            kw.arg == "encoding"
                            and isinstance(kw.value, ast.Constant)
                            and isinstance(kw.value.value, str)
                        ):
                            encoding = kw.value.value
                    if encoding != "utf-8-sig":
                        violations.append(
                            f"{rel}:{sub.lineno}: tomllib.loads() uses {sub.func.attr}() with encoding={encoding!r}; "
                            'require "utf-8-sig"'
                        )
        self.assertEqual(violations, [], "\n".join(violations))


if __name__ == "__main__":
    unittest.main()
