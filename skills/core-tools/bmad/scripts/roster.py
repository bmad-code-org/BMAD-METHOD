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
import re
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from bmod_utils import ROSTER_NAME, Module, install_command, read_document, scan, skill_module  # noqa: E402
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
    except (OSError, ConfigError) as error:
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
    return _collect(found, project_root, customization_roots(project_root, found.problems))


def customization_roots(project_root, problems):
    if project_root is None:
        return ()
    try:
        return find_bmad_roots(project_root) or (project_root,)
    except (ConfigError, OSError) as error:
        problems.append({"kind": "config", "problem": str(error)})
        return (project_root,)


def resolve_settings(layers, folder, defaults, problems):
    try:
        return load_customization_for_roots(layers, folder, defaults=defaults)
    except (ConfigError, OSError) as error:
        problems.append(
            {"kind": "customization", "skill": folder.name, "problem": f"{folder.name}: {error}. Using defaults."}
        )
        return defaults


def _collect(found, project_root, layers) -> dict:
    problems = list(found.problems)
    skills = found.folders
    files = {}
    members = {}
    groups = {}

    # Resolve each physical skill once, with the same customization key as direct activation.
    records = {m.folder.name: m.code for m in found.modules}
    rejected = {item.get("skill") for item in problems if item["kind"] in {"module", "manifest"}}
    declared = {name for m in found.modules for name in m.skills}
    contributions = []
    profiles = {}
    migrated = set()
    seen = set()
    installed = set()
    for name, folder in skills.items():
        if name in rejected or name == "bmad-party-mode":
            continue
        try:
            physical = folder.resolve()
            code = physical.name
            if physical in seen:
                if code in members:
                    add_alias(members[code], name)
                continue
            if not (folder / "SKILL.md").is_file():
                continue
            seen.add(physical)
            installed.add(name)
            path = folder / "customize.toml"
            if not path.is_file():
                continue
            owner = skill_module(found, folder)
            module = owner.code if owner else records.get(name, "")
            defaults = tomllib.loads(read_document(path, folder).decode("utf-8-sig"))
            agent = defaults.get("agent")
            workflow = defaults.get("workflow", {})
            offers = isinstance(workflow, dict) and ("party_members" in workflow or "party_groups" in workflow)
            if offers:
                migrated.add(name)
            if not isinstance(agent, dict) and not offers:
                continue
            settings = resolve_settings(layers, physical, defaults, problems)
            if offers:
                contributions.append((code, module, settings.get("workflow", {})))
            if not isinstance(agent, dict) or (name in records and not owner):
                continue
            actual = settings.get("agent")
            profiles[name] = identity_fields(actual) if isinstance(actual, dict) else {}
            if not any(field in agent for field in (*PERSONA_FIELDS, "principles", "dominion")):
                continue
            try:
                entry = agent_profile(code, module, actual)
            except ValueError:
                entry = agent_profile(code, module, agent)
                problems.append(
                    {
                        "kind": "customization",
                        "skill": code,
                        "problem": f"{code}: invalid agent override. Using defaults.",
                    }
                )
            if code not in members:
                members[code] = entry
                add_alias(entry, name)
        except (OSError, ValueError, RuntimeError) as error:
            problems.append({"kind": "customization", "skill": name, "problem": f"{name}: {error}"})

    # Reserve agent IDs before adding characters.
    for code, module, workflow in contributions:
        path = f"{code}/customize.toml"
        if not isinstance(workflow, dict):
            problems.append({"kind": "customization", "problem": f"{path}: workflow must be a table"})
            continue
        for member in listed(workflow, "party_members", problems, module, path):
            add_member(members, problems, member, module, path)
        for group in listed(workflow, "party_groups", problems, module, path):
            add_group(groups, problems, group, module, path)

    for module in found.modules:
        if module.folder.name in migrated:
            continue
        try:
            if (module.folder / ROSTER_NAME).exists():
                record_file(files, problems, module)
        except OSError as error:
            problems.append({"kind": "roster", "problem": str(error)})

    for (code, path), file in sorted(files.items()):
        source = file["module"].table.get("update_source")
        for member in listed(file["data"], "members", problems, code, path):
            skill = member.get("skill") if isinstance(member, dict) else None
            if isinstance(skill, str) and members.get(skill, {}).get("source") == "skill":
                add_alias(members[skill], member.get("code"))
                continue
            add_member(members, problems, member, code, path, source, installed, profiles)
        for group in listed(file["data"], "groups", problems, code, path):
            add_group(groups, problems, group, code, path)

    agents = {code: member for code, member in members.items() if member.get("installed")}
    for code, agent in agents.items():
        for alias in aliases(code):
            add_alias(agent, alias)
    apply_central_agents(agents, members, problems, project_root, declared)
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
    installed: set[str] | None = None,
    profiles: dict | None = None,
) -> None:
    code = member.get("code") if isinstance(member, dict) else None
    if not isinstance(code, str) or not code:
        problems.append({"kind": "member", "problem": f"{module} {path}: a member has no code"})
        return
    if any(other.casefold() == code.casefold() for other in members):
        problems.append(
            {
                "kind": "member",
                "problem": f"{module} {path}: member {code!r} is already defined",
            }
        )
        return
    entry: dict[str, object] = {"code": code, "module": module, "source": "roster"}
    for field in MEMBER_FIELDS:
        if isinstance(member.get(field), str):
            entry[field] = member[field]
    skill = member.get("skill")
    if installed is not None and isinstance(skill, str) and skill:
        entry["skill"] = skill
        entry["installed"] = skill in installed
        if entry["installed"]:
            entry.update((profiles or {}).get(skill, {}))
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
    if isinstance(agent, dict) and "dominion" in agent and agent.get("name") == "":
        agent = {**agent, "name": identity_fields(agent).get("title") or code}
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
    if (
        not re.fullmatch(r"[\w][\w.-]*", group_id)
        or group_id.endswith(".")
        or group_id.casefold() == "installed"
        or re.match(r"(?i)(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(\.|$)", group_id)
    ):
        problems.append({"kind": "group", "problem": f"{path}: invalid or reserved party id {group_id!r}"})
        return
    if not isinstance(group.get("memory", False), bool) or any(
        not isinstance(group.get(field, ""), str) for field in ("name", "scene")
    ):
        problems.append(
            {"kind": "group", "problem": f"{path}: {group_id!r} requires boolean memory and text name and scene"}
        )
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
    declared: set[str],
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
            if code in members or info.get("skill") or info.get("module") or reserved_agent(code, declared):
                continue
            entry = members[code] = {"code": code, "source": "config"}
        for field in (*MEMBER_FIELDS, "team"):
            value = info.get(field)
            if field == "persona" and value is None:
                value = info.get("description")
            if isinstance(value, str):
                entry.setdefault(field, value)
        entry.setdefault("name", code)


