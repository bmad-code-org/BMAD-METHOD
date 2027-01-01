#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7", "markdown-it-py>=3,<5"]
# ///
"""Report and query the knowledge offered by installed BMad modules and skills.

Supports four layers of single-source-of-truth help:
1. Module orchestration in `help/routing.toml` (falling back to legacy `help/help.md`).
2. Skill self-help in `[skill.help]` inside `bmod.toml` + `SKILL.md` summary, plus
   optional `<skill>/help/*.md` guides.
3. Cross-cutting `help/*.md` topics with YAML frontmatter (`title`, `when`, `tags`,
   `related`) and shipped templates (`doc-templates/` + `<skill>/assets/`).
4. Module and project Journeys with suggestions resolved on demand.

Usage:
  uv run knowledge.py --root .agents/skills --journeys
  uv run knowledge.py --root .agents/skills --journey <module/slug> [--source]
  uv run knowledge.py --root .claude/skills [--root ...] [--content]
  uv run knowledge.py --root .claude/skills [--project-root .] --digest
  uv run knowledge.py --root .claude/skills [--project-root .] --template-index
  uv run knowledge.py --root .claude/skills --search "<query>" [--module M] [--limit 5]
  uv run knowledge.py --root .claude/skills --topic <owner/slug>[,...]
  uv run knowledge.py --root .claude/skills [--project-root .] --templates [--module M] [--agent A] [--query Q]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

# ruff: noqa: E402

sys.dont_write_bytecode = True

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import frontmatter  # noqa: E402
from bmod_utils import (  # noqa: E402
    MANIFEST_NAME as MANIFEST_NAME,
)
from bmod_utils import (
    MODULE_NAME,
    module_guidance,
)
from bmod_utils import (
    READ_LIMIT as READ_LIMIT,
)
from bmod_utils import (
    ROSTER_NAME as ROSTER_NAME,
)
from bmod_utils import (
    Module as Module,
)
from bmod_utils import (
    Scan as Scan,
)
from bmod_utils import (
    absent_records as absent_records,
)
from bmod_utils import (
    grouped as grouped,
)
from bmod_utils import (
    install_command as install_command,
)
from bmod_utils import (
    is_skill as is_skill,
)
from bmod_utils import (
    manifest_problem as manifest_problem,
)
from bmod_utils import (
    read_document as read_document,
)
from bmod_utils import (
    read_record as read_record,
)
from bmod_utils import (
    resolve_skill as resolve_skill,
)
from bmod_utils import (
    safe_skill_relative as safe_skill_relative,
)
from bmod_utils import (
    scan as scan,
)
from config_utils import (  # noqa: E402
    DEFAULT_SKILL_ROOT_CANDIDATES as DEFAULT_ROOT_CANDIDATES,
)
from config_utils import (  # noqa: E402
    ConfigError,
    activation_config,
    activation_guidance,
    central_config_layers_for_roots,
    find_bmad_roots,
    find_project_root,
    find_worktree_root,
    load_customization_for_roots,
    resolve_knowledge_sources,
)
from list_templates import MODULE_FOLDER as TEMPLATES_DIR  # noqa: E402
from list_templates import catalog, format_label, listed, read_fields, scalar  # noqa: E402
from list_templates import scan as scan_templates  # noqa: E402

TOPICS_DIR = "help"
HELP_NAME = f"{TOPICS_DIR}/help.md"
ROUTING_NAME = f"{TOPICS_DIR}/routing.toml"
ASSETS_DIR = "assets"
RETIRED_NAME = "retired.toml"
MIGRATION_TABLE = "migration"
MIGRATION_FIELDS = ("module", "from", "to", "title", "summary", "detect", "guide")
MIGRATION_NAME = re.compile(r"migration-([0-9]+)\.toml")

ROUTE_KINDS = ("entry", "state", "intent")
SKILL_HELP_KEYS = frozenset({"persona", "phase", "summary", "when", "not_when", "writes", "after"})
VALID_PHASES = frozenset({"analyze", "plan", "implement", "validate", "anytime"})

_USE_TRIGGER_RE = re.compile(r"\buse\s+(?:when|if)\b", re.I)
_HEADING_1_RE = re.compile(r"^#\s+(.+?)\s*$", re.M)
_SECTION_2_RE = re.compile(r"^##[ \t]+(.+?)[ \t#]*$")
_FENCE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})")
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "do", "does", "for",
    "from", "how", "i", "if", "in", "into", "is", "it", "my", "of", "on", "or",
    "should", "so", "that", "the", "this", "to", "use", "we", "what", "when",
    "where", "which", "who", "why", "with", "you", "your",
})  # fmt: skip


def discover_roots(project_root: Path | None) -> list[Path]:
    """Find unique existing skills roots under `project_root`."""
    if project_root is None:
        return []
    found: list[Path] = []
    seen: set[Path] = set()
    for rel in DEFAULT_ROOT_CANDIDATES:
        candidate = project_root / rel
        try:
            if candidate.is_dir():
                resolved = candidate.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(resolved)
        except OSError:
            continue
    return found


def _dedupe_roots(candidates: list[Path]) -> list[Path]:
    """Deduplicate skills roots in precedence order without collapsing symlinked skills dirs prematurely."""
    unique: list[Path] = []
    seen_abs: set[str] = set()
    seen_resolved: set[Path] = set()
    for root in candidates:
        abs_key = os.path.normcase(os.path.abspath(root))
        resolved = root.resolve()
        if abs_key in seen_abs or resolved in seen_resolved:
            continue
        seen_abs.add(abs_key)
        seen_resolved.add(resolved)
        unique.append(Path(os.path.abspath(root)))
    return unique


def _is_under_root(path: Path, base: Path | None) -> bool:
    if base is None:
        return False
    try:
        resolved_base = base.resolve()
        parent_resolved = path.parent.resolve() / path.name
        if parent_resolved.is_relative_to(resolved_base):
            return True
        return path.resolve().is_relative_to(resolved_base)
    except OSError:
        return False


def _skill_roots(skill_path: Path) -> list[Path]:
    """Return the skills folder holding `skill_path` (without dereferencing a symlinked skill folder) plus grouped root."""
    skill_dir = Path(os.path.abspath(skill_path))
    parent = skill_dir.parent
    out = [parent]
    if parent.parent.name == "skills" and parent.parent.is_dir():
        out.append(parent.parent)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report and query the knowledge offered by installed modules.")
    parser.add_argument("--root", type=Path, action="append", default=[], help="a skills root to scan")
    parser.add_argument("--skill", type=Path, default=None, help="an installed skill; the skills beside it are scanned")
    parser.add_argument("--project-root", type=Path, default=None, help="project root for custom knowledge & templates")
    parser.add_argument("--content", action="store_true", help="include each document's text in JSON output")
    parser.add_argument(
        "--json", action="store_true", dest="json_mode", help="emit JSON report (default when no query flag)"
    )

    parser.add_argument(
        "--activate",
        action="store_true",
        help="include the requesting agent's context and any selected module with --digest",
    )
    parser.add_argument("--startup", action="store_true", help="include the BMad Agent startup check before --digest")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--digest", action="store_true", help="emit compact Markdown routing and skill digest")
    mode.add_argument("--search", type=str, default=None, help="BM25 search across topics, skills, templates, sources")
    mode.add_argument(
        "--topic", action="append", default=None, help="read one or more topics by <owner>/<slug> or <slug>"
    )
    mode.add_argument("--journeys", action="store_true", help="list available Journeys")
    mode.add_argument("--journey", metavar="MODULE/SLUG", help="resolve one Journey against this installation")
    mode.add_argument("--journey-file", type=Path, metavar="TOML", help="resolve a saved Journey")
    parser.add_argument("--source", action="store_true", help="return the original TOML of --journey")
    mode.add_argument("--templates", action="store_true", help="list templates with description and not_for")
    mode.add_argument("--template-index", action="store_true", help="summarize local templates across all specialists")

    mode.add_argument("--guidance", action="store_true", help="read the selected module's installed guidance")
    parser.add_argument("--known-guidance", help="ID of module text still present in this conversation")
    parser.add_argument(
        "--module", action="append", default=None, help="select a module for guidance, search or templates"
    )
    parser.add_argument("--agent", type=str, default=None, help="boost/filter --search or --templates for an agent")
    parser.add_argument("--query", type=str, default=None, help="filter --templates by keyword")
    parser.add_argument("--limit", type=int, default=5, help="maximum --search results (default 5)")

    args = parser.parse_args(argv)
    if args.source and args.journey is None:
        parser.error("--source requires --journey")
    if args.startup and not args.digest:
        parser.error("--startup requires --digest")
    if args.guidance and len(args.module or []) != 1:
        parser.error("--guidance requires one --module")
    if args.activate and not (args.digest and args.skill):
        parser.error("--activate requires --digest and --skill")
    if args.activate and len(args.module or []) > 1:
        parser.error("select one module for activation")
    if args.known_guidance and not (args.guidance or args.activate):
        parser.error("--known-guidance requires --guidance or --activate")
    try:
        project_root = args.project_root.resolve() if args.project_root is not None else find_project_root()
        if args.root:
            candidates = list(args.root)
            if args.skill is not None:
                candidates.extend(_skill_roots(args.skill))
        else:
            wt_root = find_worktree_root() if args.project_root is None else None
            skill_roots = _skill_roots(args.skill) if args.skill is not None else []
            wt_skill_roots = [r for r in skill_roots if _is_under_root(r, wt_root)]
            proj_skill_roots = [r for r in skill_roots if r not in wt_skill_roots and _is_under_root(r, project_root)]
            other_skill_roots = [r for r in skill_roots if r not in wt_skill_roots and r not in proj_skill_roots]
            candidates = list(wt_skill_roots)
            if wt_root is not None and wt_root != project_root:
                candidates.extend(discover_roots(wt_root))
            candidates.extend(proj_skill_roots)
            candidates.extend(discover_roots(project_root))
            candidates.extend(other_skill_roots)
        roots = _dedupe_roots(candidates)
        if not roots:
            parser.error("give --root, --skill, or --project-root holding a skills folder")

        if args.guidance:
            code = args.module[0]
            module = next((m for m in scan(roots).modules if m.code == code), None)
            if module is None:
                print(f"Missing module {code!r}. Check the active roots or repair the installation.", file=sys.stderr)
                return 1
            guidance = module_guidance(module, args.known_guidance)
            print(json.dumps(guidance, ensure_ascii=False))
            return int("problem" in guidance)
        if args.digest:
            if args.startup:
                # Only the agent installation ships the startup and setup scripts.
                if not Path(__file__).with_name("startup_check.py").is_file():
                    parser.error("--startup requires the BMad Agent's own knowledge.py")
                import startup_check

                startup_args = [arg for root in roots for arg in ("--root", str(root))]
                if args.project_root is not None:
                    startup_args.extend(["--project-root", str(args.project_root)])
                status = startup_check.main(startup_args)
                if status:
                    return status
            if args.activate:
                start = project_root if args.project_root else Path.cwd()
                projects = (find_bmad_roots(start) or (project_root,)) if project_root else ()
                skill = args.skill.absolute()
                activation = activation_guidance(
                    skill,
                    projects,
                    tuple(roots),
                    args.known_guidance,
                    module_code=args.module[0] if args.module else None,
                )
                context = {
                    "activation": activation,
                    "config": activation_config(projects, tuple(roots), start=start),
                    "agent": load_customization_for_roots(projects, skill).get("agent", {}),
                }
                print(json.dumps(context, ensure_ascii=False))
            print(render_digest(roots, project_root=project_root))
            return 0
        if args.template_index:
            found = scan(roots)
            problems = list(found.problems)
            shipped, custom = _resolve_index_templates(found, problems, project_root=project_root)
            for issue in problems:
                print(issue["problem"], file=sys.stderr)
                if issue.get("fatal"):
                    return 1
            print(render_template_index(shipped + custom))
            return 0
        if args.journeys or args.journey is not None or args.journey_file is not None:
            found = scan(roots)
            if args.journeys or args.source:
                problems = list(found.problems)
                guides = discover_journeys(found.modules, project_root, problems)
            else:
                index = build_index(roots, project_root=project_root, found=found)
                guides = index["journeys"]
                problems = index["problems"]
            for issue in problems:
                if issue["kind"] in ("root", "journey", "templates"):
                    print(issue["problem"], file=sys.stderr)
            if args.journeys:
                print("\n".join(journey_lines(guides)) or "No Journeys available.")
                return 0
            if args.journey_file is not None:
                guide = read_journey(args.journey_file, args.journey_file.parent, saved=True)
            elif args.journey in guides:
                guide = guides[args.journey]
            else:
                print(f"Unknown Journey {args.journey!r}. Check --journeys.", file=sys.stderr)
                return 1
            if args.source:
                sys.stdout.write(guide["source"].replace("\r\n", "\n"))
            else:
                print(json.dumps(resolve_journey(guide, index, found, project_root), ensure_ascii=False, indent=2))
            return 0
        if args.search is not None:
            index = build_index(roots, project_root=project_root)
            modules = _split_csv(args.module)
            print(
                search_index(
                    index,
                    args.search,
                    modules=modules or None,
                    agent=args.agent,
                    limit=max(1, args.limit),
                )
            )
            return 0
        if args.topic is not None:
            refs = _split_csv(args.topic)
            if not refs:
                print("error: --topic requires at least one topic identifier", file=sys.stderr)
                return 1
            index = build_index(roots, project_root=project_root)
            text, code = render_topic(index, refs)
            stream = sys.stdout if code == 0 else sys.stderr
            print(text, file=stream)
            return code
        if args.templates:
            index = build_index(roots, project_root=project_root, template_agent=args.agent, remote_templates=True)
            for issue in index["problems"]:
                if issue["kind"] == "templates":
                    print(issue["problem"], file=sys.stderr)
                    if issue.get("fatal"):
                        return 1
            modules = _split_csv(args.module)
            print(render_templates(index, modules=modules or None, agent=args.agent, query=args.query))
            return 0

        print(json.dumps(collect(roots, include_content=args.content), ensure_ascii=False))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def _split_csv(values: list[str] | None) -> list[str]:
    if not values:
        return []
    out: list[str] = []
    for item in values:
        for part in item.split(","):
            part = part.strip()
            if part:
                out.append(part)
    return out


def collect(roots: list[Path], *, include_content: bool = False) -> dict[str, object]:
    found = scan(roots)
    problems = found.problems
    documents: dict[tuple[str, str], dict[str, object]] = {}

    for module in found.modules:
        entries = module.table.get("knowledge", [])
        if not isinstance(entries, list):
            problems.append(
                {"kind": "knowledge", "skill": module.folder.name, "problem": "[bmod] 'knowledge' is not a list"}
            )
            continue
        if (module.folder / HELP_NAME).exists():
            entries = [{"path": HELP_NAME}, *entries]
        for entry in entries:
            record_document(documents, problems, found.folders, module, entry, include_content=include_content)

    topics = [
        topic
        for module in found.modules
        for topic in module_topics(module, problems)
        if (topic["module"], topic["path"]) not in documents
    ]

    migrations = [migration for module in found.modules for migration in module_migrations(module, problems)]
    templates = [template for module in found.modules for template in module_templates(module, found.folders, problems)]

    return {
        "roots": [str(root) for root in roots],
        "skills": sorted(found.skills, key=lambda item: str(item["skill"])),
        "documents": sorted(documents.values(), key=lambda item: (str(item["module"]), str(item["path"]))),
        "topics": sorted(topics, key=lambda item: (str(item["module"]), str(item["path"]))),
        "templates": templates,
        "migrations": sorted(migrations, key=lambda item: (str(item["module"]), migration_number(str(item["path"])))),
        "problems": problems,
    }


def record_document(
    documents: dict[tuple[str, str], dict[str, object]],
    problems: list[dict[str, object]],
    folders: dict[str, Path],
    module: Module,
    entry: object,
    *,
    include_content: bool,
) -> None:
    folder = module.folder
    name = entry.get("path") if isinstance(entry, dict) else None
    if not isinstance(name, str):
        problems.append(
            {"kind": "knowledge", "skill": folder.name, "problem": f"knowledge entry {entry!r} has no path"}
        )
        return
    relative = safe_skill_relative(name)
    if relative is None:
        problems.append({"kind": "knowledge", "skill": folder.name, "problem": f"knowledge names unsafe path {name!r}"})
        return
    covered = entry.get("skills", "*")
    if covered == "*":
        skills = list(module.skills)
    elif isinstance(covered, list) and all(isinstance(skill, str) and skill for skill in covered):
        skills = list(dict.fromkeys(covered))
    else:
        problems.append(
            {
                "kind": "knowledge",
                "skill": folder.name,
                "problem": f"knowledge entry {name!r}: 'skills' is neither \"*\" nor a list of skill names",
            }
        )
        return
    key = (module.code, relative.as_posix())
    if key in documents:
        problems.append({"kind": "knowledge", "skill": folder.name, "problem": f"knowledge names {name!r} twice"})
        return

    path = folder.joinpath(*relative.parts)
    try:
        raw = read_document(path, folder)
    except (OSError, ValueError) as error:
        problems.append(
            {"kind": "document", "skill": folder.name, "document": str(path), "problem": f"{path}: {error}"}
        )
        return
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeError as error:
        problems.append(
            {
                "kind": "document",
                "skill": folder.name,
                "document": str(path),
                "problem": f"{path}: not valid UTF-8, so it is not a knowledge document: {error}",
            }
        )
        return

    document: dict[str, object] = {
        "module": module.code,
        "path": relative.as_posix(),
        "skills": skills,
        "installed_skills": [skill for skill in skills if skill in folders],
        "reported_from": folder.name,
    }
    if include_content:
        document["content"] = text
    documents[key] = document


def module_topics(module: Module, problems: list[dict[str, object]]) -> list[dict[str, object]]:
    folder = module.folder
    try:
        found = sorted(path for path in (folder / TOPICS_DIR).glob("*.md") if path != folder / HELP_NAME)
    except OSError:
        return []
    topics: list[dict[str, object]] = []
    for path in found:
        try:
            read_document(path, folder).decode("utf-8-sig")
        except (OSError, ValueError) as error:
            problems.append(
                {"kind": "document", "skill": folder.name, "document": str(path), "problem": f"{path}: {error}"}
            )
            continue
        topics.append(
            {"module": module.code, "topic": path.stem, "path": f"{TOPICS_DIR}/{path.name}", "file": str(path)}
        )
    return topics


def module_templates(
    module: Module,
    folders: dict[str, Path],
    problems: list[dict[str, object]],
    *,
    include_details: bool = False,
) -> list[dict[str, object]]:
    """The document templates a module ships, from its record and its skills' assets."""
    places = [(module.folder / TEMPLATES_DIR, module.folder, None)]
    places += [(folders[name] / ASSETS_DIR, folders[name], name) for name in module.skills if name in folders]
    templates: list[dict[str, object]] = []
    for place, owner, skill in places:
        try:
            found = sorted(place.glob("*.md"))
        except OSError:
            continue
        for path in found:
            try:
                meta = read_fields(read_document(path, owner).decode("utf-8-sig"))
            except (OSError, ValueError) as error:
                problems.append(
                    {"kind": "document", "skill": owner.name, "document": str(path), "problem": f"{path}: {error}"}
                )
                continue
            extends, template = scalar(meta, "extends"), scalar(meta, "template")
            if not extends and not template:
                continue
            agents = list(dict.fromkeys([*([skill] if skill else []), *listed(meta.get("agents"))]))
            item: dict[str, object] = {
                "module": module.code,
                **({"extends": extends} if extends else {"id": template}),
                **({"version": scalar(meta, "version")} if scalar(meta, "version") else {}),
                "description": scalar(meta, "description"),
                **({"agents": agents} if agents else {}),
            }
            if include_details:
                item["label"] = scalar(meta, "label") or format_label(extends or template)
                if scalar(meta, "not_for"):
                    item["not_for"] = scalar(meta, "not_for")
                if scalar(meta, "category"):
                    item["category"] = scalar(meta, "category")
            templates.append(item)
    return sorted(templates, key=lambda item: str(item.get("id") or item.get("extends")))


