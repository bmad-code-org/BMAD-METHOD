#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Discover installed agents, recurring characters and groups without running skills.

An agent owns its persona in customize.toml. A skill or module record can
also supply workflow.party_members and workflow.party_groups. Older modules
may still provide roster.toml during an upgrade.

Usage:
  uv run roster.py --skill <any installed skill> [--project-root P] [--root R ...]
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from bmod_utils import ROSTER_NAME, Module, install_command, read_document, scan  # noqa: E402
from config_utils import (  # noqa: E402
    ConfigError,
    find_bmad_roots,
    find_project_root,
    load_central_config,
    load_customization_for_roots,
)

MEMBER_FIELDS = ("name", "icon", "title", "intro", "persona", "capabilities", "model")
AGENT_FIELDS = ("name", "icon", "title")
PERSONA_FIELDS = ("role", "identity", "communication_style")


def _brief_intro(entry: dict[str, object]) -> str:
    for key in ("intro", "capabilities"):
        val = entry.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    persona = entry.get("persona")
    if isinstance(persona, str) and persona.strip():
        first = persona.strip().split(". ", 1)[0].rstrip(".")
        return f"{first}."
    return ""


def brief_report(report: dict[str, object]) -> dict[str, object]:
    """Compact roster summary for quick tours and overviews without full persona/scene text."""
    agents_map = report.get("agents", {})
    agents: list[dict[str, object]] = []
    if isinstance(agents_map, dict):
        for code, entry in agents_map.items():
            if not isinstance(entry, dict):
                continue
            item: dict[str, object] = {
                "code": code,
                "name": entry.get("name", code),
                "icon": entry.get("icon", ""),
                "title": entry.get("title", ""),
                "module": entry.get("module", ""),
            }
            if isinstance(entry.get("skill"), str):
                item["skill"] = entry["skill"]
            intro = _brief_intro(entry)
            if intro:
                item["intro"] = intro
            agents.append(item)
    groups_raw = report.get("groups", [])
    groups = [
        {"id": g.get("id", ""), "name": g.get("name", ""), "module": g.get("module", "")}
        for g in groups_raw
        if isinstance(g, dict)
    ]
    return {"agents": agents, "groups": groups, "problems": report.get("problems", [])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report the members and groups the installed skills offer.")
    parser.add_argument("--skill", type=Path, help="an installed skill; the skills beside it are scanned")
    parser.add_argument(
        "--root", type=Path, action="append", default=[], help="active skills root, repeat in project-first order"
    )
    parser.add_argument("--project-root", type=Path, help="project root holding _bmad/, for customization")
    parser.add_argument("--brief", action="store_true", help="emit a compact summary of live agents and groups")
    args = parser.parse_args(argv)
    try:
        roots = args.root or ([args.skill.absolute().parent] if args.skill else [])
        if not roots:
            parser.error("give --skill or --root")
        project_root = args.project_root.resolve() if args.project_root else find_project_root()
    except OSError as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    report = collect(roots, project_root)
    if args.brief:
        report = brief_report(report)
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return 0


def collect(roots: list[Path], project_root: Path | None = None) -> dict[str, object]:
    found = scan(roots)
    problems = found.problems
    skills = found.folders
    files: dict[tuple[str, str], dict[str, object]] = {}

    members: dict[str, dict[str, object]] = {}
    groups: dict[str, dict[str, object]] = {}
    owners = {entry["skill"]: entry["module"] for entry in found.skills}
    records = {module.folder.name: module.code for module in found.modules}
    layers = (find_bmad_roots(project_root) or (project_root,)) if project_root else ()
    contributions = []
    for code, folder in skills.items():
        path = folder / "customize.toml"
        if not path.is_file() or not (folder / "SKILL.md").is_file():
            continue
        module = owners.get(code) or records.get(code, "")
        try:
            defaults = tomllib.loads(read_document(path, folder).decode("utf-8-sig"))
            agent = defaults.get("agent")
            workflow = defaults.get("workflow", {})
            # Only the installed definition can declare an agent. An override cannot promote a utility.
            specialist = (
                isinstance(agent, dict)
                and (code not in records or code in owners)
                and any(field in agent for field in (*PERSONA_FIELDS, "principles", "dominion"))
            )
            # Party Mode applies its own scoped overrides after assembling the installed pool.
            offers = (
                code != "bmad-party-mode"
                and isinstance(workflow, dict)
                and ("party_members" in workflow or "party_groups" in workflow)
            )
            if not specialist and not offers:
                continue
            settings = load_customization_for_roots(layers, folder, defaults=defaults)
            if specialist:
                members[code] = agent_profile(code, module, settings["agent"])
            if offers:
                contributions.append((code, module, settings["workflow"]))
        except (ConfigError, OSError, ValueError, RuntimeError) as error:
            problems.append({"kind": "customization", "skill": code, "problem": f"{code}: {error}"})

    # Reserve real agent IDs before considering any skill's characters.
    for code, module, workflow in contributions:
        path = f"{code}/customize.toml"
        if not isinstance(workflow, dict):
            problems.append({"kind": "customization", "problem": f"{path}: workflow must be a table"})
            continue
        for member in listed(workflow, "party_members", problems, module, path):
            add_member(members, problems, member, module, path)
        for group in listed(workflow, "party_groups", problems, module, path):
            add_group(groups, problems, group, module, path)

    # A migrated module can still have a leftover roster on disk after an upgrade.
    migrated = {code for code, _, _ in contributions}
    for module in found.modules:
        if module.folder.name not in migrated and (module.folder / ROSTER_NAME).exists():
            record_file(files, problems, module)

    for (code, path), file in sorted(files.items()):
        source = file["module"].table.get("update_source")
        for member in listed(file["data"], "members", problems, code, path):
            if (
                isinstance(member, dict)
                and isinstance(member.get("skill"), str)
                and members.get(member["skill"], {}).get("source") == "skill"
            ):
                continue
            add_member(members, problems, member, code, path, source, skills, layers)
        for group in listed(file["data"], "groups", problems, code, path):
            add_group(groups, problems, group, code, path)

    agents = {code: member for code, member in members.items() if member.get("installed")}
    apply_central_agents(agents, members, problems, project_root)

    return {
        "agents": agents,
        "members": members,
        "groups": list(groups.values()),
        "rosters": [
            {"module": code, "path": path, "skills": [name for name in file["module"].skills if name in skills]}
            for (code, path), file in sorted(files.items())
        ],
        "problems": problems,
    }


def listed(data: dict[str, object], key: str, problems: list[dict[str, object]], module: str, path: str) -> list:
    found = data.get(key, [])
    if isinstance(found, list):
        return found
    problems.append({"kind": "roster", "problem": f"{module} {path}: '{key}' is not a list"})
    return []


def record_file(
    files: dict[tuple[str, str], dict[str, object]], problems: list[dict[str, object]], module: Module
) -> None:
    folder = module.folder
    path = folder / ROSTER_NAME
    try:
        data = tomllib.loads(read_document(path, folder).decode("utf-8-sig"))
    except (OSError, ValueError, UnicodeError, tomllib.TOMLDecodeError) as error:
        problems.append({"kind": "roster", "skill": folder.name, "problem": f"{path}: {error}"})
        return
    files.setdefault((module.code, ROSTER_NAME), {"module": module, "data": data})


def add_member(
    members: dict[str, dict[str, object]],
    problems: list[dict[str, object]],
    member: object,
    module: str,
    path: str,
    source: object = None,
    skills: dict[str, Path] | None = None,
    layers: tuple[Path, ...] = (),
) -> None:
    code = member.get("code") if isinstance(member, dict) else None
    if not isinstance(code, str) or not code:
        problems.append({"kind": "member", "problem": f"{module} {path}: a member has no code"})
        return
    if code in members:
        problems.append(
            {
                "kind": "member",
                "problem": f"{module} {path}: member {code!r} is already defined by {members[code]['module']}",
            }
        )
        return
    entry: dict[str, object] = {"code": code, "module": module, "source": "roster"}
    for field in MEMBER_FIELDS:
        if isinstance(member.get(field), str):
            entry[field] = member[field]
    skill = member.get("skill")
    if skills is not None and isinstance(skill, str) and skill:
        entry["skill"] = skill
        entry["installed"] = skill in skills and (skills[skill] / "SKILL.md").is_file()
        if entry["installed"]:
            if (skills[skill] / "customize.toml").is_file():
                try:
                    agent = load_customization_for_roots(layers, skills[skill]).get("agent", {})
                    if isinstance(agent, dict):
                        entry.update(identity_fields(agent))
                except (ConfigError, OSError) as error:
                    problems.append({"kind": "customization", "skill": skill, "problem": str(error)})
        else:
            command = install_command(source, skill)
            if command:
                entry["install"] = command
    entry.setdefault("name", code)
    members[code] = entry


def identity_fields(agent: dict) -> dict[str, str]:
    return {
        field: agent[field]
        for field in AGENT_FIELDS
        if isinstance(agent.get(field), str) and (field == "icon" or agent[field])
    }


def agent_profile(code: str, module: str, agent: dict) -> dict[str, object]:
    """Project only the fields a speaker can use. Startup instructions and facts stay with the skill."""
    if not isinstance(agent, dict) or not isinstance(agent.get("name"), str) or not agent["name"].strip():
        raise ValueError("expected [agent] with a name")
    fields = identity_fields(agent)
    role = agent.get("role")
    specialty = role.strip().split(". ", 1)[0].rstrip(".") if isinstance(role, str) else ""
    title = fields.get("title", code)
    parts = [agent.get(field) for field in PERSONA_FIELDS]
    principles = agent.get("principles", [])
    if isinstance(principles, list):
        parts.extend(principles)
    persona = "\n".join(part.strip() for part in parts if isinstance(part, str) and part.strip())
    return {
        "code": code,
        "skill": code,
        "module": module,
        "source": "skill",
        "installed": True,
        **fields,
        "intro": f"{title}. {specialty}." if specialty else title,
        "persona": persona,
    }


def add_group(
    groups: dict[str, dict[str, object]], problems: list[dict[str, object]], group: object, module: str, path: str
) -> None:
    group_id = group.get("id") if isinstance(group, dict) else None
    if not isinstance(group_id, str) or not group_id:
        problems.append({"kind": "group", "problem": f"{module} {path}: a group has no id"})
        return
    if group_id in groups:
        problems.append(
            {
                "kind": "group",
                "problem": f"{module} {path}: group {group_id!r} is already defined by {groups[group_id]['module']}",
            }
        )
        return
    cast = group.get("members", [])
    if not isinstance(cast, list) or any(not isinstance(item, str) or not item.strip() for item in cast):
        problems.append({"kind": "group", "problem": f"{path}: group {group_id!r} needs a list of member codes"})
        return
    fields = ("id", "name", "scene", "members", "memory")
    groups[group_id] = {**{key: group[key] for key in fields if key in group}, "module": module}


def apply_central_agents(
    agents: dict[str, dict[str, object]],
    members: dict[str, dict[str, object]],
    problems: list[dict[str, object]],
    project_root: Path | None,
) -> None:
    """Preserve earlier custom characters without treating config as evidence of installation."""
    if project_root is None:
        return
    try:
        has_bmad = (project_root / "_bmad").is_dir()
    except OSError as error:
        problems.append({"kind": "config", "problem": str(error)})
        return
    if not has_bmad:
        return
    try:
        configured = load_central_config(project_root).get("agents", {})
    except (ConfigError, OSError) as error:
        problems.append({"kind": "config", "problem": str(error)})
        return
    if not isinstance(configured, dict):
        return
    for code, info in configured.items():
        if not isinstance(info, dict) or members.get(code, {}).get("installed") is False:
            continue
        entry = agents.get(code)
        if entry is None:
            if code in members or info.get("skill") or info.get("module"):
                continue
            entry = members[code] = {"code": code, "source": "config"}
        for field in (*MEMBER_FIELDS, "team"):
            value = info.get(field)
            if field == "persona" and value is None:
                value = info.get("description")
            if isinstance(value, str):
                entry.setdefault(field, value)
        entry.setdefault("name", code)


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
