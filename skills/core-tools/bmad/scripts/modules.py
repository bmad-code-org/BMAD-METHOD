#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Official module catalog discovery and safe module removal for the BMad Agent.

Subcommands:
- `catalog`: diff bundled `assets/modules.toml` against installed modules, warn on mixed scopes,
  and emit scope-matched `npx skills add ... --skill '*'` commands.
- `remove <code> [--dry-run | --confirm]`: preview or remove a module's skills across all project
  `.<tool>/skills` folders and active global roots, prune skills CLI locks, and remove `_bmad/<code>/`
  while preserving `_bmad/custom/` and guarding against `plugin-managed` and reverse dependents.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

REQUIRED_CATALOG_FIELDS = ("code", "name", "summary", "best_for", "source", "record_folder", "docs_url", "tier")


def _load_setup():
    spec = importlib.util.spec_from_file_location("bmad_setup", Path(__file__).resolve().with_name("setup.py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_setup = _load_setup()


def default_catalog_path(skill_root: Path) -> Path:
    return skill_root / "assets" / "modules.toml"


def load_catalog(catalog_path: Path) -> list[dict[str, object]]:
    if not catalog_path.is_file():
        raise Exception(f"module catalog not found: {catalog_path}")
    try:
        data = tomllib.loads(catalog_path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise Exception(f"cannot read module catalog {catalog_path}: {error}") from error
    raw_modules = data.get("modules")
    if not isinstance(raw_modules, list):
        raise Exception(f"module catalog {catalog_path} must define a [[modules]] list")
    entries: list[dict[str, object]] = []
    seen_codes: set[str] = set()
    for index, raw in enumerate(raw_modules):
        if not isinstance(raw, dict):
            raise Exception(f"module catalog entry modules[{index}] must be a table")
        entry: dict[str, object] = {}
        for field in REQUIRED_CATALOG_FIELDS:
            value = raw.get(field)
            if not isinstance(value, str) or not value.strip():
                raise Exception(f"module catalog entry modules[{index}].{field} must be a non-empty string")
            entry[field] = value.strip()
        code = str(entry["code"])
        if code in seen_codes:
            raise Exception(f"module catalog repeats module code {code!r}")
        seen_codes.add(code)
        replaces = raw.get("replaces")
        if replaces is not None:
            if not isinstance(replaces, list) or not all(isinstance(item, str) and item.strip() for item in replaces):
                raise Exception(f"module catalog entry modules[{index}].replaces must be a list of strings")
            entry["replaces"] = [item.strip() for item in replaces]
        entries.append(entry)
    return entries


def module_install_command(source: str, *, global_install: bool = False) -> str | None:
    """Emit `npx skills add <owner>/<repo>[/<tree>] --skill '*'` matching the install scope."""
    if not source.startswith("github:"):
        return None
    spec = source.removeprefix("github:").strip("/")
    parts = spec.split("/")
    if len(parts) < 2 or any(not part for part in parts):
        return None
    return f"npx skills add {spec} --skill '*'" + (" -g" if global_install else "")


def _module_tour_highlights(bmod_file: Path) -> list[str]:
    """Read optional module-owned `[bmod] tour_highlights` strings for onboarding tours."""
    try:
        data = tomllib.loads(bmod_file.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return []
    bmod = data.get("bmod")
    if not isinstance(bmod, dict):
        return []
    raw = bmod.get("tour_highlights")
    if not isinstance(raw, list):
        return []
    return [item.strip() for item in raw if isinstance(item, str) and item.strip()]


def catalog_report(
    project_root: Path,
    skill_root: Path,
    *,
    roots: tuple[Path, ...] = (),
    catalog_path: Path | None = None,
) -> dict[str, object]:
    """Diff the bundled module catalog against installed modules with scope-matched install commands."""
    entries = load_catalog(catalog_path or default_catalog_path(skill_root))
    by_code = {str(entry["code"]): entry for entry in entries}
    installation = _setup.discover_installation(skill_root, roots)
    scopes = _setup.scope_report(installation.modules, project_root)
    global_install = scopes["default_scope"] == "global"

    installed_by_code = {mod.module: mod for mod in installation.modules}
    installed_list: list[dict[str, object]] = []
    for mod in installation.modules:
        meta = by_code.get(mod.module, {})
        highlights = _module_tour_highlights(mod.file)
        installed_list.append(
            {
                "code": mod.module,
                "name": meta.get("name", mod.module),
                "version": mod.parsed.version,
                "scope": "global" if _setup.is_global(mod.source, project_root) else "project",
                "folder": mod.folder,
                "update_source": mod.parsed.update_source,
                "skills": list(mod.skills),
                **({"summary": meta["summary"]} if "summary" in meta else {}),
                **({"docs_url": meta["docs_url"]} if "docs_url" in meta else {}),
                **({"tier": meta["tier"]} if "tier" in meta else {}),
                **({"tour_highlights": highlights} if highlights else {}),
            }
        )

    available_list: list[dict[str, object]] = []
    for entry in entries:
        code = str(entry["code"])
        if code in installed_by_code:
            continue
        source = str(entry["source"])
        available_list.append(
            {
                **entry,
                "source_repo": source.removeprefix("github:"),
                "install": module_install_command(source, global_install=global_install),
                "scope": scopes["default_scope"],
            }
        )

    return {
        "mode": "catalog",
        "scopes": scopes,
        **({"scope_warning": scopes["warning"]} if scopes["warning"] else {}),
        "installed": installed_list,
        "available": available_list,
    }


def reverse_dependents(installation, target_module, module_skill_names: set[str]) -> list[dict[str, str]]:
    """Find other installed modules or skills whose `required_skills` reference a skill being removed."""
    by_folder = {f.folder: f for f in installation.files}
    dependents: list[dict[str, str]] = []
    seen: set[tuple[str, str, str]] = set()

    for mod in installation.modules:
        if mod.module == target_module.module:
            continue
        for req in mod.parsed.required_skills:
            if req.skill in module_skill_names:
                key = (mod.module, mod.folder, req.skill)
                if key not in seen:
                    seen.add(key)
                    dependents.append({"module": mod.module, "skill": mod.folder, "requires": req.skill})

    for installed_file in installation.files:
        skill = installed_file.parsed.skill
        if skill is None:
            continue
        owner_record = installed_file.parsed.bmod
        if owner_record is None and skill.bmod is not None and skill.bmod in by_folder:
            owner_record = by_folder[skill.bmod].parsed.bmod
        owner_code = owner_record.code if owner_record is not None else None
        if owner_code == target_module.module or installed_file.folder in module_skill_names:
            continue
        for req in skill.required_skills:
            if req.skill in module_skill_names:
                key = (owner_code or "", installed_file.folder, req.skill)
                if key not in seen:
                    seen.add(key)
                    dependents.append(
                        {
                            "module": owner_code or "standalone",
                            "skill": installed_file.folder,
                            "requires": req.skill,
                        }
                    )
    return dependents


def preserved_custom_overrides(project_root: Path, module_skill_names: tuple[str, ...]) -> list[str]:
    custom = project_root / "_bmad" / "custom"
    if not custom.is_dir() or _setup.is_link(custom):
        return []
    found: list[str] = []
    for name in module_skill_names:
        for suffix in (".toml", ".user.toml"):
            filename = f"{name}{suffix}"
            if filename in _setup.RESERVED_CUSTOM_FILES:
                continue
            if _setup.present(custom / filename):
                found.append(f"_bmad/custom/{filename}")
    return sorted(dict.fromkeys(found))


def preview_lock_changes(
    project_root: Path,
    folders: tuple[Path, ...],
    targets: list[tuple[str, Path]],
) -> list[dict[str, object]]:
    """Report which skills CLI lock entries would be pruned without modifying any file."""
    target_paths = {path.resolve() for _name, path in targets}
    by_lock: dict[Path, list[str]] = {}
    for name, path in targets:
        lock_file = _setup.lock_path(project_root, path)
        by_lock.setdefault(lock_file, []).append(name)
    changes: list[dict[str, object]] = []
    for lock_file, names in by_lock.items():
        lock = _setup.read_skills_lock(lock_file)
        if lock is None:
            continue
        scope_folders = [folder for folder in folders if _setup.lock_path(project_root, folder) == lock_file]
        entries = []
        for name in dict.fromkeys(names):
            if name not in lock["skills"]:
                continue
            remaining_outside_targets = any(
                _setup.present(folder / name) and (folder / name).resolve() not in target_paths
                for folder in scope_folders
            )
            if not remaining_outside_targets:
                entries.append(name)
        if entries:
            changes.append({"file": _setup.shown_path(lock_file, project_root), "entries_removed": entries})
    return changes


def remove_module(
    project_root: Path,
    skill_root: Path,
    module_name: str,
    *,
    confirm: bool = False,
    roots: tuple[Path, ...] = (),
) -> tuple[dict[str, object], int]:
    """Preview (`confirm=False`) or execute (`confirm=True`) clean removal of an installed module."""
    installation = _setup.discover_installation(skill_root, roots)
    selected, unknown = _setup.select_module(installation, module_name, mode="remove")
    if unknown is not None:
        return unknown, 0
    assert selected is not None

    if selected.parsed.update_source.startswith("plugin:"):
        plugin = selected.parsed.update_source.removeprefix("plugin:")
        return (
            {
                "mode": "remove",
                "dry_run": not confirm,
                "status": "refused",
                "reason": "plugin-managed",
                "module": selected.module,
                "plugin": plugin,
                "instruction": (
                    f"Module `{selected.module}` ships inside the {plugin} plugin — remove or disable "
                    "the plugin through its marketplace instead of deleting these files."
                ),
            },
            1 if confirm else 0,
        )

    skill_names = tuple(dict.fromkeys((selected.folder, *selected.skills, *(selected.parsed.skills or ()))))
    skill_name_set = set(skill_names)
    folders = _setup.skill_folders(project_root, installation)
    targets = [(name, folder / name) for folder in folders for name in skill_names if _setup.present(folder / name)]

    bmad = project_root / "_bmad"
    runtime_dir: Path | None = None
    if (
        selected.module not in _setup.RESERVED_MODULE_DIRS
        and bmad.is_dir()
        and not _setup.is_link(bmad)
        and (bmad / selected.module).exists()
        and not _setup.is_link(bmad / selected.module)
    ):
        runtime_dir = bmad / selected.module

    dependents = reverse_dependents(installation, selected, skill_name_set)
    preserved_custom = preserved_custom_overrides(project_root, skill_names)
    has_global = any(_setup.is_global(path, project_root) for _name, path in targets)

    warnings: list[str] = []
    if selected.module == "core-tools" or "bmad" in skill_name_set:
        warnings.append(
            "Removing `core-tools` removes the BMad Agent (`bmad`) itself and breaks every other installed BMad module."
        )
    if dependents:
        dep_summary = ", ".join(f"{d['skill']} ({d['module']}) requires {d['requires']}" for d in dependents)
        warnings.append(f"Other installed skills require this module: {dep_summary}.")
    if has_global:
        warnings.append("Global skill paths will be deleted, affecting every project on this machine.")
    if preserved_custom:
        warnings.append(
            f"User/team overrides in _bmad/custom/ will be preserved untouched: {', '.join(preserved_custom)}."
        )

    scope = "global" if _setup.is_global(selected.source, project_root) else "project"
    if not confirm:
        locks = preview_lock_changes(project_root, folders, targets)
        return (
            {
                "mode": "remove",
                "dry_run": True,
                "status": "preview",
                "module": selected.module,
                "version": selected.parsed.version,
                "scope": scope,
                "global": has_global,
                "skill_paths": [_setup.shown_path(path, project_root) for _name, path in targets],
                "runtime_dir": _setup.shown_path(runtime_dir, project_root) if runtime_dir is not None else None,
                "locks": locks,
                "preserved_custom_files": preserved_custom,
                "reverse_dependents": dependents,
                "warnings": warnings,
            },
            0,
        )

    removed_result = _setup.remove_skill_paths(project_root, folders, targets)
    removed_runtime: str | None = None
    if runtime_dir is not None and runtime_dir.exists():
        _setup.rmtree_force(runtime_dir)
        removed_runtime = _setup.shown_path(runtime_dir, project_root)
    return (
        {
            "mode": "remove",
            "dry_run": False,
            "status": "removed",
            "module": selected.module,
            "version": selected.parsed.version,
            "scope": scope,
            "removed_skills": removed_result["removed"],
            "removed_runtime_dir": removed_runtime,
            "locks": removed_result["locks"],
            "preserved_custom_files": preserved_custom,
            "reverse_dependents": dependents,
            "warnings": warnings,
        },
        0,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Discover official BMad modules or cleanly remove an installed module."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    cat = subparsers.add_parser("catalog", help="diff official module catalog against installed modules")
    cat.add_argument("--project-root", type=Path, default=Path.cwd())
    cat.add_argument("--skill", type=Path, default=Path(__file__).resolve().parent.parent)
    cat.add_argument("--root", type=Path, action="append", default=[])
    cat.add_argument("--catalog", type=Path, default=None)

    rem = subparsers.add_parser("remove", help="preview or remove an installed module")
    rem.add_argument("module", help="module code or bmod-<code> folder")
    rem.add_argument("--project-root", type=Path, required=True)
    rem.add_argument("--skill", type=Path, default=Path(__file__).resolve().parent.parent)
    rem.add_argument("--root", type=Path, action="append", default=[])
    mode_group = rem.add_mutually_exclusive_group()
    mode_group.add_argument("--dry-run", action="store_true", help="preview paths and warnings without deleting")
    mode_group.add_argument(
        "--confirm", action="store_true", help="delete module skills, lock entries, and _bmad/<code>/"
    )

    args = parser.parse_args(argv)
    project_root = args.project_root.resolve()
    skill_root = args.skill.resolve()
    roots = tuple(root.resolve() for root in args.root)

    if args.command == "catalog":
        report = catalog_report(
            project_root,
            skill_root,
            roots=roots,
            catalog_path=args.catalog.resolve() if args.catalog else None,
        )
        _setup.print_json(report)
        return 0

    report, exit_code = remove_module(
        project_root,
        skill_root,
        args.module,
        confirm=bool(args.confirm),
        roots=roots,
    )
    _setup.print_json(report)
    return exit_code


def cli() -> int:
    try:
        return main()
    except Exception as error:
        sys.stderr.write(f"error: {error}\n")
        return 1


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(cli())