def module_migrations(module: Module, problems: list[dict[str, object]]) -> list[dict[str, object]]:
    """The migrations a record ships: its `migration-<n>.toml` files, in number order."""
    folder = module.folder
    try:
        found = sorted(
            path for path in folder.glob("*.toml") if path.name not in (MANIFEST_NAME, ROSTER_NAME, RETIRED_NAME)
        )
    except OSError:
        return []
    migrations: list[dict[str, object]] = []
    for path in found:
        try:
            data = tomllib.loads(read_document(path, folder).decode("utf-8-sig"))
        except (OSError, ValueError) as error:
            problems.append(migration_problem(folder, path, str(error)))
            continue
        if MIGRATION_TABLE not in data:
            continue
        table = data[MIGRATION_TABLE]
        if not isinstance(table, dict):
            problems.append(migration_problem(folder, path, "'migration' is not a table"))
            continue
        fields = {name: table.get(name) for name in MIGRATION_FIELDS}
        missing = [name for name, value in fields.items() if not isinstance(value, str) or not value.strip()]
        checklist = table.get("checklist")
        if (
            not isinstance(checklist, list)
            or not checklist
            or not all(isinstance(item, str) and item.strip() for item in checklist)
        ):
            missing.append("checklist")
        if missing:
            problems.append(migration_problem(folder, path, f"[migration] needs non-empty {', '.join(missing)}"))
            continue
        if fields["module"] != module.code:
            problems.append(
                migration_problem(
                    folder, path, f"[migration] module {fields['module']!r} is not this record's {module.code!r}"
                )
            )
            continue
        if migration_number(path.name) is None:
            problems.append(migration_problem(folder, path, "a migration file must be named migration-<n>.toml"))
            continue
        listed_fields = {name: fields[name] for name in ("from", "to", "title")}
        migrations.append({"module": module.code, "path": path.name, "file": str(path), **listed_fields})
    numbers = [migration_number(str(item["path"])) for item in migrations]
    duplicated = {number for number in numbers if numbers.count(number) > 1}
    for item in migrations:
        if migration_number(str(item["path"])) in duplicated:
            problems.append(
                migration_problem(
                    folder, Path(str(item["file"])), "another migration of this module has the same number"
                )
            )
    kept = [item for item in migrations if migration_number(str(item["path"])) not in duplicated]
    return sorted(kept, key=lambda item: migration_number(str(item["path"])))


