"""Repo-wide deterministic file-I/O and cross-platform hygiene checks over `skills/` and `tools/`.

Each check enforces a context-free invariant (no cross-variable dataflow heuristics):
- `Path.write_text()` and text-mode write `open()` specify `newline=` so Windows writes LF/controlled EOLs.
- Text-mode `open()` and `subprocess.*(..., text=True)` specify explicit `encoding=` (no Windows `cp1252` default).
- No binary `tomllib.load()`, and inline `tomllib.loads()` / `json.loads()` reads decode with `utf-8-sig`.
- Every shipped CLI entry point (`if __name__ == "__main__":`) reconfigures stdout for UTF-8 on Windows
  while preserving its `errors=` handler.
- No fixed `.with_suffix("*.tmp")` temp filenames in `skills/`.
"""

import ast
import unittest
from pathlib import Path

from tools.hooks.checks._lint import (
    call_str_arg,
    find_subprocess_encoding_violations,
    find_text_open_violations,
    find_toml_json_utf8_sig_violations,
    find_write_text_newline_violations,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = REPO_ROOT / "skills"
TOOLS_DIR = REPO_ROOT / "tools"


def _production_py_files() -> list[Path]:
    files = list(sorted(SKILLS_DIR.rglob("*.py")))
    for path in sorted(TOOLS_DIR.rglob("*.py")):
        if "tests" not in path.relative_to(TOOLS_DIR).parts and not path.name.startswith("test_"):
            files.append(path)
    return files


def _has_main_guard(tree: ast.Module) -> bool:
    for node in tree.body:
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if (
            isinstance(test, ast.Compare)
            and isinstance(test.left, ast.Name)
            and test.left.id == "__name__"
            and len(test.comparators) == 1
            and isinstance(test.comparators[0], ast.Constant)
            and test.comparators[0].value == "__main__"
        ):
            return True
    return False


class FileIoHygieneTest(unittest.TestCase):
    def test_scripts_set_newline_on_write_text(self):
        violations: list[str] = []
        files = _production_py_files()
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            violations.extend(find_write_text_newline_violations(tree, path.relative_to(REPO_ROOT).as_posix()))
        self.assertGreater(len(files), 0, "no scripts found")
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_set_encoding_and_newline_on_text_open(self):
        violations: list[str] = []
        for path in _production_py_files():
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            violations.extend(find_text_open_violations(tree, path.relative_to(REPO_ROOT).as_posix()))
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_set_encoding_on_subprocess_text_mode(self):
        violations: list[str] = []
        for path in _production_py_files():
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            violations.extend(find_subprocess_encoding_violations(tree, path.relative_to(REPO_ROOT).as_posix()))
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_read_toml_and_json_with_utf8_sig(self):
        violations: list[str] = []
        for path in _production_py_files():
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            violations.extend(find_toml_json_utf8_sig_violations(tree, path.relative_to(REPO_ROOT).as_posix()))
        self.assertEqual(violations, [], "\n".join(violations))

    def test_shipped_cli_scripts_reconfigure_stdout_with_errors_preserved(self):
        violations: list[str] = []
        for path in sorted(SKILLS_DIR.rglob("*.py")):
            if "assets/test-template.py" in path.as_posix():
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            if not _has_main_guard(tree):
                continue
            rel = path.relative_to(REPO_ROOT).as_posix()
            reconfig_calls = [
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and (
                    (isinstance(node.func, ast.Attribute) and node.func.attr == "reconfigure")
                    or (isinstance(node.func, ast.Name) and node.func.id == "reconfigure")
                )
            ]
            has_stdout_ref = any(
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "sys"
                and node.attr == "stdout"
                for node in ast.walk(tree)
            )
            utf8_reconfig = [
                call for call in reconfig_calls if (call_str_arg(call, 0, "encoding") or "").lower() == "utf-8"
            ]
            if not utf8_reconfig or not has_stdout_ref:
                violations.append(
                    f"{rel}: CLI script missing sys.stdout.reconfigure(encoding='utf-8', errors=...) for Windows pipes"
                )
                continue
            for call in utf8_reconfig:
                if "errors" not in {kw.arg for kw in call.keywords}:
                    violations.append(
                        f"{rel}:{call.lineno}: reconfigure() should pass errors=getattr(stream, 'errors', None) or 'strict'"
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
                    is_fixed_left = isinstance(arg, ast.BinOp) and (
                        isinstance(arg.left, ast.Constant)
                        or (isinstance(arg.left, ast.Attribute) and arg.left.attr == "suffix")
                    )
                    is_tmp = (
                        isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.endswith(".tmp")
                    ) or (
                        is_fixed_left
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
