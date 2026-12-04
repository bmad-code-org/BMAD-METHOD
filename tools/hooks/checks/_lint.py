"""Shared fast deterministic linters reused across PostToolUse and Stop checks."""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

CANONICAL_FRONTMATTER = "skills/core-tools/bmad/scripts/frontmatter.py"
VENDORED_FRONTMATTER_PATHS = (
    "skills/core-tools/bmad-brainstorming/scripts/frontmatter.py",
    "skills/core-tools/bmad-customize/scripts/frontmatter.py",
    "skills/core-tools/bmad-deep-recon/scripts/frontmatter.py",
    "skills/core-tools/bmad-facilitate/scripts/frontmatter.py",
    "skills/core-tools/bmad-shard-pro/scripts/frontmatter.py",
    "skills/creative/bmad-creative-agent-director/scripts/frontmatter.py",
    "skills/method/bmad-agent-po/scripts/frontmatter.py",
    "skills/method/bmod-method/scripts/frontmatter.py",
    "skills/toolsmith/bmad-eval/scripts/frontmatter.py",
    "skills/toolsmith/bmad-toolsmith/scripts/frontmatter.py",
    "skills/toolsmith/bmad-toolsmith/shapes/memory-agent/assets/frontmatter-template.py",
)

_INLINE_BLOCK_RE = re.compile(r"^# /// script\n(?P<body>(?:^#(?: .*)?\n)+?)^# ///$", re.MULTILINE)
_REQUIRES_RE = re.compile(r'^#\s*requires-python\s*=\s*"([^"]*)"', re.MULTILINE)


def _call_str_arg(call: ast.Call, pos: int, kw_name: str) -> str | None:
    if len(call.args) > pos and isinstance(call.args[pos], ast.Constant) and isinstance(call.args[pos].value, str):
        return call.args[pos].value
    for kw in call.keywords:
        if kw.arg == kw_name and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
            return kw.value.value
    return None


def _project_python_floor(repo_root: Path) -> str | None:
    pyproject = repo_root / "pyproject.toml"
    if not pyproject.is_file():
        return None
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8-sig"))
    except (OSError, tomllib.TOMLDecodeError):
        return None
    floor = data.get("project", {}).get("requires-python")
    return floor if isinstance(floor, str) else None


def check_skill_script_hygiene(repo_root: Path, rel_paths: list[str]) -> list[str]:
    """Fast single-file AST hygiene check mirroring `test_file_io_hygiene.py` and `test_python_floor.py`."""
    violations: list[str] = []
    project_floor = _project_python_floor(repo_root)

    for rel in rel_paths:
        if not rel.endswith(".py") or not (rel.startswith("skills/") or rel.startswith("tools/")):
            continue
        if rel.startswith("tools/tests/") or "/tests/" in rel:
            continue
        path = repo_root / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
            tree = ast.parse(text, filename=str(path))
        except (OSError, SyntaxError) as exc:
            violations.append(f"{rel}: parse error: {exc}")
            continue

        if project_floor:
            block = _INLINE_BLOCK_RE.search(text)
            if block:
                req = _REQUIRES_RE.search(block.group("body"))
                if req and req.group(1) != project_floor:
                    violations.append(
                        f"{rel}: PEP 723 requires-python={req.group(1)!r} does not match pyproject.toml {project_floor!r}"
                    )

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            # Path.write_text(..., newline=...)
            if isinstance(node.func, ast.Attribute) and node.func.attr == "write_text":
                if "newline" not in {kw.arg for kw in node.keywords}:
                    violations.append(f"{rel}:{node.lineno}: write_text() missing explicit newline=")
            # Text open() encoding / newline
            is_builtin_open = isinstance(node.func, ast.Name) and node.func.id == "open"
            is_path_open = (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "open"
                and not (
                    isinstance(node.func.value, ast.Name) and node.func.value.id in ("os", "tarfile", "zipfile", "gzip")
                )
            )
            if is_builtin_open or is_path_open:
                mode = _call_str_arg(node, 1 if is_builtin_open else 0, "mode") or "r"
                if "b" not in mode:
                    kw_names = {kw.arg for kw in node.keywords}
                    if "encoding" not in kw_names:
                        violations.append(f"{rel}:{node.lineno}: open(mode={mode!r}) missing explicit encoding=")
                    if any(ch in mode for ch in ("w", "a", "x", "+")) and "newline" not in kw_names:
                        violations.append(f"{rel}:{node.lineno}: open(mode={mode!r}) missing explicit newline=")
            # subprocess.*(text=True) encoding
            if (
                isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr in ("run", "Popen", "check_output")
            ):
                kws = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                text_mode = any(
                    isinstance(kws.get(flag), ast.Constant) and kws[flag].value is True
                    for flag in ("text", "universal_newlines")
                )
                if text_mode and "encoding" not in kws:
                    violations.append(
                        f"{rel}:{node.lineno}: subprocess.{node.func.attr}(text=True) missing explicit encoding="
                    )
            # tomllib.load() / utf-8-sig
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                mod = node.func.value.id
                if mod == "tomllib" and node.func.attr == "load":
                    violations.append(f"{rel}:{node.lineno}: tomllib.load() rejects BOM; use tomllib.loads(utf-8-sig)")
                elif (mod == "tomllib" and node.func.attr == "loads") or (mod == "json" and node.func.attr == "loads"):
                    for sub in ast.walk(node):
                        if (
                            isinstance(sub, ast.Call)
                            and isinstance(sub.func, ast.Attribute)
                            and sub.func.attr in ("read_text", "decode")
                        ):
                            enc = _call_str_arg(sub, 0, "encoding")
                            if enc != "utf-8-sig":
                                violations.append(
                                    f'{rel}:{sub.lineno}: {mod}.loads() reads with encoding={enc!r}; require "utf-8-sig"'
                                )
    return violations


