#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Read the ticket store's config without loading the rest into context.

Workspace and project settings override the selected starter key by key. Selecting a different
store in `_bmad/custom/ticketing-store-config.toml` leaves the previous connection behind.

  read_store.py --project-root <root> [-k <dotted key> ...]
  read_store.py --starters

One key prints its value, a string bare and anything else as JSON; several print one JSON object; none
prints the whole merged config. `--starters` prints each shipped store with its description.
Exit 1 when a file cannot be read, 2 when a key is missing.
"""

import argparse
import json
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True


def main() -> int:
    from tickets import STORE_STARTERS, TicketError, read_text, store_settings

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project-root", help="project holding _bmad/")
    parser.add_argument("--key", "-k", action="append", default=[], help="dotted key (repeatable)")
    parser.add_argument("--starters", action="store_true", help="list the shipped stores and their descriptions")
    parser.add_argument("--starters-dir", default=str(STORE_STARTERS), help="folder of starters")
    parser.add_argument(
        "--no-workspace",
        action="store_true",
        help="read only the resolved repo's own store config without inheriting an outer workspace root",
    )
    args = parser.parse_args()
    starters = Path(args.starters_dir).expanduser()

    try:
        if args.starters:
            found = {}
            for path in sorted(starters.glob("*-ticketing.toml")):
                data = tomllib.loads(read_text(path))
                found[data.get("tickets", {}).get("store", path.name)] = data.get("description", "")
            print(json.dumps(found, indent=2, ensure_ascii=False))
            return 0
        if not args.project_root:
            parser.error("--project-root is required")
        data = store_settings(Path(args.project_root).expanduser(), starters, include_workspace=not args.no_workspace)
    except (OSError, ValueError, TicketError) as error:  # ValueError covers a TOML or encoding failure
        sys.stderr.write(f"error: cannot read the store config: {error}\n")
        return 1

    found = {}
    missing = False
    for key in args.key:
        value = data
        for part in key.split("."):
            if not isinstance(value, dict) or part not in value:
                print(f"missing: {key}", file=sys.stderr)
                missing = True
                break
            value = value[part]
        else:
            found[key] = value
    if len(args.key) == 1:
        if missing:
            return 2
        data = found[args.key[0]]
    elif args.key:
        data = found
    print(data.rstrip("\n") if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False))
    return 2 if missing else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
