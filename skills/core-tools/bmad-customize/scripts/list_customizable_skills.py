#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Enumerate customizable BMad skills installed alongside this one.

Scans a skills directory (by default: the directory this script's own skill
lives in, derived from __file__), finds every sibling directory containing a
`customize.toml`, classifies each as agent and/or workflow based on its
top-level blocks, reads the skill's SKILL.md frontmatter description for a
one-liner, and checks whether override files already exist in
`{project-root}/_bmad/custom/`.

Skills in BMad are loaded either from a project-local location (e.g. the
project's `.claude/skills/` or `.cursor/skills/`) or from a user-global
location (e.g. `~/.claude/skills/`). We do not hardcode those paths — the
running skill's own location is the source of truth for sibling discovery.
`--extra-root` is available for the rare case where skills live in multiple
locations on the same machine.

Output: JSON to stdout. Non-empty `errors[]` in the payload is non-fatal
by contract — the scanner surfaces malformed TOML, missing roots, and
skills with no customization block as data for the caller to display,
and still exits 0. Exit 2 is reserved for invocation errors (e.g.
missing or unreadable `--project-root`) where no useful payload can be
produced.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402

# Top-level TOML blocks that indicate a customization surface.
SURFACE_KEYS = ("agent", "workflow")
_FALLBACK_RESERVED_CUSTOM_FILES: frozenset[str] = frozenset(
    {
        "config.toml",
        "config.user.toml",
        "bmad-state.user.toml",
        "rules.toml",
        "rules.user.toml",
        "hooks.toml",
        "hooks.user.toml",
    }
)


def _load_reserved_custom_files() -> frozenset[str]:
    """Load shared `RESERVED_CUSTOM_FILES` from sibling `bmad/scripts/config_utils.py` when present."""
    sibling_scripts = Path(__file__).resolve().parents[2] / "bmad" / "scripts"
    if not (sibling_scripts / "config_utils.py").is_file():
        return _FALLBACK_RESERVED_CUSTOM_FILES
    inserted = False
    try:
        if str(sibling_scripts) not in sys.path:
            sys.path.insert(0, str(sibling_scripts))
            inserted = True
        from config_utils import RESERVED_CUSTOM_FILES as shared_reserved

        if isinstance(shared_reserved, frozenset):
            return shared_reserved
    except Exception:
        pass
    finally:
        if inserted and sys.path and sys.path[0] == str(sibling_scripts):
            sys.path.pop(0)
    return _FALLBACK_RESERVED_CUSTOM_FILES


RESERVED_CUSTOM_FILES: frozenset[str] = _load_reserved_custom_files()


def default_skills_root() -> Path:
    """Derive the skills root from this script's location.

    Layout assumption: {skills_root}/bmad-customize/scripts/list_customizable_skills.py.
    So the skills root is three parents up from this file.
    """
    return Path(__file__).resolve().parent.parent.parent


def read_frontmatter_description(skill_md: Path) -> str:
    """Extract the `description:` value from a SKILL.md YAML frontmatter block.

    Returns an empty string if the file is missing, unreadable, or has no
    description field. Intentionally permissive — this is metadata for a
    human-facing list, not a validation target.
    """
    if not skill_md.is_file():
        return ""
    try:
        text = skill_md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    try:
        meta = frontmatter.load(frontmatter.split(text)[0])
    except ValueError:
        return ""
    description = meta.get("description", "")
    return description.rstrip("\n") if isinstance(description, str) else ""  # a block's final newline is not part of it


def load_customize(toml_path: Path) -> dict | None:
    """Return the parsed TOML, or None if unreadable."""
    try:
        return tomllib.loads(toml_path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return None


def scan_skills(
    skills_roots: list[Path],
    project_root: Path,
) -> dict:
    """Scan each skills root for customizable skills, module manifests, rules, and central config surfaces."""
    agents: list[dict] = []
    workflows: list[dict] = []
    modules: list[dict] = []
    errors: list[str] = []
    scanned_roots: list[str] = []
    seen_names: set[str] = set()
    seen_module_codes: set[str] = set()
    custom_dir = project_root / "_bmad" / "custom"

    for root in skills_roots:
        if not root.is_dir():
            errors.append(f"skills root does not exist: {root}")
            continue
        scanned_roots.append(str(root))

        for skill_dir in sorted(p for p in root.iterdir() if p.is_dir()):
            skill_name = skill_dir.name
            first_seen = skill_name not in seen_names

            bmod_toml = skill_dir / "bmod.toml"
            if first_seen and bmod_toml.is_file():
                bmod_data = load_customize(bmod_toml)
                if bmod_data is None:
                    errors.append(f"failed to parse {bmod_toml}")
                elif isinstance(bmod_data.get("bmod"), dict):
                    bmod_table = bmod_data["bmod"]
                    code = bmod_table.get("code")
                    if isinstance(code, str) and code.strip() and code not in seen_module_codes:
                        seen_module_codes.add(code)
                        raw_defaults = bmod_table.get("config_defaults")
                        raw_questions = bmod_table.get("config_questions")
                        q_keys = (
                            [
                                q["key"]
                                for q in raw_questions
                                if isinstance(q, dict) and isinstance(q.get("key"), str) and q["key"]
                            ]
                            if isinstance(raw_questions, list)
                            else []
                        )
                        modules.append(
                            {
                                "code": code,
                                "name": skill_name,
                                "manifest_path": str(bmod_toml),
                                "defaults": copy.deepcopy(raw_defaults) if isinstance(raw_defaults, dict) else {},
                                "question_keys": q_keys,
                            }
                        )

            customize_toml = skill_dir / "customize.toml"
            if not customize_toml.is_file():
                if (skill_dir / "SKILL.md").is_file() or bmod_toml.is_file():
                    seen_names.add(skill_name)
                continue

            data = load_customize(customize_toml)
            if data is None:
                errors.append(f"failed to parse {customize_toml}")
                seen_names.add(skill_name)
                continue

            # If a skill with this name was already found in an earlier
            # root, skip it — roots are scanned in the order provided, so
            # the first occurrence wins.
            if not first_seen:
                continue
            seen_names.add(skill_name)

            description = read_frontmatter_description(skill_dir / "SKILL.md")
            team_name = f"{skill_name}.toml"
            user_name = f"{skill_name}.user.toml"
            team_override = custom_dir / team_name
            user_override = custom_dir / user_name

            entry_base = {
                "name": skill_name,
                "install_path": str(skill_dir),
                "skills_root": str(root),
                "description": description,
                "has_team_override": team_name not in RESERVED_CUSTOM_FILES and team_override.is_file(),
                "has_user_override": user_name not in RESERVED_CUSTOM_FILES and user_override.is_file(),
                "team_override_path": str(team_override),
                "user_override_path": str(user_override),
            }

            # A skill may expose an agent surface, a workflow surface, or
            # both. Emit one entry per surface so the caller can group cleanly.
            surfaces_found = [k for k in SURFACE_KEYS if k in data]
            if not surfaces_found:
                errors.append(f"no [agent] or [workflow] block in {customize_toml}")
                continue
            for surface in surfaces_found:
                entry = dict(entry_base)
                entry["surface"] = surface
                if surface == "agent":
                    agents.append(entry)
                else:
                    workflows.append(entry)

    setup_config = project_root / "_bmad" / "config.toml"
    team_central = custom_dir / "config.toml"
    user_central = custom_dir / "config.user.toml"
    team_rules = custom_dir / "rules.toml"
    user_rules = custom_dir / "rules.user.toml"
    team_hooks = custom_dir / "hooks.toml"
    user_hooks = custom_dir / "hooks.user.toml"

    return {
        "project_root": str(project_root),
        "scanned_roots": scanned_roots,
        "custom_dir": str(custom_dir),
        "agents": agents,
        "workflows": workflows,
        "modules": modules,
        "central_config": {
            "setup_config_path": str(setup_config),
            "team_override_path": str(team_central),
            "user_override_path": str(user_central),
            "has_setup_config": setup_config.is_file(),
            "has_team_override": team_central.is_file(),
            "has_user_override": user_central.is_file(),
            "setup_owned_files": ["_bmad/config.toml"],
        },
        "rules": {
            "team_rules_path": str(team_rules),
            "user_rules_path": str(user_rules),
            "has_team_rules": team_rules.is_file(),
            "has_user_rules": user_rules.is_file(),
        },
        "hooks": {
            "team_hooks_path": str(team_hooks),
            "user_hooks_path": str(user_hooks),
            "has_team_hooks": team_hooks.is_file(),
            "has_user_hooks": user_hooks.is_file(),
        },
        "errors": errors,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "List customizable BMad skills installed alongside this one, "
            "grouped by surface (agent vs workflow), with override status "
            "looked up against {project-root}/_bmad/custom/."
        )
    )
    parser.add_argument(
        "--project-root",
        required=True,
        help="Absolute path to the project root (the folder containing _bmad/).",
    )
    parser.add_argument(
        "--skills-root",
        default=None,
        help=(
            "Override the primary skills directory to scan. Defaults to the directory this script's own skill lives in."
        ),
    )
    parser.add_argument(
        "--extra-root",
        action="append",
        default=[],
        metavar="PATH",
        help=(
            "Additional skills directory to include (repeatable). Useful "
            "when skills live in multiple locations on the same machine "
            "(e.g. project-local plus a user-global install)."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    project_root = Path(args.project_root).expanduser().resolve()
    if not project_root.is_dir():
        print(
            f"error: project-root does not exist or is not a directory: {project_root}",
            file=sys.stderr,
        )
        return 2

    primary = Path(args.skills_root).expanduser().resolve() if args.skills_root else default_skills_root()
    extras = [Path(p).expanduser().resolve() for p in args.extra_root]
    # Deduplicate in order of appearance.
    roots: list[Path] = []
    for root in [primary, *extras]:
        if root not in roots:
            roots.append(root)

    result = scan_skills(roots, project_root)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main(sys.argv[1:]))