def migration_number(name: str) -> int | None:
    match = MIGRATION_NAME.fullmatch(name)
    return int(match.group(1)) if match else None


def migration_problem(folder: Path, path: Path, problem: str) -> dict[str, object]:
    return {"kind": "migration", "skill": folder.name, "document": str(path), "problem": f"{path}: {problem}"}


# ---------------------------------------------------------------------------
# Hybrid 3-layer index, compact digest, BM25 search, topic & template queries
# ---------------------------------------------------------------------------


def first_summary_sentence(description: str) -> str:
    """Extract the summary before `Use when` / `Use if`, or the first sentence."""
    if not description:
        return ""
    text = " ".join(description.split())
    match = _USE_TRIGGER_RE.search(text)
    head = text[: match.start()].strip() if match else text
    if not head:
        head = text
    return head.rstrip(" ,;:")


def read_skill_description(folder: Path) -> str:
    skill_md = folder / "SKILL.md"
    if not skill_md.is_file():
        return ""
    try:
        raw = read_document(skill_md, folder).decode("utf-8-sig")
        meta = frontmatter.load(frontmatter.split(raw)[0], typed=True)
    except (OSError, UnicodeError, ValueError):
        return ""
    desc = meta.get("description")
    return desc.strip() if isinstance(desc, str) else ""


def parse_routing(module: Module, problems: list[dict[str, object]]) -> dict[str, object] | None:
    """Parse `help/routing.toml` for a module record, returning None if absent."""
    routing_path = module.folder / ROUTING_NAME
    if not routing_path.exists() and not routing_path.is_symlink():
        return None
    try:
        raw = read_document(routing_path, module.folder).decode("utf-8-sig")
        data = tomllib.loads(raw)
    except (OSError, UnicodeError, ValueError, tomllib.TOMLDecodeError) as error:
        problems.append(
            {
                "kind": "routing",
                "skill": module.folder.name,
                "document": str(routing_path),
                "problem": f"{routing_path}: {error}",
            }
        )
        return None

    mod_table = data.get("module")
    if not isinstance(mod_table, dict):
        problems.append(
            {
                "kind": "routing",
                "skill": module.folder.name,
                "document": str(routing_path),
                "problem": f"{routing_path}: missing [module] table",
            }
        )
        return None

    role = mod_table.get("role")
    if not isinstance(role, str) or not role.strip():
        problems.append(
            {
                "kind": "routing",
                "skill": module.folder.name,
                "document": str(routing_path),
                "problem": f"{routing_path}: [module] requires non-empty 'role'",
            }
        )
        role = ""

    rules = (
        [r.strip() for r in mod_table.get("rules", []) if isinstance(r, str) and r.strip()]
        if isinstance(mod_table.get("rules"), list)
        else []
    )
    routes: list[dict[str, object]] = []
    for entry in data.get("routes", []) if isinstance(data.get("routes"), list) else []:
        if not isinstance(entry, dict):
            continue
        kind = str(entry.get("kind", "")).strip()
        when = str(entry.get("when", "")).strip()
        recommend = str(entry.get("recommend", "")).strip()
        why = str(entry.get("why", "")).strip()
        alt = (
            [str(a).strip() for a in entry.get("alt", []) if isinstance(a, str) and a.strip()]
            if isinstance(entry.get("alt"), list)
            else []
        )
        topic = str(entry.get("topic", "")).strip()
        routes.append({"kind": kind, "when": when, "recommend": recommend, "alt": alt, "why": why, "topic": topic})

    slots: list[dict[str, str]] = []
    for entry in data.get("slots", []) if isinstance(data.get("slots"), list) else []:
        if not isinstance(entry, dict):
            continue
        target = str(entry.get("module", "")).strip()
        slots.append(
            {
                "from": module.code,
                "target": target,
                "module": target or module.code,
                "when": str(entry.get("when", "")).strip(),
                "recommend": str(entry.get("recommend", "")).strip(),
                "why": str(entry.get("why", "")).strip(),
            }
        )

    sources: list[dict[str, object]] = []
    for entry in data.get("sources", []) if isinstance(data.get("sources"), list) else []:
        if not isinstance(entry, dict):
            continue
        sid = str(entry.get("id", "")).strip()
        when = str(entry.get("when", "")).strip()
        how = str(entry.get("how", "")).strip()
        if not (sid and when and how):
            continue
        tags = (
            [str(t).strip() for t in entry.get("tags", []) if isinstance(t, str) and t.strip()]
            if isinstance(entry.get("tags"), list)
            else []
        )
        agents = (
            [str(a).strip() for a in entry.get("agents", []) if isinstance(a, str) and a.strip()]
            if isinstance(entry.get("agents"), list)
            else []
        )
        sources.append({"id": sid, "when": when, "how": how, "tags": tags, "agents": agents, "owner": module.code})

    return {
        "role": role.strip(),
        "not_for": str(mod_table.get("not_for", "")).strip(),
        "status_script": str(mod_table.get("status_script", "")).strip(),
        "docs_url": str(mod_table.get("docs_url", "")).strip(),
        "rules": rules,
        "routes": routes,
        "slots": slots,
        "sources": sources,
        "path": str(routing_path),
    }


