#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Official module catalog discovery and safe module removal for the BMad Agent.

Subcommands:
- `catalog`: diff bundled `assets/modules.toml` against installed modules, warn on mixed scopes,
  and emit scope-matched installation commands.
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


def _filter_tour_highlight(
    raw_item: object,
    installed_skills: set[str],
    declared_skills: set[str],
) -> str | None:
    """Filter a single tour highlight against installed skills so partial installs never advertise absent tools."""
    if isinstance(raw_item, dict):
        text = raw_item.get("text")
        if not isinstance(text, str) or not text.strip():
            return None
        req = raw_item.get("skills")
        if isinstance(req, list):
            req_names = [s.strip() for s in req if isinstance(s, str) and s.strip()]
            if req_names and not any(name in installed_skills for name in req_names):
                return None
        return text.strip()
    if not isinstance(raw_item, str) or not raw_item.strip():
        return None
    item = raw_item.strip()
    sep = " — " if " — " in item else (" - " if " - " in item else None)
    if sep is None:
        return item
    head, desc = item.split(sep, 1)
    tokens = [part.strip() for part in head.split("/") if part.strip()]
    if not tokens:
        return item
    if all(token in declared_skills or token.startswith("bmad-") for token in tokens):
        kept = [token for token in tokens if token in installed_skills]
        if not kept:
            return None
        if len(kept) == len(tokens):
            return item
        return f"{' / '.join(kept)}{sep}{desc}"
    return item


def _module_tour_highlights(
    bmod_file: Path,
    *,
    installed_skills: tuple[str, ...] = (),
    declared_skills: tuple[str, ...] = (),
) -> list[str]:
    """Read optional module-owned `[bmod] tour_highlights` filtered to actually installed skills."""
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
    installed_set = set(installed_skills)
    declared_set = set(declared_skills) | installed_set
    highlights: list[str] = []
    for item in raw:
        filtered = _filter_tour_highlight(item, installed_set, declared_set)
        if filtered:
            highlights.append(filtered)
    return highlights


