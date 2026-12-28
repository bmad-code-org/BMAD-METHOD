#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Return the installed agents, recurring characters and named parties available to Forge.

Use Core's active catalog even when Party Mode is absent. Report missing
members and discovery problems alongside the usable cast.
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

    return roster, roster.discussion(roots or [skill.parent], project)


def _brief(entry):
    """The slim card the orchestrator needs to cast a persona."""
    out = {k: entry[k] for k in ("code", "name", "icon", "title", "source") if entry.get(k)}
    for k in ("description", "persona", "capabilities", "model"):
        if entry.get(k):
            out[k] = entry[k]
    return out


def resolve_parties(groups, pool, index, resolve_members):
    parties = []
    for group in groups:
        if not group.get("id"):
            continue
        tokens = group.get("members", [])
        members, missing = resolve_members(tokens, pool, index)
        party = {
            "id": group["id"],
            "name": group.get("name", group["id"]),
            "members": [_brief(m) for m in members],
            "unresolved": missing,
        }
        if group.get("scene"):
            party["scene"] = group["scene"]
        if not tokens:
            party["open_cast"] = True
        parties.append(party)
    return parties


def main():
    ap = argparse.ArgumentParser(description="Resolve forge personas and parties.")
    ap.add_argument("--root", action="append", type=Path, default=[], help="Active skills folder, project first")
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--skill", required=True, help="Path to the bmad-forge-idea skill dir")
    args = ap.parse_args()

    project_root = Path(args.project_root).resolve()
    skill_root = Path(args.skill).absolute()

    try:
        roster, data = load_catalog(project_root, skill_root, args.root)
    except (ImportError, AttributeError, OSError, ValueError, RuntimeError) as error:
        _emit(
            {
                "agents": [],
                "members": [],
                "parties": [],
                "default_party": "",
                "party_mode_found": False,
                "agents_resolved": False,
                "roster_problems": [str(error)],
            }
        )
        return
    pool, installed = data["pool"], data["installed"]
    _emit(
        {
            "agents": [_brief(pool[c]) for c in installed],
            "members": [_brief(m) for code, m in pool.items() if code not in installed],
            "parties": resolve_parties(data["groups"], pool, data["index"], roster.resolve_members),
            "default_party": data["default_party"],
            "party_mode_found": data["party_mode_found"],
            "agents_resolved": not any(p["kind"] == "root" for p in data["problems"]),
            "roster_problems": [p["problem"] for p in data["problems"]],
        }
    )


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
