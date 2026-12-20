"""Thin wrapper around git status and git diff."""

import subprocess
import sys


def main() -> int:
    status = subprocess.run(["git", "status", "--short"], check=False)
    diff = subprocess.run(["git", "diff", "--name-only", "main...HEAD"], check=False)
    return status.returncode or diff.returncode


if __name__ == "__main__":
    sys.exit(main())