def parse_skill_help(
    folder: Path,
    skill_entry: dict[str, object],
    manifest_data: dict[str, object],
    problems: list[dict[str, object]],
) -> dict[str, object]:
    """Read `[skill.help]` from `bmod.toml` and fall back to `SKILL.md` description."""
    skill_table = manifest_data.get("skill")
    help_table = skill_table.get("help") if isinstance(skill_table, dict) else None
    if help_table is not None and not isinstance(help_table, dict):
        problems.append(manifest_problem(folder, f"{folder / MANIFEST_NAME}: [skill.help] must be a table"))
        help_table = {}
    help_table = help_table if isinstance(help_table, dict) else {}

    summary = help_table.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        summary = first_summary_sentence(read_skill_description(folder))
    else:
        summary = summary.strip()

    after_raw = help_table.get("after", [])
    after = [a.strip() for a in after_raw if isinstance(a, str) and a.strip()] if isinstance(after_raw, list) else []

    return {
        "skill": skill_entry["skill"],
        "module": skill_entry["module"],
        "bmod": skill_entry["bmod"],
        "persona": str(help_table.get("persona", "")).strip(),
        "phase": str(help_table.get("phase", "")).strip(),
        "summary": summary,
        "when": str(help_table.get("when", "")).strip(),
        "not_when": str(help_table.get("not_when", "")).strip(),
        "writes": str(help_table.get("writes", "")).strip(),
        "after": after,
    }


def split_markdown_sections(body: str) -> list[tuple[str, str]]:
    """Split markdown body into `(heading, text)` chunks at `##` headings outside fences."""
    sections: list[tuple[str, list[str]]] = [("", [])]
    fence: tuple[str, int] | None = None
    for line in body.replace("\r\n", "\n").split("\n"):
        fm = _FENCE_RE.match(line)
        if fm:
            marker = fm.group(1)
            if fence is None:
                fence = (marker[0], len(marker))
            elif marker[0] == fence[0] and len(marker) >= fence[1] and line.strip() == marker:
                fence = None
        elif fence is None:
            hm = _SECTION_2_RE.match(line)
            if hm:
                sections.append((hm.group(1).strip(), []))
                continue
        sections[-1][1].append(line)
    out = [(heading, "\n".join(lines).strip()) for heading, lines in sections if heading or "\n".join(lines).strip()]
    return out


def resolve_topic_ref(ref: str, default_owner: str) -> str:
    ref = ref.strip()
    if "/" in ref:
        return ref
    return f"{default_owner}/{ref}"


def read_topic_entry(
    path: Path,
    folder: Path,
    owner: str,
    module_code: str | None,
    owner_kind: str,
    problems: list[dict[str, object]],
) -> dict[str, object] | None:
    try:
        text = read_document(path, folder).decode("utf-8-sig")
    except (OSError, UnicodeError, ValueError) as error:
        problems.append(
            {"kind": "document", "skill": folder.name, "document": str(path), "problem": f"{path}: {error}"}
        )
        return None

    meta: dict[str, object] = {}
    body = text
    has_frontmatter = False
    try:
        fm_raw, body = frontmatter.split(text)
        loaded = frontmatter.load(fm_raw, typed=True)
        meta = loaded if isinstance(loaded, dict) else {}
        has_frontmatter = True
    except ValueError as error:
        if text.lstrip().startswith("---"):
            problems.append(
                {
                    "kind": "topic",
                    "skill": folder.name,
                    "document": str(path),
                    "problem": f"{path}: invalid topic frontmatter: {error}",
                }
            )

    title = meta.get("title")
    if not isinstance(title, str) or not title.strip():
        h1 = _HEADING_1_RE.search(body)
        title = h1.group(1).strip() if h1 else path.stem.replace("-", " ").title()
    else:
        title = title.strip()

    when = meta.get("when")
    if not isinstance(when, str) or not when.strip():
        when = next(
            (
                line.strip()
                for line in body.splitlines()
                if line.strip() and not line.lstrip().startswith("#") and not line.lstrip().startswith("<!--")
            ),
            title,
        )
    else:
        when = " ".join(when.split())

    tags_raw = meta.get("tags", [])
    tags = [str(t).strip() for t in tags_raw if isinstance(t, str) and t.strip()] if isinstance(tags_raw, list) else []

    rel_raw = meta.get("related", [])
    related = (
        [resolve_topic_ref(str(r), owner) for r in rel_raw if isinstance(r, str) and r.strip()]
        if isinstance(rel_raw, list)
        else []
    )

    topic_id = f"{owner}/{path.stem}"
    return {
        "id": topic_id,
        "owner": owner,
        "owner_kind": owner_kind,
        "module": module_code,
        "topic": path.stem,
        "path": f"{TOPICS_DIR}/{path.name}",
        "file": str(path),
        "title": title,
        "when": when,
        "tags": tags,
        "related": related,
        "has_frontmatter": has_frontmatter,
        "body": body.strip(),
        "sections": split_markdown_sections(body),
    }


def _library_label(source: str) -> str:
    """Keep credentials and signed links out of offline discovery warnings."""
    if "://" in source:
        try:
            url = urlsplit(source)
            if url.username is not None or url.query or url.fragment:
                return url.hostname or "external source"
        except ValueError:
            return "external source"
    return source


