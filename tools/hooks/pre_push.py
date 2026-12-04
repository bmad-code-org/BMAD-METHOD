#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Pre-push guard: block direct `main` pushes, check help freshness, and run diff-scoped `docs-site` checks.

Note: When invoked through `pre-commit` 4.x (`stages: [pre-push]`), `pre-commit` consumes Git's stdin
and forwards only the first pushed ref via `PRE_COMMIT_*` env vars. Multi-ref pushes are additionally
guarded by `PreToolUse` (`tools/hooks/checks/pre_tool.py`) and GitHub branch protection on `main`.
"""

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


def updates_from_pre_commit_env(
    env: dict[str, str] | os._Environ[str] | None = None,
) -> list[tuple[str, str, str, str]]:
    """Reconstruct push ref update from `pre-commit` 4.x `PRE_COMMIT_*` env vars.

    `pre-commit` consumes Git's `pre-push` stdin itself and passes push ref details via
    `PRE_COMMIT_LOCAL_BRANCH`, `PRE_COMMIT_REMOTE_BRANCH`, `PRE_COMMIT_FROM_REF`, and `PRE_COMMIT_TO_REF`.
    """
    source = os.environ if env is None else env
    remote_ref = source.get("PRE_COMMIT_REMOTE_BRANCH", "").strip()
    local_ref = source.get("PRE_COMMIT_LOCAL_BRANCH", "").strip()
    local_sha = source.get("PRE_COMMIT_TO_REF", "").strip()
    remote_sha = source.get("PRE_COMMIT_FROM_REF", "").strip() or ZERO_SHA
    if not (remote_ref or local_sha):
        return []
    return [(local_ref or "HEAD", local_sha or "HEAD", remote_ref, remote_sha)]


def _pushed_files(updates: list[tuple[str, str, str, str]], cwd: Path) -> set[str]:
    touched: set[str] = set()
    if not updates:
        if _has_origin_dev(cwd):
            res = _run_git(["diff", "--name-only", "origin/dev...HEAD"], cwd)
            if res.returncode == 0:
                touched.update(line.strip() for line in res.stdout.splitlines() if line.strip())
        return touched

    for _local_ref, local_sha, remote_ref, remote_sha in updates:
        if local_sha == ZERO_SHA or remote_ref.startswith("refs/tags/"):
            continue
        res = None
        if remote_sha != ZERO_SHA:
            res = _run_git(["diff", "--name-only", f"{remote_sha}..{local_sha}"], cwd)
        if (res is None or res.returncode != 0) and _has_origin_dev(cwd):
            res = _run_git(["diff", "--name-only", f"origin/dev...{local_sha}"], cwd)
        if res is None or res.returncode != 0:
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

    # Guard `main` across ALL updates, including branch deletion pushes (`local_sha == ZERO_SHA`).
    for _local_ref, _local_sha, remote_ref, _remote_sha in updates:
        if remote_ref in ("refs/heads/main", "main") and not allow_main:
            print(
                "pre-push: blocked push/delete targeting `main` (AGENTS.md policy: follow `tools/release.md` for releases).",
                file=sys.stderr,
            )
            return 1

    branch_updates = [u for u in updates if u[1] != ZERO_SHA and not u[2].startswith("refs/tags/")]

    # Pure deletes (of non-main branches) or tag-only pushes skip branch validation checks.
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

    touched = _pushed_files(branch_updates, cwd)
    if any(path.startswith("docs-site/") for path in touched):
        site_dir = cwd / "docs-site"
        if not (site_dir / "node_modules").is_dir():
            print(
                "pre-push: docs-site/ changed but docs-site/node_modules is missing; "
                "run `cd docs-site && npm ci` before pushing.",
                file=sys.stderr,
            )
            return 1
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
    updates = parse_push_updates(stdin_text) or updates_from_pre_commit_env()
    return check_push(updates, ROOT)


if __name__ == "__main__":
    sys.exit(main())
