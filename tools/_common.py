"""Shared utilities for repository tooling scripts under `tools/`."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def reconfigure_stdio() -> None:
    """Reconfigure stdout/stderr for UTF-8 on Windows pipes while preserving error handlers."""
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")


def has_origin_dev(repo_root: Path) -> bool:
    """Return True when `origin/dev` shares a merge base with HEAD."""
    res = subprocess.run(
        ["git", "merge-base", "origin/dev", "HEAD"],
        cwd=repo_root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return res.returncode == 0