def _warn(message: str):
    sys.stderr.write(f"warning: {message}\n")


def _bad_member(code, name) -> bool:
    """True, with a warning, when a member's code or name is not a string."""
    if isinstance(code, str) and (name is None or isinstance(name, str)):
        return False
    _warn(f"party member {code!r} left out: code and name must be strings")
    return True


def aliases(code: str) -> list[str]:
    """Both the specialist shorthand and the former prefix-only spelling."""
    short = code.split("-agent-", 1)[-1]
    legacy = code.removeprefix("bmad-agent-") if code.startswith("bmad-agent-") else code.removeprefix("bmad-")
    return list(dict.fromkeys(a for a in (short, legacy) if a and a != code))


def add_alias(agent, alias):
    if isinstance(alias, str) and alias and alias != agent["code"]:
        values = agent.setdefault("aliases", [])
        if alias not in values:
            values.append(alias)


def reserved_agent(code, declared):
    """A missing skill's ID is still the target of edits, never a new guest."""
    return "-agent-" in code.casefold() or code in declared


def build_collective(agents: dict, party_members: list, guests: dict | None = None, *, declared=()):
    """Combine active agents, characters and party-specific overrides into one lookup."""
    collective = {}
    index = {}
    installed_codes = []
    alias_owner = {}
    unavailable = {code for code, entry in (guests or {}).items() if entry.get("installed") is False}

    def register(code, entry, extra=()):
        collective[code] = entry
        index[code] = code
        index[code.lower()] = code
        for alias in extra or aliases(code):
            alias = alias.lower()
            owner = alias_owner.setdefault(alias, code)
            if owner == code:
                index.setdefault(alias, code)
            elif owner is not None:
                alias_owner[alias] = None
                if index.get(alias) == owner and alias != owner.lower():
                    del index[alias]
        if name := entry.get("name"):
            index.setdefault(name.lower(), code)

    for code, info in agents.items():
        if _bad_member(code, info.get("name")):
            continue
        entry = {
            "code": code,
            "name": info.get("name", code),
            "icon": info.get("icon", ""),
            "title": info.get("title", ""),
            "module": info.get("module", ""),
            "source": "installed",
        }
        # Installs from before rosters recorded the persona as `description`.
        persona = info.get("persona") or info.get("description")
        if persona:
            entry["persona"] = persona
        for field in ("capabilities", "model"):
            if info.get(field):
                entry[field] = info[field]
        register(code, entry, info.get("aliases", []))
        installed_codes.append(code)

    for code, info in (guests or {}).items():
        if info.get("installed") is False or _bad_member(code, info.get("name")):
            continue
        if index.get(code.lower()) in agents and index[code.lower()].lower() == code.lower():
            continue
        entry = {"code": code, "source": "roster"}
        for field in ("name", "icon", "title", "persona", "capabilities", "model", "module"):
            if info.get(field):
                entry[field] = info[field]
        entry.setdefault("name", code)
        register(code, entry)

    for m in party_members if isinstance(party_members, list) else []:
        if not isinstance(m, dict):
            continue
        code = m.get("code")
        if code is None or code == "" or _bad_member(code, m.get("name")):
            continue
        # A custom member overrides an installed agent it matches by code/alias/name.
        canonical = index.get(code) or index.get(code.lower()) or code
        if canonical not in collective and (code in unavailable or reserved_agent(code, declared) or not m.get("name")):
            continue
        # Start from the installed entry so fields the override omits
        # (icon, title, persona, module) survive.
        entry = dict(collective.get(canonical, {}))
        entry.update({"code": canonical, "source": "custom"})
        for field in ("name", "icon", "title", "persona", "capabilities", "model"):
            if isinstance(m.get(field), str) or (
                field == "capabilities"
                and isinstance(m.get(field), list)
                and all(isinstance(item, str) for item in m[field])
            ):
                entry[field] = m[field]
        entry.setdefault("name", canonical)
        register(canonical, entry)
        # An override keeps the installed slot; a brand-new custom does not join it.

    return collective, index, installed_codes


