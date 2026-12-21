"""Run every check CI runs, in the same order.

Usage: uv run --frozen tools/quality.py
Requires `uv sync --frozen` and `npm ci` in docs-site/ to have run.

The Python side (ruff, rumdl, yamllint, yamlfix, JSON, validators, pytest) is
the pre-commit hook set over the whole tree, followed by the help freshness gate
against `origin/dev` when available. The docs-site side is that directory's
own npm scripts.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)
from _common import has_origin_dev, reconfigure_stdio  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "docs-site"

PYTHON_STEP: tuple[Path, list[str]] = (
    ROOT,
    ["uv", "run", "--frozen", "pre-commit", "run", "--all-files", "--show-diff-on-failure"],
)
FRESHNESS_STEPS: list[tuple[Path, list[str]]] = [
    (
        ROOT,
        [
            "uv",
            "run",
            "--frozen",
            "python",
            "tools/check_help_freshness.py",
            "--base-ref",
            "origin/dev",
            "--working-tree",
        ],
    ),
    (
        ROOT,
        [
            "uv",
            "run",
            "--frozen",
            "python",
            "tools/check_diagram_freshness.py",
            "--base-ref",
            "origin/dev",
            "--working-tree",
        ],
    ),
]
SITE_STEPS: list[tuple[Path, list[str]]] = [
    (SITE, ["npm", "run", "lint"]),
    (SITE, ["npm", "run", "format:check"]),
    (SITE, ["npm", "run", "build"]),
    (SITE, ["npm", "run", "validate-sidebar"]),
    (SITE, ["npm", "test"]),
]


def main() -> int:
    steps: list[tuple[Path, list[str]]] = [PYTHON_STEP]
    if has_origin_dev(ROOT):
        steps.extend(FRESHNESS_STEPS)
    else:
        print("note: skipping freshness checks (origin/dev has no local merge base)", flush=True)
    steps.extend(SITE_STEPS)

    for cwd, step in steps:
        where = "" if cwd == ROOT else f" (in {cwd.relative_to(ROOT)})"
        print(f"\n${where} {' '.join(step)}", flush=True)
        # npm is npm.cmd on Windows, which CreateProcess does not find by its bare name.
        program = shutil.which(step[0]) or step[0]
        if subprocess.run([program, *step[1:]], cwd=cwd).returncode != 0:
            print(f"quality: failed at: {' '.join(step)}", file=sys.stderr)
            return 1
    print("\nquality: all checks passed")
    return 0


if __name__ == "__main__":
    reconfigure_stdio()
    sys.exit(main())
