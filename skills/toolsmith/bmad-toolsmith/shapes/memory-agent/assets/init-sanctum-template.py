#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""First Breath: deterministic sanctum scaffolding.

Runs before the conversational awakening. Creates the sanctum folder and its
memory layout and writes every sanctum template in the skill's assets/.

Retries restore a missing or empty Git exclusion before filling gaps. Existing
identity files and custom ignore rules are preserved. The agent learns the
owner's name and language during First Breath and writes them to BOND.md. The
agent's own name goes into PERSONA.md when customize.toml ships one; an empty
name is left for First Breath.

The sanctum holds only what the agent learns. What the skill ships (its
capability references and scripts) stays in the skill, so an update reaches an
agent that already exists; wake.py lists the built-in capabilities from the
skill at every waking.

Usage:
    uv run {skill-root}/scripts/init-sanctum.py <project-root> <skill-path>

    project-root: the folder holding _bmad/
    skill-path:   the skill folder (SKILL.md, references/, assets/, scripts/)

Exit 0 and a report on stdout; exit 1 when the sanctum cannot be written, the skill has no identity templates, or its customize.toml does not parse; exit 2 on a usage error.
"""

import argparse
import sys
import tomllib
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.

# The skill folder's name is the skill name; this script lives in its scripts/.
SKILL_NAME = Path(__file__).resolve().parent.parent.name

# The memory layout HOW-I-REMEMBER.md describes. The agent adds folders under memory/ as kinds of subject appear.
MEMORY_DIRS = ("memory/sessions", "raw", "capabilities")

# The files wake.py needs before the sanctum counts as present.
IDENTITY_FILES = ("PERSONA.md", "CREED.md", "BOND.md", "HOW-I-REMEMBER.md", "CAPABILITIES.md")
OPTIONAL_SANCTUM_FILES = ("PULSE.md",)
SANCTUM_TEMPLATES = {
    f"{name.removesuffix('.md').lower()}-template.md": name for name in (*IDENTITY_FILES, *OPTIONAL_SANCTUM_FILES)
}


def substitute_vars(content: str, variables: dict) -> str:
    """Replace {var_name} placeholders with values from the variables dict."""
    for key, value in variables.items():
        content = content.replace(f"{{{key}}}", value)
    return content


def shipped_name(skill_path: Path) -> str:
    """The agent name customize.toml ships; empty when the agent names itself at First Breath."""
    try:
        text = (skill_path / "customize.toml").read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return ""
    agent = tomllib.loads(text).get("agent", {})
    name = agent.get("name", "") if isinstance(agent, dict) else ""
    return " ".join(name.split()) if isinstance(name, str) else ""


def _discover_sanctum_templates(assets_dir: Path) -> dict[str, Path]:
    """Map canonical sanctum filename -> template file in assets_dir, ignoring unrelated *-template.md assets."""
    found: dict[str, Path] = {}
    if not assets_dir.is_dir():
        return found
    for path in sorted(assets_dir.glob("*-template.md"), key=lambda p: p.as_posix()):
        if not path.is_file():
            continue
        output_name = SANCTUM_TEMPLATES.get(path.name.lower())
        if output_name is not None:
            found[output_name] = path
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold the sanctum before the First Breath conversation.")
    parser.add_argument("project_root", type=Path, help="the folder holding _bmad/")
    parser.add_argument("skill_path", type=Path, help="the skill folder (SKILL.md, references/, assets/, scripts/)")
    args = parser.parse_args()

    project_root = args.project_root.expanduser().resolve()
    skill_path = args.skill_path.expanduser().resolve()
    if not project_root.is_dir():
        parser.error(f"not a directory: {args.project_root}")
    if not skill_path.is_dir():
        parser.error(f"not a directory: {args.skill_path}")
    sanctum_path = project_root / "_bmad" / "memory" / SKILL_NAME
    assets_dir = skill_path / "assets"

    existed = sanctum_path.is_dir()
    # PERSONA.md is written once, so a name lost to a parse or read error would never come back.
    try:
        name = shipped_name(skill_path)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        print(f"Cannot read {skill_path / 'customize.toml'}: {error}", file=sys.stderr)
        return 1

    templates = _discover_sanctum_templates(assets_dir)
    # Validate required identity templates before creating any sanctum folders.
    missing_templates = [
        ident for ident in IDENTITY_FILES if not (sanctum_path / ident).is_file() and ident not in templates
    ]
    if missing_templates:
        print(
            f"No template for {', '.join(missing_templates)} in {assets_dir}; is the skill path right?",
            file=sys.stderr,
        )
        return 1

    # Refuse symlink or non-file collisions before writing.
    for output_name in (*templates, ".gitignore"):
        target = sanctum_path / output_name
        if target.is_symlink() or (target.exists() and not target.is_file()):
            print(f"Cannot write {target}: path is a symlink or non-file", file=sys.stderr)
            return 1

    variables = {
        "birth_date": date.today().isoformat(),
        "agent_name": name or "{awaiting First Breath}",
    }

    created = []
    try:
        for rel in MEMORY_DIRS:
            (sanctum_path / rel).mkdir(parents=True, exist_ok=True)
        ignore = sanctum_path / ".gitignore"
        if not ignore.exists() or ignore.stat().st_size == 0:
            with ignore.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write("*\n")
        for output_name, template_path in sorted(templates.items()):
            target = sanctum_path / output_name
            if target.exists():
                continue
            content = substitute_vars(template_path.read_text(encoding="utf-8-sig"), variables)
            target.write_text(content, encoding="utf-8", newline="\n")
            created.append(output_name)
    except (OSError, UnicodeDecodeError) as error:
        detail = getattr(error, "strerror", None) or str(error)
        print(f"Cannot write the sanctum at {sanctum_path}: {detail}", file=sys.stderr)
        return 1

    missing = [ident for ident in IDENTITY_FILES if not (sanctum_path / ident).is_file()]
    if missing:
        print(f"No template for {', '.join(missing)} in {assets_dir}; is the skill path right?", file=sys.stderr)
        return 1

    if existed and not created:
        print(f"Sanctum complete at {sanctum_path}; nothing to scaffold.")
        return 0

    print(f"{'Finished' if existed else 'Created'} sanctum at {sanctum_path}")
    for created_name in created:
        print(f"  Created {created_name}")
    print()
    print("Scaffolding complete. The First Breath conversation can begin.")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
