#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Print the structural evidence for a skill review as one JSON object.

Run with a skill directory. check_skill supplies the file inventory, shape, mirror paths,
token estimates, trigger counts, script metadata and findings. Inspect findings in context
before recommending changes. An unreadable input exits with an error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_skill import scan_paths, scan_prepass, scan_scripts  # noqa: E402


def build(root: Path) -> dict:
    pre = scan_prepass(root, strict_read=True)
    scripts_result = scan_scripts(root)
    return {
        **pre,
        "scripts": [
            {
                "path": s["path"],
                "has_pep723": s["has_pep723"],
                "has_test": s["has_test"],
                "has_argparse": s["has_argparse"],
                **({"copy_of": s["copy_of"]} if "copy_of" in s else {}),
            }
            for s in scripts_result["scripts"]
        ],
        "path_findings": scan_paths(root)["findings"],
        "script_findings": scripts_result["findings"],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill", type=Path, help="skill folder to analyze")
    args = p.parse_args(argv)
    root = args.skill.expanduser().resolve()
    if not root.is_dir():
        p.error(f"not a directory: {args.skill}")
    try:
        result = build(root)
    except OSError as exc:
        print(f"prepass: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
