"""Shared fast deterministic linters reused across PostToolUse and Stop checks."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tomllib
from pathlib import Path

from tools.repo_invariants import (
    CANONICAL_FRONTMATTER_REL as CANONICAL_FRONTMATTER,
)
from tools.repo_invariants import (
    VENDORED_FRONTMATTER_PATHS,
    find_file_io_hygiene_violations,
    find_subprocess_encoding_violations,
    find_text_open_violations,
    find_toml_json_utf8_sig_violations,
    find_write_text_newline_violations,
)
from tools.repo_invariants import (
    _call_str_arg as call_str_arg,
)
from tools.repo_invariants import (
    declared_python_floor_from_text as declared_python_floor,
)
from tools.repo_invariants import (
    read_pep723_metadata as parse_pep723_metadata,
)

__all__ = [
    "CANONICAL_FRONTMATTER",
    "VENDORED_FRONTMATTER_PATHS",
    "call_str_arg",
    "check_custom_toml",
    "check_skill_script_hygiene",
    "check_vendored_frontmatter_sync",
    "declared_python_floor",
    "find_file_io_hygiene_violations",
    "find_subprocess_encoding_violations",
    "find_text_open_violations",
    "find_toml_json_utf8_sig_violations",
    "find_write_text_newline_violations",
    "parse_pep723_metadata",
]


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
    """Fast single-file AST hygiene check sharing rules with `test_file_io_hygiene.py` and `test_python_floor.py`."""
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
            try:
                floor = declared_python_floor(text)
            except (ValueError, tomllib.TOMLDecodeError) as exc:
                violations.append(f"{rel}: invalid PEP 723 script metadata TOML: {exc}")
                floor = None
            if floor is not None and floor != project_floor:
                violations.append(
                    f"{rel}: PEP 723 requires-python={floor!r} does not match pyproject.toml {project_floor!r}"
                )

        violations.extend(find_file_io_hygiene_violations(tree, rel))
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
        if name in ("config.toml", "config.user.toml", "hooks.toml", "hooks.user.toml"):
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
