#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Validate bmod.toml manifests in a repository using the installed bmad skill's validator."""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

SKILL_ROOT = Path(__file__).resolve().parent.parent


def candidate_bmad_dirs(roots: list[Path]) -> list[Path]:
    candidates: list[Path] = []
    for root in roots:
        candidates.append(root / "bmad")
        candidates.append(root / "core-tools" / "bmad")
    candidates.append(SKILL_ROOT.parent / "bmad")
    if len(SKILL_ROOT.parents) > 1:
        candidates.append(SKILL_ROOT.parents[1] / "core-tools" / "bmad")
    try:
        home = Path.home()
    except RuntimeError:
        home = None
    if home is not None:
        candidates.extend(
            [
                home / ".agents" / "skills" / "bmad",
                home / ".claude" / "skills" / "bmad",
            ]
        )
    return candidates


def find_validator(roots: list[Path]) -> Path | None:
    for folder in candidate_bmad_dirs(roots):
        candidate = folder / "scripts" / "validate_manifests.py"
        if candidate.is_file():
            return candidate
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate every bmod.toml under a skills directory.")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
        help="repository to check (default: the current directory)",
    )
    parser.add_argument(
        "--skills-dir",
        type=Path,
        default=None,
        help="explicit skills directory to validate instead of <project-root>/skills",
    )
    parser.add_argument(
        "--root",
        type=Path,
        action="append",
        default=[],
        help="trusted skills folder to locate the bmad skill in (repeatable)",
    )
    args = parser.parse_args(argv)
    project_root = args.project_root.resolve()
    if not project_root.is_dir():
        parser.error(f"not a directory: {args.project_root}")
    skills_dir = args.skills_dir.resolve() if args.skills_dir is not None else None
    if skills_dir is not None and not skills_dir.is_dir():
        parser.error(f"not a directory: {args.skills_dir}")
    validator_path = find_validator([root.resolve() for root in args.root])
    if validator_path is None:
        print(
            "error: bmad skill not found; install it with `npx skills add bmad-code-org/BMAD-METHOD --skill bmad`",
            file=sys.stderr,
        )
        return 1
    spec = importlib.util.spec_from_file_location("bmad_validate_manifests", validator_path)
    if spec is None or spec.loader is None:
        print(f"error: cannot load manifest validator at {validator_path}", file=sys.stderr)
        return 1
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if skills_dir is None:
        return int(module.main(["--project-root", str(project_root)]))
    is_single_skill = (skills_dir / "SKILL.md").is_file() or (skills_dir / "bmod.toml").is_file()
    if skills_dir.name == "skills" and not is_single_skill:
        return int(module.main(["--project-root", str(skills_dir.parent)]))
    with tempfile.TemporaryDirectory() as tmp:
        staged_skills = Path(tmp) / "skills"
        if is_single_skill:
            staged_skills.mkdir()
            target_link = staged_skills / skills_dir.name
        else:
            target_link = staged_skills
        try:
            target_link.symlink_to(skills_dir, target_is_directory=True)
        except OSError:
            shutil.copytree(skills_dir, target_link, symlinks=True)
        return int(module.main(["--project-root", tmp]))


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
