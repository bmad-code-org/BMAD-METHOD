#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Project the shared discussion catalog into the selected party, menu or invitation.

Only installed agents join the default party. A missing named party returns
the available choices. Use --definition to edit a group with its original IDs.
"""

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def load_catalog(project, skill, roots):
    scripts = project / "_bmad" / "scripts"
    if not scripts.is_dir():
        scripts = skill.parent / "bmad" / "scripts"
    if not (scripts / "roster.py").is_file():
        raise FileNotFoundError("Run BMad setup to restore shared agent discovery.")
    sys.path.insert(0, str(scripts))
    import roster

    return roster, roster.discussion(roots or [skill.parent], project, skill)


def group_menu(groups):
    """Names only — the cheap menu. Open-cast groups (no roster) are flagged."""
    out = []
    for g in groups or []:
        if not isinstance(g, dict) or not g.get("id"):
            continue
        members = g.get("members", []) or []
        entry = {"id": g["id"], "name": g.get("name", g["id"]), "member_count": len(members)}
        if not members:
            entry["open_cast"] = True
        out.append(entry)
    return out


def find_group(groups, group_id):
    for g in groups or []:
        if isinstance(g, dict) and g.get("id") == group_id:
            return g
    return None


def group_detail(g, collective, index, resolve_members):
    """Keep unresolved fixed members distinct from a deliberately open cast."""
    raw_members = g.get("members", []) or []
    members, unresolved = resolve_members(raw_members, collective, index)
    detail = {
        "active": g["id"],
        "name": g.get("name", g["id"]),
        "members": members,
        "unresolved": unresolved,
        "memory_enabled": g.get("memory") is True,
    }
    if g.get("scene"):
        detail["scene"] = g["scene"]
    if not raw_members:
        detail["open_cast"] = True
    return detail


def build_parser():
    ap = argparse.ArgumentParser(description="Resolve the party-mode roster, lazily.")
    ap.add_argument("--root", action="append", type=Path, default=[], help="Active skills folder, project first")
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--skill", required=True, help="Path to the bmad-party-mode skill dir")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--party", "--group", dest="party", help="Resolve full detail for this group id")
    mode.add_argument("--definition", help="Original member IDs and settings for editing a party")
    mode.add_argument("--member", help="Invite an installed agent or character by name or code")
    mode.add_argument("--list-groups", action="store_true", help="Group names only")
    mode.add_argument(
        "--check-codes",
        nargs="+",
        metavar="CODE",
        help="Check proposed member codes for collisions against the full collective",
    )
    return ap


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.check_codes is not None:
        deduped: list[str] = []
        seen: set[str] = set()
        for raw in args.check_codes:
            if not raw.strip():
                parser.error("--check-codes requires non-empty codes")
            key = raw.lower()
            if key not in seen:
                seen.add(key)
                deduped.append(raw)
        args.check_codes = deduped

    project_root = Path(args.project_root).resolve()
    skill_root = Path(args.skill).absolute()

    try:
        roster, data = load_catalog(project_root, skill_root, args.root)
    except (ImportError, AttributeError, OSError, ValueError, RuntimeError) as error:
        if args.check_codes:
            sys.exit(f"error: party discovery failed: {error}")
        _emit(
            {
                "installed_agents_resolved": False,
                "roster_problems": [str(error)],
                "members": [],
                "memory_enabled": False,
                "unresolved": [args.member] if args.member else [],
            }
        )
        return

    groups = data["groups"]
    collective, index = data["pool"], data["index"]
    problems = data["problems"]
    result = {"installed_agents_resolved": not any(p["kind"] == "root" for p in problems)}
    if problems:
        result["roster_problems"] = [p["problem"] for p in problems]
    if args.check_codes:
        if any(p["kind"] != "group" for p in problems):
            sys.exit("error: incomplete discovery: " + " | ".join(result["roster_problems"]))
        result.update(roster.check_codes(args.check_codes, collective, index))
    elif args.member:
        result["members"], result["unresolved"] = roster.resolve_members([args.member], collective, index)
    elif args.list_groups:
        result.update(party_mode=data["party_mode"], default_party=data["default_party"], groups=group_menu(groups))
    else:
        requested = args.definition or args.party or data["default_party"]
        group = find_group(groups, requested)
        if requested and group is None:
            result.update(
                error="unknown_group", requested=requested, available=group_menu(groups), memory_enabled=False
            )
        elif args.definition:
            result["definition"] = {k: v for k, v in group.items() if k != "module"}
        else:
            result["party_mode"] = data["party_mode"]
            if not args.party:
                result["groups"] = group_menu(groups)
            if group:
                result.update(group_detail(group, collective, index, roster.resolve_members))
            else:
                result.update(
                    active="installed",
                    members=[collective[c] for c in data["installed"]],
                    memory_enabled=data["party_memory"],
                )
    _emit(result)


def _emit(obj):
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.stdout.write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    main()
