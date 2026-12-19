"""Single-sourced repository invariants shared by tests and tooling.

Centralizes:
- Vendored `frontmatter.py` path table and byte-parity check
- Official PEP 723 inline script metadata parsing via `tomllib.loads()`
- Context-free AST checks for cross-platform file I/O hygiene (`newline=`, `encoding=`,
  `utf-8-sig` for TOML/JSON, Windows UTF-8 stdout reconfiguration, and non-colliding temp files)
"""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
TOOLS_DIR = REPO_ROOT / "tools"

CANONICAL_FRONTMATTER_REL = "skills/core-tools/bmad/scripts/frontmatter.py"

VENDORED_FRONTMATTER_PATHS: tuple[str, ...] = (
    "skills/core-tools/bmad-brainstorming/scripts/frontmatter.py",
    "skills/core-tools/bmad-customize/scripts/frontmatter.py",
    "skills/core-tools/bmad-deep-recon/scripts/frontmatter.py",
    "skills/core-tools/bmad-distill/scripts/frontmatter.py",
    "skills/core-tools/bmad-facilitate/scripts/frontmatter.py",
    "skills/core-tools/bmad-shard-pro/scripts/frontmatter.py",
    "skills/creative/bmad-creative-agent-director/scripts/frontmatter.py",
    "skills/method/bmad-agent-po/scripts/frontmatter.py",
    "skills/method/bmod-method/scripts/frontmatter.py",
    "skills/toolsmith/bmad-eval/scripts/frontmatter.py",
    "skills/toolsmith/bmad-toolsmith/scripts/frontmatter.py",
    "skills/toolsmith/bmad-toolsmith/shapes/memory-agent/assets/frontmatter-template.py",
)

# Official PEP 723 inline metadata block pattern (run on LF-normalized text so CRLF works cleanly).
PEP723_REGEX = re.compile(r"(?m)^# /// (?P<type>[a-zA-Z0-9-]+)$\s(?P<content>(^#(| .*)$\s)+)^# ///$")


def vendored_frontmatter_paths(repo_root: Path = REPO_ROOT) -> tuple[Path, ...]:
    """Return resolved `Path` objects for all vendored `frontmatter.py` copies."""
    return tuple(repo_root / rel for rel in VENDORED_FRONTMATTER_PATHS)


def canonical_frontmatter_path(repo_root: Path = REPO_ROOT) -> Path:
    """Return the canonical `frontmatter.py` path."""
    return repo_root / CANONICAL_FRONTMATTER_REL


def _lf_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def check_vendored_frontmatter(repo_root: Path = REPO_ROOT) -> list[str]:
    """Return violation messages for any missing or out-of-sync vendored `frontmatter.py` copy."""
    canonical = canonical_frontmatter_path(repo_root)
    if not canonical.is_file():
        return [f"missing canonical frontmatter.py: {CANONICAL_FRONTMATTER_REL}"]
    expected = _lf_bytes(canonical)
    violations: list[str] = []
    for rel in VENDORED_FRONTMATTER_PATHS:
        copy = repo_root / rel
        if not copy.is_file():
            violations.append(f"missing vendored copy: {rel}")
        elif _lf_bytes(copy) != expected:
            violations.append(f"stale vendored copy: {rel}")
    return violations


def read_pep723_metadata(source: str, block_type: str = "script") -> dict | None:
    """Parse a PEP 723 inline metadata block with `tomllib.loads()`.

    Handles CRLF line endings and all valid TOML syntax (including single-quoted strings).
    Raises `ValueError` if multiple blocks of `block_type` appear, or `tomllib.TOMLDecodeError`
    if the block contains invalid TOML.
    """
    normalized = source.replace("\r\n", "\n").replace("\r", "\n")
    matches = [m for m in PEP723_REGEX.finditer(normalized) if m.group("type") == block_type]
    if not matches:
        return None
    if len(matches) > 1:
        raise ValueError(f"Multiple PEP 723 {block_type!r} blocks found")
    body = "".join(
        line[2:] if line.startswith("# ") else line[1:]
        for line in matches[0].group("content").splitlines(keepends=True)
    )
    return tomllib.loads(body)


def declared_python_floor_from_text(source: str) -> str | None:
    """Return the `requires-python` string from `source`'s PEP 723 metadata, or `None` if absent."""
    meta = read_pep723_metadata(source)
    if meta is None:
        return None
    floor = meta.get("requires-python")
    return floor if isinstance(floor, str) else None


def declared_python_floor(path: Path) -> str | None:
    """Return the `requires-python` string from `path`'s PEP 723 metadata, or `None` if absent."""
    return declared_python_floor_from_text(path.read_text(encoding="utf-8-sig"))


def production_py_files(repo_root: Path = REPO_ROOT) -> list[Path]:
    """Return all non-test Python files under `skills/` and `tools/`."""
    skills_dir = repo_root / "skills"
    tools_dir = repo_root / "tools"
    files = list(sorted(skills_dir.rglob("*.py")))
    for path in sorted(tools_dir.rglob("*.py")):
        if "tests" not in path.relative_to(tools_dir).parts and not path.name.startswith("test_"):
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


