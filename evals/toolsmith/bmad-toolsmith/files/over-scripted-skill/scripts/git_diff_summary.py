#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Print git diff --stat against a base ref."""

from __future__ import annotations

import argparse
import subprocess
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Print git diff --stat against a base ref.")
    parser.add_argument("--base", default="main", help="Base git ref to diff against.")
    args = parser.parse_args()
    proc = subprocess.run(["git", "diff", "--stat", f"{args.base}...HEAD"], check=False)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