def catalog_report(
    project_root: Path,
    skill_root: Path,
    *,
    roots: tuple[Path, ...] = (),
    catalog_path: Path | None = None,
    extra_project_roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    """Diff the bundled module catalog against installed modules with scope-matched install commands."""
    entries = load_catalog(catalog_path or default_catalog_path(skill_root))
    by_code = {str(entry["code"]): entry for entry in entries}
    installation = _setup.discover_installation(skill_root, roots)
    scopes = _setup.scope_report(installation.modules, project_root, extra_project_roots=extra_project_roots)
    global_install = scopes["default_scope"] == "global"

    installed_by_code = {mod.module: mod for mod in installation.modules}
    installed_list: list[dict[str, object]] = []
    for mod in installation.modules:
        meta = by_code.get(mod.module, {})
        highlights = _module_tour_highlights(
            mod.file,
            installed_skills=mod.skills,
            declared_skills=(*mod.skills, *mod.absent_skills, *(mod.parsed.skills or ())),
        )
        installed_list.append(
            {
                "code": mod.module,
                "name": meta.get("name", mod.module),
                "version": mod.parsed.version,
                "scope": (
                    "global"
                    if _setup.is_global(mod.source, project_root, extra_project_roots=extra_project_roots)
                    else "project"
                ),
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
                "install": (
                    f"npx bmad-method install -m {code}"
                    if not global_install and catalog_path is None and source.startswith("github:")
                    else module_install_command(source, global_install=global_install)
                ),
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


def _bmod_plugin_source(bmod_file: Path) -> str | None:
    """Return the plugin name if `bmod_file` declares a `plugin:` update source or skill source."""
    if not bmod_file.is_file():
        return None
    try:
        data = tomllib.loads(bmod_file.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return None
    bmod = data.get("bmod")
    if isinstance(bmod, dict):
        src = bmod.get("update_source")
        if isinstance(src, str) and src.startswith("plugin:"):
            return src.removeprefix("plugin:")
    skill = data.get("skill")
    if isinstance(skill, dict):
        src = skill.get("source")
        if isinstance(src, str) and src.startswith("plugin:"):
            return src.removeprefix("plugin:")
    return None


def _target_plugin_source(folder: Path, skill_name: str, record_folder: str) -> str | None:
    """Detect whether a skill copy in `folder` belongs to a plugin-managed installation."""
    own_plugin = _bmod_plugin_source(folder / skill_name / "bmod.toml")
    if own_plugin is not None:
        return own_plugin
    if skill_name != record_folder:
        return _bmod_plugin_source(folder / record_folder / "bmod.toml")
    return None


def _merge_lock_reports(reports: list[list[dict[str, object]]]) -> list[dict[str, object]]:
    merged: dict[str, list[str]] = {}
    for report in reports:
        for entry in report:
            file_key = str(entry["file"])
            names = merged.setdefault(file_key, [])
            for name in entry.get("entries_removed", []):
                if isinstance(name, str) and name not in names:
                    names.append(name)
    return [{"file": file_key, "entries_removed": names} for file_key, names in merged.items() if names]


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
    folders = _setup.skill_folders(project_root, installation)

    targets: list[tuple[str, Path]] = []
    skipped_plugin: list[tuple[str, Path, str]] = []
    for folder in folders:
        for name in skill_names:
            candidate = folder / name
            if not _setup.present(candidate):
                continue
            plugin = _target_plugin_source(folder, name, selected.folder)
            if plugin is not None:
                skipped_plugin.append((name, candidate, plugin))
            else:
                targets.append((name, candidate))

    if skipped_plugin and not targets:
        plugin = skipped_plugin[0][2]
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

    bmad = project_root / "_bmad"
    runtime_dir: Path | None = None
    if (
        not skipped_plugin
        and selected.module not in _setup.RESERVED_MODULE_DIRS
        and bmad.is_dir()
        and not _setup.is_link(bmad)
        and (bmad / selected.module).exists()
        and not _setup.is_link(bmad / selected.module)
    ):
        runtime_dir = bmad / selected.module

    surviving_plugin_skills = {name for name, _path, _plugin in skipped_plugin}
    removed_skill_names = {name for name, _path in targets} - surviving_plugin_skills
    dependents = reverse_dependents(installation, selected, removed_skill_names)
    preserved_custom = preserved_custom_overrides(project_root, skill_names)
    skipped_plugin_paths = [_setup.shown_path(path, project_root) for _name, path, _plugin in skipped_plugin]
    has_global = any(_setup.is_global(path, project_root) for _name, path in targets)

    warnings: list[str] = []
    if selected.module == "core-tools" or "bmad" in removed_skill_names:
        warnings.append(
            "Removing `core-tools` removes the BMad Agent (`bmad`) itself and breaks every other installed BMad module."
        )
    if skipped_plugin:
        plugins = ", ".join(dict.fromkeys(plugin for _name, _path, plugin in skipped_plugin))
        warnings.append(
            f"Plugin-managed copy/copies ({plugins}) will not be deleted and _bmad/{selected.module}/ is kept; "
            f"remove the plugin through its marketplace instead: {', '.join(skipped_plugin_paths)}."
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
                **({"skipped_plugin_copies": skipped_plugin_paths} if skipped_plugin_paths else {}),
                "runtime_dir": _setup.shown_path(runtime_dir, project_root) if runtime_dir is not None else None,
                "locks": locks,
                "preserved_custom_files": preserved_custom,
                "reverse_dependents": dependents,
                "warnings": warnings,
            },
            0,
        )

    # Validate every affected skills lock before deleting anything so a corrupt lock stops first.
    seen_locks: set[Path] = set()
    for _name, path in targets:
        lock_file = _setup.lock_path(project_root, path)
        if lock_file not in seen_locks:
            seen_locks.add(lock_file)
            _setup.read_skills_lock(lock_file)

    # Delete member skills and the runtime directory before the bmod.toml record so any failure stays retryable.
    member_targets = [(name, path) for name, path in targets if name != selected.folder]
    record_targets = [(name, path) for name, path in targets if name == selected.folder]

    removed_skills: list[str] = []
    lock_reports: list[list[dict[str, object]]] = []
    if member_targets:
        member_res = _setup.remove_skill_paths(project_root, folders, member_targets)
        removed_skills.extend(member_res["removed"])
        lock_reports.append(member_res["locks"])

    removed_runtime: str | None = None
    if runtime_dir is not None and runtime_dir.exists():
        _setup.rmtree_force(runtime_dir)
        removed_runtime = _setup.shown_path(runtime_dir, project_root)

    if record_targets:
        record_res = _setup.remove_skill_paths(project_root, folders, record_targets)
        removed_skills.extend(record_res["removed"])
        lock_reports.append(record_res["locks"])

    return (
        {
            "mode": "remove",
            "dry_run": False,
            "status": "removed",
            "module": selected.module,
            "version": selected.parsed.version,
            "scope": scope,
            "removed_skills": removed_skills,
            **({"skipped_plugin_copies": skipped_plugin_paths} if skipped_plugin_paths else {}),
            "removed_runtime_dir": removed_runtime,
            "locks": _merge_lock_reports(lock_reports),
            "preserved_custom_files": preserved_custom,
            "reverse_dependents": dependents,
            "warnings": warnings,
        },
        0,
    )


def _default_catalog_roots() -> tuple[Path, tuple[Path, ...]]:
    wt_root = _setup.find_worktree_root()
    bmad_root = _setup.find_project_root()
    if wt_root is not None:
        scope_root = _setup.find_local_bmad_root(stop_at=wt_root) or wt_root
        extra = (bmad_root,) if (bmad_root is not None and bmad_root != scope_root) else ()
        return scope_root, extra
    return bmad_root or _setup.find_project_root(fallback_to_git=True) or Path.cwd().resolve(), ()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Discover official BMad modules or cleanly remove an installed module."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    cat = subparsers.add_parser("catalog", help="diff official module catalog against installed modules")
    cat.add_argument("--project-root", type=Path, default=None)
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
    if args.project_root is not None:
        project_root, extra_project_roots = args.project_root.resolve(), ()
    else:
        project_root, extra_project_roots = _default_catalog_roots()
    skill_root = args.skill.resolve()
    roots = tuple(root.resolve() for root in args.root)

    if args.command == "catalog":
        report = catalog_report(
            project_root,
            skill_root,
            roots=roots,
            catalog_path=args.catalog.resolve() if args.catalog else None,
            extra_project_roots=extra_project_roots,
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