def _parse_file(path: Path, repo_root: Path) -> tuple[ast.Module, str]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    rel = path.relative_to(repo_root).as_posix()
    return tree, rel


def find_write_text_newline_violations(tree: ast.AST, rel: str) -> list[str]:
    """Flag `Path.write_text()` calls missing an explicit `newline=` keyword argument."""
    violations: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "write_text"
            and "newline" not in {kw.arg for kw in node.keywords}
        ):
            violations.append(f"{rel}:{node.lineno}: Path.write_text() missing explicit newline=")
    return violations


def check_write_text_newline(path: Path, repo_root: Path = REPO_ROOT) -> list[str]:
    """Flag `Path.write_text()` calls missing an explicit `newline=` keyword argument."""
    tree, rel = _parse_file(path, repo_root)
    return find_write_text_newline_violations(tree, rel)


def find_text_open_violations(tree: ast.AST, rel: str) -> list[str]:
    """Flag text-mode `open()` / `Path.open()` calls missing `encoding=` or write `newline=`."""
    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        is_builtin_open = isinstance(node.func, ast.Name) and node.func.id == "open"
        is_path_open = (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "open"
            and not (
                isinstance(node.func.value, ast.Name) and node.func.value.id in ("os", "tarfile", "zipfile", "gzip")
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
    return violations


def check_text_open_encoding_and_newline(path: Path, repo_root: Path = REPO_ROOT) -> list[str]:
    """Flag text-mode `open()` / `Path.open()` calls missing `encoding=` or write `newline=`."""
    tree, rel = _parse_file(path, repo_root)
    return find_text_open_violations(tree, rel)


def find_subprocess_encoding_violations(tree: ast.AST, rel: str) -> list[str]:
    """Flag `subprocess.run/Popen/check_output(..., text=True)` calls missing `encoding=`."""
    violations: list[str] = []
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
            violations.append(f"{rel}:{node.lineno}: subprocess.{node.func.attr}(text=True) missing explicit encoding=")
    return violations


def check_subprocess_text_encoding(path: Path, repo_root: Path = REPO_ROOT) -> list[str]:
    """Flag `subprocess.run/Popen/check_output(..., text=True)` calls missing `encoding=`."""
    tree, rel = _parse_file(path, repo_root)
    return find_subprocess_encoding_violations(tree, rel)


def find_toml_json_utf8_sig_violations(tree: ast.AST, rel: str) -> list[str]:
    """Flag `tomllib.load()` and inline `tomllib.loads()`/`json.loads()` reads not using `utf-8-sig`."""
    violations: list[str] = []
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
    return violations


def check_toml_and_json_utf8_sig(path: Path, repo_root: Path = REPO_ROOT) -> list[str]:
    """Flag `tomllib.load()` and inline `tomllib.loads()`/`json.loads()` reads not using `utf-8-sig`."""
    tree, rel = _parse_file(path, repo_root)
    return find_toml_json_utf8_sig_violations(tree, rel)


def find_file_io_hygiene_violations(tree: ast.AST, rel: str) -> list[str]:
    """Run all context-free AST file-I/O hygiene checks on a parsed module."""
    return [
        *find_write_text_newline_violations(tree, rel),
        *find_text_open_violations(tree, rel),
        *find_subprocess_encoding_violations(tree, rel),
        *find_toml_json_utf8_sig_violations(tree, rel),
    ]


def check_cli_stdout_reconfigure(path: Path, repo_root: Path = REPO_ROOT) -> list[str]:
    """Flag shipped CLI scripts missing UTF-8 `reconfigure()` with `errors=` preserved."""
    if "assets/test-template.py" in path.as_posix():
        return []
    tree, rel = _parse_file(path, repo_root)
    if not _has_main_guard(tree):
        return []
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
    utf8_reconfig = [call for call in reconfig_calls if (_call_str_arg(call, 0, "encoding") or "").lower() == "utf-8"]
    if not utf8_reconfig or not has_stdout_ref:
        return [f"{rel}: CLI script missing sys.stdout.reconfigure(encoding='utf-8', errors=...) for Windows pipes"]
    violations: list[str] = []
    for call in utf8_reconfig:
        if "errors" not in {kw.arg for kw in call.keywords}:
            violations.append(
                f"{rel}:{call.lineno}: reconfigure() should pass errors=getattr(stream, 'errors', None) or 'strict'"
            )
    return violations


def check_fixed_tmp_suffix(path: Path, repo_root: Path = REPO_ROOT) -> list[str]:
    """Flag fixed `.tmp` suffixes in `Path.with_suffix()` calls."""
    tree, rel = _parse_file(path, repo_root)
    violations: list[str] = []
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
            is_tmp = (isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.endswith(".tmp")) or (
                is_fixed_left
                and isinstance(arg.right, ast.Constant)
                and isinstance(arg.right.value, str)
                and arg.right.value.endswith(".tmp")
            )
            if is_tmp:
                violations.append(
                    f"{rel}:{node.lineno}: fixed .tmp suffix collides under concurrency; include random hex in temp filename"
                )
    return violations
