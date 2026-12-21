#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""registry: what BMad knows about in a project, so a new skill's registration can be guessed.

Scans the skills roots for bmod.toml files and reports the installed module records, their
members, the skills that are wired to BMad (a customize.toml or an _bmad/scripts call) but
registered with no module, and the manifests it could not use. Also says whether _bmad/ is set
up, which BMad version is installed, and whether the project is a skills repository.

Usage:
  registry.py --project-root <folder> [--root <skills folder> ...]

Without --root the roots are <project>/.agents/skills, <project>/.claude/skills, <project>/skills,
~/.agents/skills and ~/.claude/skills. A skill is a folder holding SKILL.md directly in a root, or
one folder down when the root groups skills by module (skills/<module>/<skill>/). Folders reached
twice through symlinks are read once.

Output, one JSON object on stdout:
  {"project_root": str,
   "roots": [{"path", "exists", "real_path"}, ...],
   "bmad": {"present": bool, "version": str|null},
   "skills_repo": bool,
   "records": [{"code", "folder", "path", "scope", "version", "update_source", "prefix",
                "skills": [...], "has_help", "has_roster", "single_skill"}, ...],
   "skills": [{"name", "path", "scope", "description"}, ...],
   "unregistered": [{"skill", "path"}, ...],
   "invalid": [{"skill", "path", "error"}, ...]}

roots lists every root scanned; real_path is the folder a symlinked root points to, or path itself.
bmad.present is whether <project>/_bmad/ exists; bmad.version is the version of the core-tools
record found in the roots. skills_repo is true when <project>/skills/ holds a skill, directly or
one folder down: the project is a skills repository, whose source is what to edit. invalid lists
each bmod.toml that does not parse or holds neither a [bmod] table with a code nor a [skill] table.
Exit 0; 2 on a usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402

RUNTIME_RE = re.compile(r"_bmad/scripts/")
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache"}


def _safe_home() -> Path | None:
    try:
        return Path.home().resolve()
    except RuntimeError:
        return None


def read_skill_md(skill_md: Path) -> tuple[str, str, str | None]:
    """Return (raw_text, description, error_or_None) from SKILL.md frontmatter."""
    try:
        text = skill_md.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        return "", "", f"unreadable SKILL.md: {exc}"
    try:
        block, _ = frontmatter.split(text)
        meta = frontmatter.load(block, typed=True)
    except ValueError as exc:
        return text, "", f"invalid SKILL.md frontmatter: {exc}"
    desc = meta.get("description", "") if isinstance(meta, dict) else ""
    return text, (desc.rstrip("\n") if isinstance(desc, str) else ""), None


def default_roots(project_root: Path) -> list[Path]:
    roots = [
        project_root / ".agents" / "skills",
        project_root / ".claude" / "skills",
        project_root / "skills",
    ]
    home = _safe_home()
    if home is not None:
        roots.extend([home / ".agents" / "skills", home / ".claude" / "skills"])
    return roots


def load_toml(path: Path) -> tuple[dict | None, str | None]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig")), None
    except OSError as error:
        return None, f"unreadable: {error.strerror or error}"
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        return None, str(error)


def skill_folders(root: Path, invalid: list[dict] | None = None) -> list[Path]:
    """Folders holding SKILL.md in root, or one level down under a folder that holds none."""
    found = []
    try:
        entries = sorted(root.iterdir(), key=lambda p: p.as_posix())
    except OSError as exc:
        if invalid is not None:
            invalid.append({"skill": root.name, "path": str(root), "error": f"unreadable: {exc.strerror or exc}"})
        return []
    for folder in entries:
        if not folder.is_dir() or folder.name in SKIP_DIRS or folder.name.startswith("."):
            continue
        if (folder / "SKILL.md").is_file():
            found.append(folder)
        else:
            try:
                children = sorted(folder.iterdir(), key=lambda p: p.as_posix())
            except OSError as exc:
                if invalid is not None:
                    invalid.append(
                        {"skill": folder.name, "path": str(folder), "error": f"unreadable: {exc.strerror or exc}"}
                    )
                continue
            found.extend(
                p
                for p in children
                if p.is_dir() and p.name not in SKIP_DIRS and not p.name.startswith(".") and (p / "SKILL.md").is_file()
            )
    return found


def common_prefix(names: list[str]) -> str:
    """The shared leading `word-` run of the member names, or an empty string."""
    clean = [n for n in names if n]
    if not clean:
        return ""
    parts = [n.split("-") for n in clean]
    shared = []
    for group in zip(*parts, strict=False):
        if len(set(group)) != 1:
            break
        shared.append(group[0])
    if len(parts) == 1:
        # One member: its name minus the last word, or the whole name when it is one word (`bmad-`).
        shared = parts[0][:-1] or parts[0]
    return "-".join(shared) + "-" if shared else ""