def resolve_members(member_tokens, collective, index):
    """(resolved entries in listed order, unresolved tokens)."""
    resolved, unresolved = [], []
    for token in member_tokens or []:
        if not isinstance(token, str):
            unresolved.append(token)  # malformed config value — never a key lookup
            continue
        code = index.get(token) or index.get(token.lower())
        if code and code in collective:
            resolved.append(collective[code])
        else:
            unresolved.append(token)
    return resolved, unresolved


def check_codes(requested_codes, collective, index):
    """Split proposed custom codes into those that would collide with or override a member and those that are clear.

    Checks the exact/lowercased code as well as the derived alias so existing aliases are never silently broken.
    """
    collisions, clear = [], []
    for raw in requested_codes:
        canonical = index.get(raw) or index.get(raw.lower())
        if canonical not in collective:
            canonical = next((index[a.lower()] for a in aliases(raw) if a.lower() in index), None)
        if canonical in collective:
            entry = collective[canonical]
            collisions.append(
                {
                    "requested": raw,
                    "matches": canonical,
                    "name": entry["name"],
                    "title": entry.get("title", ""),
                    "source": entry["source"],
                }
            )
        else:
            clear.append(raw)
    return {"collisions": collisions, "clear": clear}


def discussion(roots: list[Path], project_root: Path | None = None, party_skill: Path | None = None) -> dict:
    """Apply party-specific overrides to the active catalog, even when Forge runs alone."""
    found = scan(roots)
    layers = customization_roots(project_root, found.problems)
    catalog = _collect(found, project_root, layers)
    agents = catalog["agents"]
    groups = {group["id"]: group for group in catalog["groups"]}
    problems = catalog["problems"]
    declared = {name for module in found.modules for name in module.skills}
    party = party_skill or found.folders.get("bmad-party-mode")
    defaults = {}
    skill = party or Path("bmad-party-mode")
    try:
        if party:
            defaults = tomllib.loads(read_document(skill / "customize.toml", skill).decode("utf-8-sig"))
        workflow = resolve_settings(layers, skill, defaults, problems).get("workflow", {})
        if not isinstance(workflow, dict):
            raise ValueError("expected a workflow table")
    except (OSError, ValueError, RuntimeError) as error:
        problems.append({"kind": "customization", "problem": f"Party settings unavailable: {error}"})
        workflow = defaults.get("workflow", {})
        if not isinstance(workflow, dict):
            workflow = {}

    local = {}
    for group in listed(workflow, "party_groups", problems, "", skill.name):
        add_group(local, problems, group, "", skill.name)
    groups.update(local)
    guests = {key: entry for key, entry in catalog["members"].items() if key not in agents}
    custom = listed(workflow, "party_members", problems, "", skill.name)
    pool, index, installed = build_collective(agents, custom, guests, declared=declared)
    default = workflow.get("default_party", "")
    mode = workflow.get("party_mode", "session")
    return {
        "pool": pool,
        "index": index,
        "installed": installed,
        "groups": list(groups.values()),
        "party_mode_found": bool(party),
        "party_mode": mode if isinstance(mode, str) and mode else "session",
        "default_party": default if isinstance(default, str) else "",
        "party_memory": workflow.get("party_memory", True) is True,
        "problems": problems,
    }


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
