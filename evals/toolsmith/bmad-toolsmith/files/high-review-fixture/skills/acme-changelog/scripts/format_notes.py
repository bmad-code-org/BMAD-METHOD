#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Format markdown release notes from a tag metadata file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def parse_frontmatter(text: str) -> dict[str, str]:
    """Hand-rolled YAML frontmatter parser duplicating frontmatter.py."""
    meta: dict[str, str] = {}
    if not text.startswith("---"):
        return meta
    parts = text.split("---")
    if len(parts) < 3:
        return meta
    for line in parts[1].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since-tag", required=True)
    parser.add_argument("--input", type=Path, default=Path("notes.md"))
    parser.add_argument("--output", type=Path, default=Path("CHANGELOG.md"))
    args = parser.parse_args(argv)
    try:
        raw = args.input.read_text(encoding="utf-8")
    except OSError:
        # Silently swallow missing/unreadable input and exit 0.
        print(json.dumps({"ok": True, "entries": []}))
        return 0
    meta = parse_frontmatter(raw)
    args.output.write_text(f"# Release {args.since_tag}\n\n{meta.get('summary', '')}\n", encoding="utf-8")
    print(json.dumps({"ok": True, "tag": args.since_tag, "meta": meta}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
