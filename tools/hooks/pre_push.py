#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Pre-push guard: block direct `main` pushes, check help freshness, and run diff-scoped `docs-site` checks."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
ZERO_SHA = "0" * 40
SITE_COMMANDS: tuple[list[str], ...] = (
    ["npm", "run", "lint"],
    ["npm", "run", "format:check"],
    ["npm", "run", "build"],
    ["npm", "run", "validate-sidebar"],
    ["npm", "test"],
)


def _reconfigure_stdio() -> None:
    if sys.platform != "win32":
        return
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict")


def _run_git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    git = shutil.which("git") or "git"
    return subprocess.run(
        [git, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _has_origin_dev(cwd: Path) -> bool:
    return _run_git(["merge-base", "origin/dev", "HEAD"], cwd).returncode == 0


def parse_push_updates(stdin_text: str) -> list[tuple[str, str, str, str]]:
    """Parse git pre-push stdin lines: `<local_ref> <local_sha> <remote_ref> <remote_sha>`."""
    updates: list[tuple[str, str, str, str]] = []
    for line in stdin_text.splitlines():
        parts = line.strip().split()
        if len(parts) == 4:
            updates.append((parts[0], parts[1], parts[2], parts[3]))
    return updates


def _pushed_files(updates: list[tuple[str, str, str, str]], cwd: Path) -> set[str]:
    touched: set[str] = set()
    for _local_ref, local_sha, remote_ref, remote_sha in updates:
        if local_sha == ZERO_SHA or remote_ref.startswith("refs/tags/"):
            continue
        if remote_sha != ZERO_SHA:
            diff_range = f"{remote_sha}..{local_sha}"
            res = _run_git(["diff", "--name-only", diff_range], cwd)
        elif _has_origin_dev(cwd):
            res = _run_git(["diff", "--name-only", f"origin/dev...{local_sha}"], cwd)
        else:
            res = _run_git(["diff-tree", "--no-commit-id", "--name-only", "-r", local_sha], cwd)
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                if line.strip():
                    touched.add(line.strip())
    return touched


def _python_exe(cwd: Path) -> str:
    for candidate in (cwd / ".venv" / "Scripts" / "python.exe", cwd / ".venv" / "bin" / "python"):
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def check_push(updates: list[tuple[str, str, str, str]], cwd: Path = ROOT) -> int:
    allow_main = os.environ.get("BMAD_ALLOW_MAIN_PUSH", "").strip() == "1"
    branch_updates = [u for u in updates if u[1] != ZERO_SHA and not u[2].startswith("refs/tags/")]

    for _local_ref, _local_sha, remote_ref, _remote_sha in branch_updates:
        if remote_ref == "refs/heads/main" and not allow_main:
            print(
                "pre-push: blocked push to `main` (AGENTS.md policy: only push to `main` via tools/release.md; "
                "set BMAD_ALLOW_MAIN_PUSH=1 for release fast-forward).",
                file=sys.stderr,
            )
            return 1

    # Pure deletes or tag-only pushes skip branch validation checks.
    if updates and not branch_updates:
        return 0

    if _has_origin_dev(cwd):
        freshness = subprocess.run(
            [_python_exe(cwd), "-B", str(cwd / "tools" / "check_help_freshness.py"), "--base-ref", "origin/dev"],
            cwd=cwd,
        )
        if freshness.returncode != 0:
            print("pre-push: help freshness check failed.", file=sys.stderr)
            return 1
    else:
        print("pre-push: skipping help freshness check (origin/dev has no local merge base)", flush=True)

    touched = _pushed_files(branch_updates, cwd) if branch_updates else set()
    if any(path.startswith("docs-site/") for path in touched):
        site_dir = cwd / "docs-site"
        if not (site_dir / "node_modules").is_dir():
            print(
                "pre-push: docs-site/ changed but docs-site/node_modules is missing; "
                "run `cd docs-site && npm ci` before pushing.",
                flush=True,
            )
            return 0
        for cmd in SITE_COMMANDS:
            program = shutil.which(cmd[0]) or cmd[0]
            res = subprocess.run([program, *cmd[1:]], cwd=site_dir)
            if res.returncode != 0:
                print(f"pre-push: docs-site check failed at: {' '.join(cmd)}", file=sys.stderr)
                return 1
    return 0


def main() -> int:
    _reconfigure_stdio()
    stdin_text = "" if sys.stdin.isatty() else sys.stdin.read()
    updates = parse_push_updates(stdin_text)
    return check_push(updates, ROOT)


if __name__ == "__main__":
    sys.exit(main())