def check_vendored_frontmatter_sync(repo_root: Path) -> list[str]:
    """Verify all vendored frontmatter.py copies match the canonical file byte-for-byte (LF-normalized)."""
    canonical = repo_root / CANONICAL_FRONTMATTER
    if not canonical.is_file():
        return []
    expected = canonical.read_bytes().replace(b"\r\n", b"\n")
    stale: list[str] = []
    for rel in VENDORED_FRONTMATTER_PATHS:
        target = repo_root / rel
        if not target.is_file():
            stale.append(f"{rel}: missing vendored copy")
        elif target.read_bytes().replace(b"\r\n", b"\n") != expected:
            stale.append(f"{rel}: out of sync with {CANONICAL_FRONTMATTER}")
    return stale


def _find_skill_dir_by_name(repo_root: Path, skill_name: str) -> Path | None:
    for candidate in sorted((repo_root / "skills").glob(f"*/{skill_name}")):
        if candidate.is_dir() and (candidate / "customize.toml").is_file():
            return candidate
    return None


def _run_resolve_customization_check(repo_root: Path, skill_dir: Path) -> list[str]:
    resolver = repo_root / "skills" / "core-tools" / "bmad" / "scripts" / "resolve_customization.py"
    if not resolver.is_file():
        return []
    try:
        res = subprocess.run(
            [
                sys.executable,
                "-B",
                str(resolver),
                "--check",
                "--no-workspace",
                "--project-root",
                str(repo_root),
                "--skill",
                str(skill_dir),
            ],
            cwd=repo_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5.0,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if res.returncode == 0:
        return []
    errors: list[str] = []
    try:
        report = json.loads(res.stdout)
    except ValueError:
        detail = (res.stderr or res.stdout).strip()
        return [f"{skill_dir.name}: customization check failed: {detail}"] if detail else []
    for err in report.get("errors", []):
        if isinstance(err, dict):
            source = err.get("file") or err.get("source") or skill_dir.name
            msg = err.get("message") or str(err)
            errors.append(f"{source}: {msg}")
        else:
            errors.append(str(err))
    return errors


def check_custom_toml(repo_root: Path, rel_paths: list[str]) -> list[str]:
    """Lint `_bmad/custom/**/*.toml` syntax (utf-8-sig) and schema via `resolve_customization.py --check`."""
    errors: list[str] = []
    checked_skills: set[Path] = set()

    for rel in rel_paths:
        if not rel.startswith("_bmad/custom/") or not rel.endswith(".toml"):
            continue
        path = repo_root / rel
        if not path.is_file():
            continue
        try:
            tomllib.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"{rel}: invalid TOML: {exc}")
            continue

        # Only direct children of `_bmad/custom/` are loaded by resolve_customization.py.
        if Path(rel).parent.as_posix() != "_bmad/custom":
            continue

        name = path.name
        if name in ("config.toml", "config.user.toml"):
            continue
        if name in ("rules.toml", "rules.user.toml"):
            for cust in sorted((repo_root / "skills").glob("*/*/customize.toml")):
                skill_dir = cust.parent
                if skill_dir not in checked_skills:
                    checked_skills.add(skill_dir)
                    errors.extend(_run_resolve_customization_check(repo_root, skill_dir))
            continue

        skill_name = name.removesuffix(".user.toml").removesuffix(".toml")
        skill_dir = _find_skill_dir_by_name(repo_root, skill_name)
        if skill_dir is not None and skill_dir not in checked_skills:
            checked_skills.add(skill_dir)
            errors.extend(_run_resolve_customization_check(repo_root, skill_dir))

    return list(dict.fromkeys(errors))