def scan(project_root: Path, roots: list[Path]) -> dict:
    seen: set[Path] = set()
    records: dict[str, dict] = {}
    members: dict[str, list[str]] = {}
    inventory: list[dict] = []
    active = {}
    shadowed = []
    unregistered: list[dict] = []
    invalid: list[dict] = []
    home = _safe_home()
    project_resolved = project_root.resolve()

    for root in roots:
        if not root.is_dir():
            continue
        root_resolved = root.resolve()
        root_scope = (
            "user"
            if home is not None
            and root_resolved.is_relative_to(home)
            and not root_resolved.is_relative_to(project_resolved)
            else "project"
        )
        for folder in skill_folders(root, invalid):
            try:
                real = folder.resolve()
            except (OSError, RuntimeError) as exc:
                invalid.append({"skill": folder.name, "path": str(folder), "error": f"cannot resolve: {exc}"})
                continue
            if real in seen:
                continue
            seen.add(real)
            scope = root_scope
            skill_text, desc, desc_err = read_skill_md(folder / "SKILL.md")
            if desc_err:
                invalid.append({"skill": folder.name, "path": str(folder / "SKILL.md"), "error": desc_err})
            inventory.append(
                {
                    "name": folder.name,
                    "path": str(folder),
                    "scope": scope,
                    "description": desc,
                }
            )
            if folder.name in active:
                shadowed.append({"name": folder.name, "path": str(folder), "active": active[folder.name]})
                continue
            active[folder.name] = str(folder)
            manifest = folder / "bmod.toml"
            if not manifest.is_file():
                if (folder / "customize.toml").is_file() or RUNTIME_RE.search(skill_text):
                    unregistered.append({"skill": folder.name, "path": str(folder)})
                continue
            data, error = load_toml(manifest)
            if data is None:
                invalid.append({"skill": folder.name, "path": str(manifest), "error": error})
                continue
            bmod = data.get("bmod")
            skill = data.get("skill")
            if not (isinstance(bmod, dict) and bmod.get("code")) and not isinstance(skill, dict):
                invalid.append(
                    {"skill": folder.name, "path": str(manifest), "error": "neither [bmod] with a code nor [skill]"}
                )
                continue
            if isinstance(bmod, dict) and bmod.get("code"):
                skills = bmod.get("skills") if isinstance(bmod.get("skills"), list) else []
                version = bmod.get("version")
                update_source = bmod.get("update_source")
                # Preserve first-seen precedence so lower-precedence user roots do not overwrite project records.
                if folder.name not in records:
                    records[folder.name] = {
                        "code": str(bmod["code"]),
                        "folder": folder.name,
                        "path": str(folder),
                        "scope": scope,
                        "version": None if version is None else str(version),
                        "update_source": None if update_source is None else str(update_source),
                        "skills": [str(s) for s in skills],
                        "has_help": (folder / "help" / "routing.toml").is_file()
                        or (folder / "help" / "help.md").is_file(),
                        "has_roster": (folder / "roster.toml").is_file(),
                        "single_skill": isinstance(skill, dict),
                    }
            if isinstance(skill, dict) and skill.get("bmod"):
                members.setdefault(str(skill["bmod"]), []).append(folder.name)

    out = []
    for folder, rec in sorted(records.items()):
        names = sorted(set(rec["skills"]) | set(members.get(folder, [])))
        rec["declared"] = rec["skills"]
        rec["present"] = sorted(set(members.get(folder, [])))
        rec["missing"] = sorted(set(rec["declared"]) - set(rec["present"]))
        rec["skills"] = names
        rec["prefix"] = common_prefix(names) if names else f"{rec['code']}-"
        out.append(rec)

    bmad_dir = project_root / "_bmad"
    core = next((r for r in out if r["code"] == "core-tools"), None)
    skills_dir = project_root / "skills"
    skills_repo = skills_dir.is_dir() and bool(skill_folders(skills_dir))
    return {
        "project_root": str(project_root),
        "roots": [{"path": str(r), "exists": r.is_dir(), "real_path": str(r.resolve())} for r in roots],
        "bmad": {"present": bmad_dir.is_dir(), "version": core["version"] if core else None},
        "skills_repo": skills_repo,
        "records": out,
        "active": active,
        "shadowed": shadowed,
        "skills": sorted(inventory, key=lambda s: (s["name"], s["path"])),
        "unregistered": unregistered,
        "invalid": invalid,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--project-root", type=Path, required=True, help="the folder holding _bmad/ (or that would)")
    p.add_argument("--root", type=Path, action="append", help="a skills folder to scan; repeatable")
    args = p.parse_args(argv)
    project_root = args.project_root.resolve()
    if not project_root.is_dir():
        p.error(f"not a directory: {project_root}")
    roots = args.root or default_roots(project_root)
    print(json.dumps(scan(project_root, roots), indent=2))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
