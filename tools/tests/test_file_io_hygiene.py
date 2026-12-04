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

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = REPO_ROOT / "skills"
TOOLS_DIR = REPO_ROOT / "tools"


def _production_py_files() -> list[Path]:
    files = list(sorted(SKILLS_DIR.rglob("*.py")))
    for path in sorted(TOOLS_DIR.rglob("*.py")):
        if "tests" not in path.relative_to(TOOLS_DIR).parts and not path.name.startswith("test_"):
            files.append(path)
    return files


def _call_str_arg(call: ast.Call, pos: int, kw_name: str) -> str | None:
    if len(call.args) > pos and isinstance(call.args[pos], ast.Constant) and isinstance(call.args[pos].value, str):
        return call.args[pos].value
    for kw in call.keywords:
        if kw.arg == kw_name and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
            return kw.value.value
    return None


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
            rel = path.relative_to(REPO_ROOT).as_posix()
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "write_text"
                ):
                    if "newline" not in {kw.arg for kw in node.keywords}:
                        violations.append(f"{rel}:{node.lineno}: Path.write_text() missing explicit newline=")
        self.assertGreater(len(files), 0, "no scripts found")
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_set_encoding_and_newline_on_text_open(self):
        violations: list[str] = []
        for path in _production_py_files():
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            rel = path.relative_to(REPO_ROOT).as_posix()
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                is_builtin_open = isinstance(node.func, ast.Name) and node.func.id == "open"
                is_path_open = (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "open"
                    and not (
                        isinstance(node.func.value, ast.Name)
                        and node.func.value.id in ("os", "tarfile", "zipfile", "gzip")
                    )
                )
                if not (is_builtin_open or is_path_open):
                    continue
                mode = _call_str_arg(node, 1 if is_builtin_open else 0, "mode") or "r"
                if "b" in mode:
                    continue
                kw_names = {kw.arg for kw in node.keywords}
                if "encoding" not in kw_names:
                    violations.append(f"{rel}:{node.lineno}: open(mode={mode!r}) missing explicit encoding=")
                if any(ch in mode for ch in ("w", "a", "x", "+")) and "newline" not in kw_names:
                    violations.append(f"{rel}:{node.lineno}: open(mode={mode!r}) missing explicit newline=")
        self.assertEqual(violations, [], "\n".join(violations))

    def test_scripts_set_encoding_on_subprocess_text_mode(self):
        violations: list[str] = []
        for path in _production_py_files():
            tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
            rel = path.relative_to(REPO_ROOT).as_posix()
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                    continue
                if not (isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess"):
                    continue
                if node.func.attr not in ("run", "Popen", "check_output"):
                    continue
                kws = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                text_mode = any(
                    isinstance(kws.get(flag), ast.Constant) and kws[flag].value is True
                    for flag in ("text", "universal_newlines")
                )
                if text_mode and "encoding" not in kws:
                    violations.append(
                        f"{rel}:{node.lineno}: subprocess.{node.func.attr}(text=True) missing explicit encoding="
                    )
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
                    encoding = _call_str_arg(sub, 0, "encoding")
                    if encoding != "utf-8-sig":
                        violations.append(
                            f"{rel}:{sub.lineno}: {module}.loads() uses {sub.func.attr}() with encoding={encoding!r}; "
                            'require "utf-8-sig"'
                        )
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
                call for call in reconfig_calls if (_call_str_arg(call, 0, "encoding") or "").lower() == "utf-8"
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