def _resolve_index_templates(
    found: Scan,
    problems: list[dict[str, object]],
    *,
    project_root: Path | None,
    agent: str | None = None,
    remote: bool = False,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Use the execution catalog, retaining the module attribution of each installed library."""
    source_meta = {}
    for module in found.modules:
        source_meta[str(module.folder / TEMPLATES_DIR)] = module.code
        for name in module.skills:
            if name in found.folders:
                source_meta[str(found.folders[name] / ASSETS_DIR)] = module.code

    try:
        result = catalog(project=project_root, found=found, agent=agent, remote=remote)
    except (OSError, ValueError, RuntimeError) as error:
        problems.append({"kind": "templates", "skill": "bmad-facilitate", "fatal": True, "problem": str(error)})
        return [], []
    if "blocked" in result:
        problems.append({"kind": "templates", "skill": "bmad-facilitate", "fatal": True, "problem": result["blocked"]})
        return [], []
    for entry in result["unreachable"]:
        reason = entry["reason"]
        if "id" in entry:
            reason = f"Cannot load template `{entry['id']}`. {reason}"
        problems.append(
            {"kind": "templates", "skill": "bmad-facilitate", "document": entry["source"], "problem": reason}
        )
    for path in result["missing"]:
        problems.append(
            {"kind": "templates", "skill": "bmad-facilitate", "problem": f"Missing template library: {path}"}
        )
    for item in result["orphaned"]:
        problems.append(
            {
                "kind": "templates",
                "skill": "bmad-facilitate",
                "problem": f"{item['file']}: check missing base {item['extends']}",
            }
        )
    for source in result["tool_sources"]:
        problems.append(
            {
                "kind": "templates",
                "skill": "bmad-facilitate",
                "problem": f"External library not searched: {_library_label(source)}",
            }
        )
    shipped, custom = [], []
    for tpl in result["templates"]:
        mod_code = source_meta.get(tpl["source"], "custom:project")
        tid = tpl["id"]
        if errors := tpl["_order_errors"]:
            problems.append(
                {
                    "kind": "templates",
                    "skill": "bmad-facilitate",
                    "problem": f"Cannot load template `{tid}`. Fix facilitation_order: {', '.join(errors)}",
                }
            )
            continue
        agents = tpl["agents"]
        item: dict[str, object] = {
            "module": mod_code,
            "id": tid,
            **({"version": str(tpl["version"])} if tpl.get("version") else {}),
            "label": str(tpl.get("label") or format_label(tid)),
            "description": str(tpl.get("description") or ""),
            **({"not_for": str(tpl["not_for"])} if tpl.get("not_for") else {}),
            **({"category": str(tpl["category"])} if tpl.get("category") else {}),
            **({"agents": agents} if agents else {}),
            **({"companions": tpl["companions"]} if tpl.get("companions") else {}),
        }
        if mod_code.startswith("custom:"):
            custom.append(item)
        else:
            shipped.append(item)

    shipped.sort(key=lambda item: (str(item.get("module", "")), str(item.get("id", ""))))
    custom.sort(key=lambda item: str(item.get("id", "")))
    return shipped, custom


def collect_custom_templates(project_root: Path | None) -> list[dict[str, object]]:
    """Collect custom project templates only; kept for callers outside `build_index()`."""
    if project_root is None:
        return []
    proj_tpl_dir = project_root / "_bmad" / "custom" / "facilitate-templates"
    try:
        if not proj_tpl_dir.is_dir():
            return []
    except OSError:
        return []
    res = scan_templates([str(proj_tpl_dir)])
    out: list[dict[str, object]] = []
    for tpl in res["templates"]:
        tid = str(tpl.get("id", ""))
        if not tid:
            continue
        out.append(
            {
                "module": "custom:project",
                "id": tid,
                "label": str(tpl.get("label") or format_label(tid)),
                "description": str(tpl.get("description") or ""),
                **({"not_for": str(tpl["not_for"])} if tpl.get("not_for") else {}),
                **({"category": str(tpl["category"])} if tpl.get("category") else {}),
                **({"agents": list(tpl["agents"])} if tpl.get("agents") else {}),
            }
        )
    return sorted(out, key=lambda item: str(item["id"]))


def collect_custom_knowledge(
    project_root: Path | None,
    problems: list[dict[str, object]],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Load local `_bmad/custom/knowledge/*.md` topics and project `[core.knowledge_sources.<id>]`."""
    topic_by_slug: dict[str, dict[str, object]] = {}

    if project_root is not None:
        proj_dir = project_root / "_bmad" / "custom" / "knowledge"
        try:
            if proj_dir.is_dir():
                for path in sorted(proj_dir.glob("*.md")):
                    entry = read_topic_entry(path, proj_dir, "custom", "custom", "custom", problems)
                    if entry is not None:
                        topic_by_slug[path.stem] = entry
        except OSError:
            pass

    sources: list[dict[str, object]] = []
    if project_root is not None:
        bmad_dir = project_root / "_bmad"
        try:
            has_bmad = bmad_dir.is_dir()
        except OSError:
            has_bmad = False
        if has_bmad:
            try:
                roots = find_bmad_roots(project_root) or (project_root,)
                resolved = resolve_knowledge_sources(
                    central_config_layers_for_roots(roots, require_project=False, include_module_defaults=False),
                    project_root=roots[-1],
                )
            except ConfigError as error:
                problems.append({"kind": "custom_knowledge", "skill": "custom", "problem": str(error)})
                resolved = {"sources": []}
            for entry in resolved["sources"]:
                if entry.get("ignored"):
                    continue
                when = " ".join(entry["guidance"].split()) or f"{entry['kind']} knowledge source"
                target = " ".join((entry.get("resolved_target") or entry["target"]).split())
                sources.append(
                    {
                        "id": entry["id"],
                        "when": when,
                        "how": " ".join(part for part in (entry["kind"], entry["tool"], target) if part),
                        "tags": list(entry["scope"]),
                        "agents": [],
                        "owner": "custom",
                    }
                )

    return sorted(topic_by_slug.values(), key=lambda item: str(item["id"])), sources


_JOURNEY_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_JOURNEY_OFFER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*(?::[a-zA-Z0-9_-]+)?")
_JOURNEY_LINK = re.compile(rf"[a-zA-Z0-9][a-zA-Z0-9_-]*/{_JOURNEY_SLUG.pattern}")


def _journey_refs(data: dict, key: str, pattern: re.Pattern) -> list[str]:
    values = data.get(key, [])
    if not isinstance(values, list) or not all(isinstance(v, str) and pattern.fullmatch(v) for v in values):
        raise ValueError(f"invalid {key} list")
    return values


def read_journey(path: Path, root: Path, *, saved: bool = False) -> dict:
    """Keep the original TOML for a portable copy, without expanding private settings into it."""
    text = read_document(path, root).decode("utf-8-sig")
    phases = tomllib.loads(text)
    guide = {"file": str(path), "source": text}
    fields = ["name", "when", "why"]
    if "confirmed_outcome" in phases:
        if not saved:
            raise ValueError("confirmed_outcome belongs only in a saved Journey")
        fields.append("confirmed_outcome")
    for key in fields:
        value = phases.pop(key, None)
        if not isinstance(value, str) or not value.strip() or len(value.splitlines()) != 1:
            raise ValueError(f"expected one line for {key}")
        guide[key] = value.strip()
    guide["next"] = _journey_refs(phases, "next", _JOURNEY_LINK)
    phases.pop("next", None)
    if not phases:
        raise ValueError("expected at least one phase")
    for name, phase in phases.items():
        if not _JOURNEY_SLUG.fullmatch(name) or not isinstance(phase, dict) or phase.keys() - {"suggest", "guidance"}:
            raise ValueError(f"expected a phase with suggest or guidance for {name!r}")
        advice = phase.get("guidance", "")
        if not isinstance(advice, str) or not (_journey_refs(phase, "suggest", _JOURNEY_OFFER) or advice.strip()):
            raise ValueError(f"empty or invalid guidance for {name!r}")
    return {**guide, "phases": phases}


def discover_journeys(modules: list[Module], project: Path | None, problems: list[dict]) -> dict[str, dict]:
    """Module/slug is the stable ID. A nearer project can explicitly replace a whole guide."""
    guides = {}
    libraries = [(m.folder, m.code, m.folder / "journeys") for m in modules]
    if project:
        try:
            roots = find_bmad_roots(project) or (project,)
        except ConfigError as error:
            problems.append({"kind": "journey", "problem": str(error)})
            return {}
        for root in roots:
            directory = root / "_bmad" / "custom" / "journeys"
            try:
                if directory.is_dir():
                    libraries.extend((root / "_bmad", p.name, p) for p in sorted(directory.iterdir()) if p.is_dir())
            except OSError as error:
                problems.append({"kind": "journey", "document": str(directory), "problem": str(error)})
    for root, owner, directory in libraries:
        try:
            files = sorted(directory.glob("*.toml"))
        except OSError as error:
            problems.append({"kind": "journey", "document": str(directory), "problem": str(error)})
            continue
        for path in files:
            key = f"{owner}/{path.stem}"
            try:
                if not MODULE_NAME.fullmatch(owner) or not _JOURNEY_SLUG.fullmatch(path.stem):
                    raise ValueError("use module/short-name.toml")
                guides[key] = read_journey(path, root)
            except (OSError, ValueError, RuntimeError) as error:
                # A broken team replacement must not silently offer the stock process.
                guides.pop(key, None)
                problems.append({"kind": "journey", "document": str(path), "problem": f"{path}: {error}"})
    return dict(sorted(guides.items()))


def journey_lines(guides: dict[str, dict]) -> list[str]:
    return [f"- `{key}` {g['name']} · {g['when']} {g['why']}" for key, g in guides.items()]


def resolve_journey(guide: dict, index: dict, found: Scan, project: Path | None) -> dict:
    """Describe the available choices without executing prompts, startup steps or referenced files."""
    roots = (find_bmad_roots(project) or (project,)) if project else ()
    templates = {t["id"]: t for t in index["templates"] + index["custom_templates"]}
    skills = {s["skill"]: s for s in index["skills"]}
    installed = {k: p.resolve() for k, p in found.folders.items() if (p / "SKILL.md").is_file()}
    for mod in found.modules:
        if mod.folder.name not in mod.skills:
            installed.pop(mod.folder.name, None)

    agents = {}

    def settings(key):
        if key not in agents:
            folder = installed[key]
            agents[key] = (
                load_customization_for_roots(roots, folder).get("agent", {})
                if (folder / "customize.toml").is_file()
                else {}
            )
        agent = agents[key]
        if not isinstance(agent, dict) or not isinstance(agent.get("name", ""), str):
            raise ValueError(f"Invalid agent settings for {key}")
        return agent

    def describe(ref):
        name, _, code = ref.partition(":")
        if not code and name in templates:
            if name in installed:
                return {"unavailable": "Ambiguous skill and template ID"}
            if "bmad-facilitate" not in installed:
                return {"unavailable": "Missing bmad-facilitate"}
            tpl = templates[name]
            owners = {o: settings(o).get("name", o) for o in tpl.get("agents", []) if o in installed}
            option = {"template": tpl["label"], "via": "bmad-facilitate", "owners": owners}
            if tpl.get("companions"):
                option["companions"] = tpl["companions"]
            return option
        if name not in installed:
            return {"unavailable": "No installed match"}
        agent = settings(name)
        option = {"agent": agent["name"]} if agent.get("name") else {"skill": name}
        if code:
            entries = agent.get("menu", [])
            if not isinstance(entries, list) or not all(isinstance(m, dict) for m in entries):
                raise ValueError(f"Invalid menu for {name}")
            menu = next((m for m in entries if m.get("code") == code), None)
            if not menu:
                return {"unavailable": "Missing capability"}
            if not all(isinstance(menu.get(field, ""), str) for field in ("skill", "prompt", "description")):
                raise ValueError(f"Invalid menu entry for {ref}")
            skill = menu.get("skill", "").strip()
            prompt = menu.get("prompt", "").strip()
            if bool(skill) == bool(prompt) or (skill and skill not in installed):
                return {"unavailable": "Missing capability or target skill"}
            option["capability"] = menu.get("description", code)
            return option
        writes = skills.get(name, {}).get("writes")
        if writes:
            option["writes"] = writes
        return option

    choices = {}
    for phase in guide["phases"].values():
        for ref in phase.get("suggest", []):
            if ref not in choices:
                try:
                    choices[ref] = describe(ref)
                except (ConfigError, OSError, ValueError) as error:
                    choices[ref] = {"unavailable": str(error)}
    fields = ("file", "name", "when", "why", "confirmed_outcome", "phases")
    return {
        **{key: guide[key] for key in fields if key in guide},
        "options": choices,
        "next": [key for key in guide["next"] if key in index["journeys"]],
    }


def build_index(
    roots: list[Path],
    *,
    project_root: Path | None = None,
    template_agent: str | None = None,
    remote_templates: bool = False,
    found: Scan | None = None,
) -> dict[str, object]:
    """Index module help, Journeys, skills, topics and effective templates."""
    found = found or scan(roots)
    problems = list(found.problems)

    manifests: dict[str, dict[str, object]] = {}
    for name, folder in found.folders.items():
        manifest = folder / MANIFEST_NAME
        if manifest.is_file():
            try:
                manifests[name] = tomllib.loads(manifest.read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError, tomllib.TOMLDecodeError):
                manifests[name] = {}

    record_folders = {module.folder.resolve(): module for module in found.modules}
    modules_out: list[dict[str, object]] = []
    topics: list[dict[str, object]] = []
    seen_topic_files: set[Path] = set()

    topics_by_id: dict[str, str] = {}

    def _add_topic(entry: dict[str, object] | None) -> None:
        if entry is None:
            return
        tid = str(entry["id"])
        src_file = str(entry["file"])
        if tid in topics_by_id:
            problems.append(
                {
                    "kind": "topic",
                    "skill": str(entry["owner"]),
                    "document": src_file,
                    "problem": f"duplicate topic ID {tid!r} ({topics_by_id[tid]} and {src_file})",
                }
            )
        else:
            topics_by_id[tid] = src_file
        topics.append(entry)

    for module in found.modules:
        routing = parse_routing(module, problems)
        legacy_help = ""
        legacy_docs: list[dict[str, object]] = []
        if routing is None:
            help_path = module.folder / HELP_NAME
            if help_path.is_file():
                try:
                    legacy_help = read_document(help_path, module.folder).decode("utf-8-sig").strip()
                except (OSError, UnicodeError, ValueError) as error:
                    problems.append(
                        {
                            "kind": "document",
                            "skill": module.folder.name,
                            "document": str(help_path),
                            "problem": f"{help_path}: {error}",
                        }
                    )
            entries = module.table.get("knowledge", [])
            if isinstance(entries, list):
                docs_map: dict[tuple[str, str], dict[str, object]] = {}
                for entry in entries:
                    record_document(docs_map, problems, found.folders, module, entry, include_content=True)
                legacy_docs = list(docs_map.values())

        modules_out.append(
            {
                "code": module.code,
                "folder": module.folder.name,
                "skills": list(module.skills),
                "installed_skills": [s for s in module.skills if s in found.folders],
                "has_guidance": "guidance" in module.table,
                "routing": routing,
                "legacy_help": legacy_help,
                "legacy_docs": legacy_docs,
            }
        )

        topics_dir = module.folder / TOPICS_DIR
        if topics_dir.is_dir():
            for path in sorted(topics_dir.glob("*.md")):
                if path.name == "help.md":
                    continue
                seen_topic_files.add(path.resolve())
                _add_topic(read_topic_entry(path, module.folder, module.code, module.code, "module", problems))

    # Scan member skill folders (and standalone skills) for `[skill.help]` and `<skill>/help/*.md`.
    skills_out: list[dict[str, object]] = []
    for skill_entry in sorted(found.skills, key=lambda item: str(item["skill"])):
        skill_name = str(skill_entry["skill"])
        folder = found.folders[skill_name]
        manifest_data = manifests.get(skill_name, {})
        skills_out.append(parse_skill_help(folder, skill_entry, manifest_data, problems))

        if folder.resolve() not in record_folders:
            topics_dir = folder / TOPICS_DIR
            if topics_dir.is_dir():
                for path in sorted(topics_dir.glob("*.md")):
                    if path.name == "help.md" or path.resolve() in seen_topic_files:
                        continue
                    seen_topic_files.add(path.resolve())
                    mod_code = str(skill_entry["module"]) if skill_entry["module"] else None
                    _add_topic(read_topic_entry(path, folder, skill_name, mod_code, "skill", problems))

    templates, custom_templates = _resolve_index_templates(
        found, problems, project_root=project_root, agent=template_agent, remote=remote_templates
    )
    custom_topics, config_sources = collect_custom_knowledge(project_root, problems)
    topics.extend(custom_topics)

    sources_by_key: dict[tuple[str, str], dict[str, object]] = {}
    for mod in modules_out:
        routing = mod.get("routing")
        if isinstance(routing, dict):
            for src in routing.get("sources", []):
                sources_by_key[(str(src.get("owner") or mod["code"]), str(src["id"]))] = dict(src)
    for src in config_sources:
        sources_by_key[(str(src.get("owner") or "custom"), str(src["id"]))] = dict(src)

    # Map agent -> template IDs across both shipped and custom replacements.
    agent_templates: dict[str, list[str]] = {}
    for tpl in templates + custom_templates:
        tid = str(tpl.get("id") or tpl.get("extends") or "")
        if not tid:
            continue
        for agent in tpl.get("agents", []):
            agent_templates.setdefault(str(agent), []).append(tid)
    for skill_item in skills_out:
        tids = list(dict.fromkeys(agent_templates.get(str(skill_item["skill"]), [])))
        skill_item["templates"] = tids

    # Compute reverse backlinks across all topics.
    backlinks: dict[str, list[str]] = {}
    for topic in topics:
        src = str(topic["id"])
        for target in topic["related"]:
            backlinks.setdefault(target, []).append(src)
    for topic in topics:
        topic["backlinks"] = sorted(dict.fromkeys(backlinks.get(str(topic["id"]), [])))

    migrations = [migration for module in found.modules for migration in module_migrations(module, problems)]
    return {
        "roots": [str(root) for root in roots],
        "journeys": discover_journeys(found.modules, project_root, problems),
        "modules": sorted(modules_out, key=lambda item: str(item["code"])),
        "skills": skills_out,
        "topics": sorted(topics, key=lambda item: str(item["id"])),
        "sources": sorted(sources_by_key.values(), key=lambda item: (str(item["id"]), str(item.get("owner", "")))),
        "templates": templates,
        "custom_templates": custom_templates,
        "migrations": sorted(migrations, key=lambda item: (str(item["module"]), migration_number(str(item["path"])))),
        "problems": problems,
    }


def render_module_section(mod: dict[str, object]) -> list[str]:
    """Render one module's routing block for `--digest`."""
    code = str(mod["code"])
    routing = mod["routing"]
    if isinstance(routing, dict):
        lines = [f"### {code}", f"Role: {routing['role']}"]
        if routing["not_for"]:
            lines.append(f"Not for: {routing['not_for']}")
        meta_parts = []
        if routing["status_script"]:
            meta_parts.append(f"Status: `{routing['status_script']}`")
        if routing["docs_url"]:
            meta_parts.append(f"Docs: {routing['docs_url']}")
        if meta_parts:
            lines.append(" | ".join(meta_parts))
        if routing["rules"]:
            lines.append("Rules:")
            lines.extend(f"- {rule}" for rule in routing["rules"])
        routes = routing["routes"]
        if routes:
            lines.append("Routes:")
            for r in routes:
                rec = str(r["recommend"])
                if r["alt"]:
                    rec = f"{rec} (alt: {', '.join(r['alt'])})"
                topic_suffix = f" [{r['topic']}]" if r["topic"] else ""
                lines.append(f"- [{r['kind']}] {r['when']} -> **{rec}** — {r['why']}{topic_suffix}")
        return lines

    lines = [f"### {code} (legacy)"]
    if mod["legacy_help"]:
        lines.append(str(mod["legacy_help"]))
    for doc in mod["legacy_docs"]:
        content = str(doc.get("content", "")).strip()
        if content:
            lines.append(content)
    return lines


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def render_slot_row(slot: dict[str, str]) -> str:
    source_mod = slot.get("from") or slot.get("module", "")
    target_mod = slot.get("target") or "-"
    return (
        f"| {_cell(source_mod)} | {_cell(target_mod)} | {_cell(slot['when'])} | "
        f"{_cell(slot['recommend'])} | {_cell(slot['why'])} |"
    )


def render_template_index(templates: list[dict[str, object]]) -> str:
    """Keep each effective template together with all its declared owners."""
    groups: dict[str, list[str]] = {}
    for tpl in templates:
        owners = ", ".join(tpl.get("agents", [])) or "bmad-facilitate"
        heading = f"{tpl['module']} · {owners}"
        description = _cell(tpl.get("description") or tpl["label"])
        groups.setdefault(heading, []).append(f"{tpl['id']} | {description}")
    lines = [f"## Local template index ({len(templates)})"]
    for heading, entries in groups.items():
        lines.extend(["", f"### {heading}", *entries])
    return "\n".join(lines)


def render_digest(roots: list[Path], *, project_root: Path | None = None) -> str:
    """Render the compact Turn-1 Markdown digest for `bmad` Help and Close-time lookup."""
    index = build_index(roots, project_root=project_root)
    modules: list[dict[str, object]] = index["modules"]  # type: ignore[assignment]
    skills: list[dict[str, object]] = index["skills"]  # type: ignore[assignment]
    topics: list[dict[str, object]] = index["topics"]  # type: ignore[assignment]
    sources: list[dict[str, object]] = index["sources"]  # type: ignore[assignment]
    templates: list[dict[str, object]] = index["templates"]  # type: ignore[assignment]
    custom_templates: list[dict[str, object]] = index["custom_templates"]  # type: ignore[assignment]
    problems: list[dict[str, object]] = index["problems"]  # type: ignore[assignment]

    lines = [
        f"# BMad Knowledge Digest ({len(modules)} modules, {len(skills)} skills, {len(topics)} topics, {len(templates)} templates)",
        "",
        "## Modules & Routing",
    ]
    slots: list[dict[str, str]] = []
    for mod in modules:
        lines.append("")
        lines.extend(render_module_section(mod))
        if mod.get("has_guidance"):
            lines.append(f"Guidance: `--guidance --module {mod['code']}`")
        routing = mod.get("routing")
        if isinstance(routing, dict):
            slots.extend(routing.get("slots", []))

    if slots:
        lines.extend(
            ["", "## Cross-Module Slots", "| From | Target | When | Recommend | Why |", "|---|---|---|---|---|"]
        )
        for slot in slots:
            lines.append(render_slot_row(slot))

    if index["journeys"]:
        lines.extend(["", "## Journeys (`--journey <id>`)", *journey_lines(index["journeys"])])

    lines.extend(["", "## Installed Skills & Agents"])
    by_module: dict[str, list[dict[str, object]]] = {}
    for skill in skills:
        key = str(skill["module"] or "(unattached)")
        by_module.setdefault(key, []).append(skill)

    for mod_key in sorted(by_module):
        lines.append(f"### {mod_key}")
        for skill in by_module[mod_key]:
            header_meta = [p for p in (skill["persona"], skill["phase"]) if p]
            tag = f" ({' | '.join(header_meta)})" if header_meta else ""
            # Use concise [skill.help].when in Turn-1 digest, falling back to first sentence of SKILL.md description.
            one_liner = str(skill["when"] or skill["summary"])
            parts = [f"- `{skill['skill']}`{tag}: {one_liner}"]
            if skill["not_when"]:
                parts.append(f"not: {skill['not_when']}")
            if skill["after"]:
                parts.append(f"after: {', '.join(skill['after'])}")
            if skill["templates"]:
                parts.append(f"templates: {', '.join(skill['templates'])}")
            lines.append(" | ".join(parts))

    unassigned = sorted(
        {
            str(t.get("id") or t.get("extends"))
            for t in templates
            if not t.get("agents") and (t.get("id") or t.get("extends"))
        }
    )
    if unassigned:
        lines.extend(["", f"Shared `bmad-facilitate` templates (no fixed agent): {', '.join(unassigned)}"])

    if custom_templates:
        custom_str = ", ".join(str(t["id"]) for t in custom_templates)
        lines.extend(["", f"Custom project templates: {custom_str}"])

    if sources:
        lines.extend(["", "## External & Custom Knowledge"])
        for src in sources:
            ag = ", ".join(src.get("agents", [])) if src.get("agents") else "all"
            lines.append(f"- `{src['id']}` ({ag}): {src['when']} -> {src['how']}")

    if topics:
        lines.extend(["", '## Topics (`--topic <id>` or `--search "<query>"`)'])
        for topic in topics:
            lines.append(f"- `{topic['id']}`: {topic['when']}")

    if problems:
        lines.extend(["", "## Problems"])
        for problem in problems:
            lines.append(f"- [{problem.get('kind', 'problem')}] {problem.get('problem', '')}")

    lines.extend(["", f"--- END DIGEST ({len(modules)} modules, {len(skills)} skills, {len(topics)} topics) ---"])
    return "\n".join(lines) + "\n"


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for tok in _TOKEN_RE.findall(text.lower()):
        if tok in _STOPWORDS:
            continue
        tokens.append(tok)
        if "-" in tok:
            for part in tok.split("-"):
                if part and part not in _STOPWORDS:
                    tokens.append(part)
        # Lightweight morphological folding so plural/gerund forms match base terms.
        base = tok
        if len(base) > 5 and base.endswith("ing"):
            base = base[:-3]
        elif len(base) > 4 and base.endswith("ies"):
            base = base[:-3] + "y"
        elif len(base) > 4 and base.endswith(("ses", "xes", "zes", "ches", "shes")):
            base = base[:-2]
        elif len(base) > 3 and base.endswith("s") and not base.endswith("ss"):
            base = base[:-1]
        if base != tok and base not in _STOPWORDS:
            tokens.append(base)
    return tokens


def search_index(
    index: dict[str, object],
    query: str,
    *,
    modules: list[str] | None = None,
    agent: str | None = None,
    limit: int = 5,
) -> str:
    """Pure-stdlib BM25 + field-weighted search across topic sections, skills, and templates."""
    problems: list[dict[str, object]] = index["problems"]  # type: ignore[assignment]
    lines = []
    for issue in problems:
        if issue.get("kind") == "templates":
            warning = "Templates unavailable." if issue.get("fatal") else "Local template results may be incomplete."
            lines.append(f"{warning} {issue['problem']}")
        elif issue.get("kind") in ("root", "journey"):
            lines.append(f"Discovery incomplete. {issue['problem']}")
    q_tokens = list(dict.fromkeys(_tokenize(query)))
    if not q_tokens:
        return "\n".join([*lines, f'No searchable terms in query: "{query}".'])

    mod_filter = {m.casefold() for m in modules} if modules else None
    docs: list[dict[str, object]] = []

    for mod in index["modules"]:  # type: ignore[index]
        mod_code = str(mod["code"] or "")
        if mod_filter and mod_code.casefold() not in mod_filter:
            continue
        legacy_help = str(mod.get("legacy_help") or "").strip()
        if legacy_help:
            head_text = f"{mod_code} {legacy_help.splitlines()[0]}"
            full_text = f"{mod_code}\n{legacy_help}"
            docs.append(
                {
                    "kind": "topic",
                    "id": f"{mod_code}/help",
                    "module": mod_code,
                    "title": f"{mod_code} help (legacy)",
                    "file": "",
                    "meta_tokens": set(_tokenize(head_text)),
                    "tokens": _tokenize(full_text),
                    "body": legacy_help,
                    "related": [],
                    "backlinks": [],
                }
            )
        for ldoc in mod.get("legacy_docs") or []:
            content = str(ldoc.get("content") or "").strip()
            if not content:
                continue
            lpath = str(ldoc.get("path") or "doc")
            docs.append(
                {
                    "kind": "topic",
                    "id": f"{mod_code}/{lpath}",
                    "module": mod_code,
                    "title": f"{mod_code} > {lpath} (legacy)",
                    "file": "",
                    "meta_tokens": set(_tokenize(f"{mod_code} {lpath}")),
                    "tokens": _tokenize(f"{mod_code} {lpath}\n{content}"),
                    "body": content,
                    "related": [],
                    "backlinks": [],
                }
            )

    for key, guide in index.get("journeys", {}).items():
        owner = key.split("/")[0]
        if mod_filter and owner.casefold() not in mod_filter:
            continue
        terms = _tokenize(f"{key} {guide['name']} {guide['when']} {guide['why']}")
        docs.append(
            {
                "kind": "journey",
                "id": key,
                "module": owner,
                "title": guide["name"],
                "file": guide["file"],
                "meta_tokens": set(terms),
                "tokens": terms,
                "body": f"{guide['when']} {guide['why']} See `--journey {key}`.",
                "related": [],
                "backlinks": [],
            }
        )

    for topic in index["topics"]:  # type: ignore[index]
        mod_code = str(topic["module"] or "")
        if mod_filter and mod_code.casefold() not in mod_filter:
            continue
        meta_text = f"{topic['id']} {topic['title']} {topic['when']} {' '.join(topic['tags'])}"
        sections = topic["sections"] or [(topic["title"], topic["body"])]
        for heading, sec_body in sections:
            head_text = f"{meta_text} {heading}"
            full_text = f"{head_text}\n{sec_body}"
            docs.append(
                {
                    "kind": "topic",
                    "id": topic["id"],
                    "module": mod_code,
                    "title": f"{topic['title']}" + (f" > {heading}" if heading else ""),
                    "file": topic["file"],
                    "meta_tokens": set(_tokenize(head_text)),
                    "tokens": _tokenize(full_text),
                    "body": sec_body or topic["when"],
                    "related": topic["related"],
                    "backlinks": topic["backlinks"],
                }
            )

    for skill in index["skills"]:  # type: ignore[index]
        mod_code = str(skill["module"] or "")
        if mod_filter and mod_code.casefold() not in mod_filter:
            continue
        head_text = f"{skill['skill']} {skill['persona']} {skill['phase']} {skill['summary']} {skill['when']}"
        full_text = f"{head_text} {skill['not_when']} {skill['writes']} {' '.join(skill['templates'])}"
        docs.append(
            {
                "kind": "skill",
                "id": skill["skill"],
                "module": mod_code,
                "title": f"{skill['skill']}" + (f" ({skill['persona']})" if skill["persona"] else ""),
                "file": "",
                "meta_tokens": set(_tokenize(head_text)),
                "tokens": _tokenize(full_text),
                "body": f"{skill['summary']} | when: {skill['when']}"
                + (f" | not_when: {skill['not_when']}" if skill["not_when"] else ""),
                "related": [],
                "backlinks": [],
            }
        )

    for tpl in list(index["templates"]) + list(index["custom_templates"]):  # type: ignore[index]
        mod_code = str(tpl.get("module") or "")
        if mod_filter and mod_code.casefold() not in mod_filter:
            continue
        tid = str(tpl.get("id") or tpl.get("extends") or "")
        tlabel = str(tpl.get("label") or format_label(tid))
        head_text = f"{tid} {tlabel} {tpl.get('category', '')} {' '.join(tpl.get('agents', []))}"
        full_text = f"{head_text} {tpl.get('description', '')} {tpl.get('not_for', '')}"
        docs.append(
            {
                "kind": "template",
                "id": tid,
                "module": mod_code,
                "title": f"Template {tlabel} (`{tid}`, {mod_code})",
                "file": "",
                "agents": [str(a) for a in tpl.get("agents", [])],
                "meta_tokens": set(_tokenize(head_text)),
                "tokens": _tokenize(full_text),
                "body": f"{tpl.get('description', '')}"
                + (f" | not_for: {tpl['not_for']}" if tpl.get("not_for") else ""),
                "related": [],
                "backlinks": [],
            }
        )

    for src in index.get("sources", []):  # type: ignore[union-attr]
        owner = str(src.get("owner") or "")
        if mod_filter and owner.casefold() not in mod_filter:
            continue
        agents_list = [str(a) for a in src.get("agents", [])]
        head_text = f"{src['id']} {src['when']} {' '.join(src.get('tags', []))} {' '.join(agents_list)}"
        full_text = f"{head_text} {src['how']}"
        body = f"{src['when']}\nHow: {src['how']}"
        if agents_list:
            body += f"\nAgents: {', '.join(agents_list)}"
        docs.append(
            {
                "kind": "source",
                "id": src["id"],
                "module": owner,
                "title": f"External source `{src['id']}` ({owner})",
                "file": "",
                "agents": agents_list,
                "meta_tokens": set(_tokenize(head_text)),
                "tokens": _tokenize(full_text),
                "body": body,
                "related": [],
                "backlinks": [],
            }
        )

    if not docs:
        return "\n".join(lines) or f'No documents matched filter for "{query}".'

    N = len(docs)
    df: Counter[str] = Counter()
    for d in docs:
        for t in set(d["tokens"]):  # type: ignore[arg-type]
            df[t] += 1
    avgdl = sum(len(d["tokens"]) for d in docs) / max(1, N)  # type: ignore[arg-type]
    k1, b = 1.5, 0.75

    scored: list[tuple[float, dict[str, object]]] = []
    for d in docs:
        tf = Counter(d["tokens"])  # type: ignore[arg-type]
        dl = len(d["tokens"])  # type: ignore[arg-type]
        score = 0.0
        meta_set: set[str] = d["meta_tokens"]  # type: ignore[assignment]
        for qt in q_tokens:
            if tf[qt] == 0:
                continue
            idf = math.log((N - df[qt] + 0.5) / (df[qt] + 0.5) + 1.0)
            bm25 = idf * (tf[qt] * (k1 + 1)) / (tf[qt] + k1 * (1 - b + b * dl / avgdl))
            if qt in meta_set:
                bm25 *= 2.5
            score += bm25
        if score > 0:
            if agent and (
                (d["kind"] in {"source", "template"} and agent in d.get("agents", []))
                or (d["kind"] == "skill" and d["id"] == agent)
            ):
                score *= 1.35
            scored.append((score, d))

    scored.sort(key=lambda pair: (-pair[0], str(pair[1]["id"])))
    if not scored:
        if lines:
            return "\n".join([*lines, f'No other matches for "{query}".'])
        return f'No matches for "{query}". Try `--digest` or `--templates`.'

    lines.append(f'# Search: "{query}" ({len(scored)} hits, showing top {min(limit, len(scored))})')
    for _, d in scored[:limit]:
        lines.append("")
        lines.append(f"## [{d['kind']}] `{d['id']}` — {d['title']}")
        if d["file"]:
            lines.append(f"File: {d['file']}")
        body = str(d["body"]).strip()
        if len(body) > 1500:
            body = body[:1500].rstrip() + "\n... (use `--topic " + str(d["id"]) + "` for full topic)"
        lines.append(body)
        if d["related"]:
            lines.append(f"Related: {', '.join(d['related'])}")
        if d["backlinks"]:
            lines.append(f"Backlinks: {', '.join(d['backlinks'])}")
    return "\n".join(lines) + "\n"


def render_topic(index: dict[str, object], refs: list[str]) -> tuple[str, int]:
    topics: list[dict[str, object]] = index["topics"]  # type: ignore[assignment]
    by_id = {str(t["id"]): t for t in topics}
    for mod in index.get("modules", []):  # type: ignore[union-attr]
        mod_code = str(mod.get("code") or "")
        legacy_help = str(mod.get("legacy_help") or "").strip()
        if legacy_help:
            lid = f"{mod_code}/help"
            by_id.setdefault(
                lid,
                {
                    "id": lid,
                    "title": f"{mod_code} help (legacy)",
                    "file": "",
                    "related": [],
                    "backlinks": [],
                    "body": legacy_help,
                },
            )
        for ldoc in mod.get("legacy_docs") or []:
            content = str(ldoc.get("content") or "").strip()
            if not content:
                continue
            lpath = str(ldoc.get("path") or "doc")
            lid = f"{mod_code}/{lpath}"
            by_id.setdefault(
                lid,
                {
                    "id": lid,
                    "title": f"{mod_code} > {lpath} (legacy)",
                    "file": "",
                    "related": [],
                    "backlinks": [],
                    "body": content,
                },
            )
    by_slug: dict[str, list[dict[str, object]]] = {}
    for t in topics:
        by_slug.setdefault(str(t["topic"]), []).append(t)

    blocks: list[str] = []
    for ref in refs:
        found = by_id.get(ref)
        if found is None and "/" not in ref:
            matches = by_slug.get(ref, [])
            if len(matches) == 1:
                found = matches[0]
            elif len(matches) > 1:
                names = ", ".join(str(m["id"]) for m in matches)
                return f"error: topic {ref!r} is ambiguous; specify one of: {names}", 1
        if found is None:
            return f"error: unknown topic {ref!r}", 1
        lines = [f"# {found['title']} (`{found['id']}`)"]
        if found.get("file"):
            lines.append(f"File: {found['file']}")
        if found["related"]:
            lines.append(f"Related: {', '.join(found['related'])}")
        if found["backlinks"]:
            lines.append(f"Backlinks: {', '.join(found['backlinks'])}")
        lines.extend(["", str(found["body"])])
        blocks.append("\n".join(lines))
    return "\n\n---\n\n".join(blocks) + "\n", 0


def render_templates(
    index: dict[str, object],
    *,
    module: str | None = None,
    modules: list[str] | None = None,
    agent: str | None = None,
    query: str | None = None,
) -> str:
    all_tpls = list(index["templates"]) + list(index["custom_templates"])  # type: ignore[index]
    mod_list = list(modules or [])
    if module:
        mod_list.append(module)
    mod_filter = {m.casefold() for m in mod_list} if mod_list else None
    q_tokens = set(_tokenize(query)) if query else set()

    filtered: list[dict[str, object]] = []
    for tpl in all_tpls:
        if mod_filter and str(tpl.get("module", "")).casefold() not in mod_filter:
            continue
        agents = [str(a) for a in tpl.get("agents", [])]
        if agent and agent not in agents:
            continue
        if q_tokens:
            hay = set(
                _tokenize(
                    f"{tpl.get('id', '')} {tpl.get('label', '')} {tpl.get('extends', '')} {tpl.get('description', '')} {tpl.get('not_for', '')} {tpl.get('category', '')}"
                )
            )
            if not (q_tokens & hay):
                continue
        filtered.append(tpl)

    if not filtered:
        return "No matching templates found."
    lines = ["| Name | ID | Module | Agents | Category | Description | Not for |", "|---|---|---|---|---|---|---|"]
    for tpl in filtered:
        tid = str(tpl.get("id") or f"extends:{tpl.get('extends')}")
        raw_id = str(tpl.get("id") or tpl.get("extends") or "")
        label = str(tpl.get("label") or format_label(raw_id))
        agents_str = ", ".join(str(a) for a in tpl.get("agents", [])) or "bmad-facilitate"
        lines.append(
            f"| {_cell(label)} | `{_cell(tid)}` | {_cell(tpl.get('module', ''))} | {_cell(agents_str)} | "
            f"{_cell(tpl.get('category', ''))} | {_cell(tpl.get('description', ''))} | {_cell(tpl.get('not_for', ''))} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
