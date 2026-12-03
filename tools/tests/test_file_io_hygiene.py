"""Every shipped and tooling script maintains Windows-safe file I/O, BOM tolerance, and UTF-8 stdout hygiene.

Guards against recurring cross-platform regressions:
- `Path.write_text()` defaults to CRLF on Windows unless `newline=` is explicit.
- `tomllib.load()` (binary) and `tomllib.loads()` / `json.loads()` with `encoding="utf-8"` fail on UTF-8 BOM
  files saved by Windows editors or PowerShell 5.1; require `utf-8-sig`.
- Printing `json.dumps(..., ensure_ascii=False)` to stdout without reconfiguring UTF-8 crashes on Windows
  `cp1252` pipes when output contains em-dashes or non-ASCII text.
- Fixed `.with_suffix("*.tmp")` names collide on concurrent atomic writes.
"""

import ast
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = REPO_ROOT / "skills"
TOOLS_DIR = REPO_ROOT / "tools"


def _production_py_files() -> list[Path]:
    files = list(sorted(SKILLS_DIR.rglob("*.py")))
    for path in sorted(TOOLS_DIR.rglob("*.py")):
        if "/tests/" not in path.as_posix() and not path.name.startswith("test_"):
            files.append(path)
    return files


def _call_encoding(call: ast.Call) -> str | None:
    encoding = None
    if call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
        encoding = call.args[0].value
    for kw in call.keywords:
        if kw.arg == "encoding" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
            encoding = kw.value.value
    return encoding


class FileIoHygieneTest(unittest.TestCase):
    def test_scripts_set_newline_on_write_text(self):
        violations: list[str] = []
        files = _production_py_files()
        for path in files:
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
        self.assertGreater(len(files), 0, "no scripts found")
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_read_toml_and_json_with_utf8_sig(self):
        violations: list[str] = []
        for path in _production_py_files():
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            rel = path.relative_to(REPO_ROOT).as_posix()
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                    continue
                if isinstance(node.func.value, ast.Name) and node.func.value.id == "tomllib":
                    if node.func.attr == "load":
                        violations.append(
                            f'{rel}:{node.lineno}: tomllib.load() rejects UTF-8 BOM; use tomllib.loads(path.read_text(encoding="utf-8-sig"))'
                        )
                        continue
                    if node.func.attr != "loads":
                        continue
                elif isinstance(node.func.value, ast.Name) and node.func.value.id == "json":
                    if node.func.attr != "loads":
                        continue
                else:
                    continue

                module = node.func.value.id
                for sub in ast.walk(node):
                    if not (
                        isinstance(sub, ast.Call)
                        and isinstance(sub.func, ast.Attribute)
                        and sub.func.attr in ("read_text", "decode")
                    ):
                        continue
                    encoding = _call_encoding(sub)
                    if encoding != "utf-8-sig":
                        violations.append(
                            f"{rel}:{sub.lineno}: {module}.loads() uses {sub.func.attr}() with encoding={encoding!r}; "
                            'require "utf-8-sig"'
                        )
        self.assertEqual(violations, [], "\n".join(violations))

    def test_shipped_scripts_reconfigure_stdout_when_printing_non_ascii_json(self):
        violations: list[str] = []
        for path in sorted(SKILLS_DIR.rglob("*.py")):
            raw = path.read_text(encoding="utf-8-sig")
            if "ensure_ascii=False" not in raw:
                continue
            prints_json = any("print(" in line and "ensure_ascii=False" in line for line in raw.splitlines())
            if prints_json and "reconfigure(" not in raw:
                rel = path.relative_to(REPO_ROOT).as_posix()
                violations.append(
                    f"{rel}: prints json.dumps(..., ensure_ascii=False) without sys.stdout.reconfigure(encoding='utf-8') for Windows"
                )
        self.assertEqual(violations, [], "\n".join(violations))

    def test_shipped_scripts_do_not_use_fixed_tmp_suffix(self):
        violations: list[str] = []
        for path in sorted(SKILLS_DIR.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            rel = path.relative_to(REPO_ROOT).as_posix()
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "with_suffix"
                    and node.args
                ):
                    arg = node.args[0]
                    is_tmp = (
                        isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.endswith(".tmp")
                    ) or (
                        isinstance(arg, ast.BinOp)
                        and isinstance(arg.right, ast.Constant)
                        and isinstance(arg.right.value, str)
                        and arg.right.value.endswith(".tmp")
                    )
                    if is_tmp:
                        violations.append(
                            f"{rel}:{node.lineno}: fixed .tmp suffix collides under concurrency; include random hex in temp filename"
                        )
        self.assertEqual(violations, [], "\n".join(violations))


if __name__ == "__main__":
    unittest.main()
