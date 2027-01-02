#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Set up or report on the project BMad runtime from the installed bmod.toml files."""

from __future__ import annotations

import argparse
import ast
import concurrent.futures
import contextlib
import copy
import datetime
import json
import os
import re
import shutil
import stat
import sys
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import NamedTuple

# ruff: noqa: E402

sys.dont_write_bytecode = True

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from bmod_utils import (  # noqa: E402
    MANIFEST_NAME as MANIFEST_NAME,
)
from bmod_utils import (
    MODULE_NAME as MODULE_NAME,
)
from bmod_utils import (
    OPTIONAL_QUESTION_KEYS as OPTIONAL_QUESTION_KEYS,
)
from bmod_utils import (
    QUESTION_KEYS as QUESTION_KEYS,
)
from bmod_utils import (
    QUESTION_SCOPES as QUESTION_SCOPES,
)
from bmod_utils import (
    RESERVED_MODULE_DIRS as RESERVED_MODULE_DIRS,
)
from bmod_utils import (
    SEMVER as SEMVER,
)
from bmod_utils import (
    SKILL_NAME as SKILL_NAME,
)
from bmod_utils import (
    UPDATE_SOURCE_PREFIXES as UPDATE_SOURCE_PREFIXES,
)
from bmod_utils import (
    ConfigDefault as ConfigDefault,
)
from bmod_utils import (
    ConfigQuestion as ConfigQuestion,
)
from bmod_utils import (
    KnowledgeEntry as KnowledgeEntry,
)
from bmod_utils import (
    ParsedBmod as ParsedBmod,
)
from bmod_utils import (
    ParsedFile as ParsedFile,
)
from bmod_utils import (
    ParsedSkill as ParsedSkill,
)
from bmod_utils import (
    Requirement as Requirement,
)
from bmod_utils import (
    compare_prerelease as compare_prerelease,
)
from bmod_utils import (
    compare_semver as compare_semver,
)
from bmod_utils import (
    conflicting_question_key as conflicting_question_key,
)
from bmod_utils import (
    install_command as install_command,
)
from bmod_utils import (
    locate_skills as locate_skills,
)
from bmod_utils import (
    names_a_module_record as names_a_module_record,
)
from bmod_utils import (
    optional_string as optional_string,
)
from bmod_utils import (
    parse_bmod_file as parse_bmod_file,
)
from bmod_utils import (
    parse_bmod_table as parse_bmod_table,
)
from bmod_utils import (
    parse_defaults as parse_defaults,
)
from bmod_utils import (
    parse_knowledge as parse_knowledge,
)
from bmod_utils import (
    parse_orderable_semver as parse_orderable_semver,
)
from bmod_utils import (
    parse_path as parse_path,
)
from bmod_utils import (
    parse_questions as parse_questions,
)
from bmod_utils import (
    parse_requirements as parse_requirements,
)
from bmod_utils import (
    parse_scripts as parse_scripts,
)
from bmod_utils import (
    parse_skill_names as parse_skill_names,
)
from bmod_utils import (
    parse_skill_table as parse_skill_table,
)
from bmod_utils import (
    parse_toml as parse_toml,
)
from bmod_utils import (
    read_bmod_file as read_bmod_file,
)
from bmod_utils import (
    read_guidance as read_guidance,
)
from bmod_utils import (
    read_module_metadata as read_module_metadata,
)
from bmod_utils import (
    required_string as required_string,
)
from bmod_utils import (
    requirement_check as requirement_check,
)
from bmod_utils import (
    requirement_state as requirement_state,
)
from bmod_utils import (
    safe_skill_relative as safe_skill_relative,
)
from bmod_utils import (
    skill_module_version as skill_module_version,
)
from bmod_utils import (
    skill_path as skill_path,
)
from bmod_utils import (
    unique_folders as unique_folders,
)
from bmod_utils import (
    validate_source as validate_source,
)
from config_utils import (
    _KEYED_MERGE_FIELDS,
    _STRING_LIST_CUSTOM_KEYS,
    ConfigError,
    _anchor_layer_paths,
    config_lock,
    drop_inherited_selection,
    find_git_repo_root,
    find_linked_workspace_root,
    find_local_bmad_root,
    find_outer_workspace_root,
    find_project_root,
    find_worktree_boundary,
    find_worktree_root,
    load_cross_boundary_toml,
    project_language_report,
    require_private_config,
    resolve_output_folder,
    staging_path,
    workflow_list_errors,
    workspace_link_diagnostics,
    worktree_fallback_custom_file_path,
    worktree_fallback_user_config_candidate,
    worktree_fallback_user_config_path,
)
from config_utils import (  # noqa: E402
    RESERVED_CUSTOM_FILES as RESERVED_CUSTOM_FILES,
)

SHARED_SCRIPTS = frozenset(
    {
        "bmod_utils.py",
        "config_utils.py",
        "detect_env.py",
        "frontmatter.py",
        "knowledge.py",
        "list_templates.py",
        "render_skill.py",
        "resolve_config.py",
        "resolve_customization.py",
        "roster.py",
        "setup_check.py",
    }
)
RETIRED_NAME = "retired.toml"
TEAM_CONFIG = "_bmad/config.toml"
USER_CONFIG = "_bmad/custom/config.user.toml"
CUSTOM_GITIGNORE = "*.user.toml\n"
# Rendered skills are regenerated on demand, so only this ignore file is committed, and a fresh clone
# that renders before running setup still has a clean tree.
RENDER_GITIGNORE = "*\n!.gitignore\n"
WINDOWS = sys.platform == "win32"
GITIGNORE_COVERS_USER_CONFIG = frozenset({"*.user.toml", "config.user.toml", "*.toml", "*"})
SOURCE_READ_LIMIT = 1024 * 1024
PARALLEL_UPDATE_TIMEOUT = 3.0
_MISSING = object()


class Rename(NamedTuple):
    old: str
    new: str


class ParsedRetired(NamedTuple):
    renamed: tuple[Rename, ...] = ()
    removed: tuple[str, ...] = ()


class InstalledFile(NamedTuple):
    folder: str
    source: Path
    file: Path
    parsed: ParsedFile


class InstalledModule(NamedTuple):
    module: str
    folder: str
    source: Path
    file: Path
    parsed: ParsedBmod
    skills: tuple[str, ...]
    absent_skills: tuple[str, ...]
    members: tuple[InstalledFile, ...]
    questions: tuple[ConfigQuestion, ...]
    retired: ParsedRetired = ParsedRetired()
    defaults: tuple[ConfigDefault, ...] = ()


class Retired(NamedTuple):
    name: str
    module: str
    renamed_to: str | None
    update_source: str
    record_folder: Path


class Retirement(NamedTuple):
    in_use: tuple[dict[str, object], ...]
    renames: tuple[tuple[str, str], ...]
    unmoved: tuple[tuple[str, str], ...]
    unused: tuple[tuple[str, str], ...]
    install_offers: tuple[dict[str, object], ...]


class Installation(NamedTuple):
    files: tuple[InstalledFile, ...]
    modules: tuple[InstalledModule, ...]
    missing_records: tuple[dict[str, object], ...]
    problems: tuple[dict[str, object], ...]
    roots: tuple[Path, ...] = ()
    folders: dict[str, Path] = {}
    duplicates: tuple[dict[str, object], ...] = ()


class PlainTree(NamedTuple):
    directories: tuple[PurePosixPath, ...]
    files: tuple[tuple[PurePosixPath, bytes], ...]


def _resolve_cli_project_root(args: argparse.Namespace, parser: argparse.ArgumentParser) -> Path:
    """Resolve explicit `--project-root`, else auto-discover read-only or local `_bmad/` without mutating main."""
    if args.project_root is not None:
        return args.project_root.resolve()
    is_read_only = bool(args.status or args.list_config_questions or args.source_record is not None)
    if is_read_only:
        return find_project_root() or Path.cwd().resolve()
    wt_boundary = find_worktree_boundary()
    boundary = wt_boundary or find_git_repo_root()
    local = find_local_bmad_root(stop_at=boundary)
    if local is not None:
        return local
    discovered = find_project_root()
    if discovered is not None:
        linked_ws = find_linked_workspace_root()
        if linked_ws is not None and discovered == linked_ws:
            via = "outside the current repository (via bmad.workspace)"
        elif wt_boundary is not None:
            via = "via linked git worktree"
        else:
            via = "outside the current repository"
        raise RuntimeError(
            f"found _bmad/ at {discovered} {via}; "
            f"pass --project-root {discovered} to modify it explicitly, or --project-root {Path.cwd().resolve()} to set up locally"
        )
    parser.error("--project-root is required when no _bmad/ exists at or above the working directory")
    raise AssertionError("unreachable")


def _default_status_extra_roots(project_root: Path, *, explicit_project_root: bool) -> tuple[Path, ...]:
    if explicit_project_root:
        return ()
    wt_root = find_worktree_root()
    if wt_root is not None and wt_root != project_root:
        return (wt_root,)
    return ()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Set up and repair {project-root}/_bmad, or report on the installed BMad modules."
    )
    parser.add_argument("--project-root", type=Path, default=None)
    parser.add_argument("--skill", type=Path, required=True)
    parser.add_argument("--module", help="limit the run to one module, by code or by bmod-<code>")
    parser.add_argument(
        "--root",
        type=Path,
        action="append",
        default=[],
        help="an active skills folder, repeated; the first holding a skill wins",
    )
    parser.add_argument("--module-answers", type=Path)
    parser.add_argument(
        "--list-config-questions",
        action="store_true",
        help="print unanswered installed-module questions as JSON",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="report on the installation without changing files",
    )
    parser.add_argument(
        "--remove-retired",
        nargs="+",
        metavar="SKILL",
        help="delete these renamed or removed skills from the project's skills folders",
    )
    parser.add_argument(
        "--remove-copies",
        nargs="+",
        metavar="PATH",
        help="delete these copies of duplicated skills, as duplicate_skills lists them",
    )
    parser.add_argument(
        "--source-record",
        nargs=2,
        metavar=("SOURCE", "FOLDER"),
        help="print the version and pre-install message of the module record FOLDER at SOURCE",
    )
    args = parser.parse_args(argv)
    project_root = _resolve_cli_project_root(args, parser)
    skill_root = args.skill.resolve()
    roots = tuple(root.resolve() for root in args.root)
    if args.source_record is not None:
        if (
            args.status
            or args.list_config_questions
            or args.module_answers is not None
            or args.remove_retired is not None
            or args.remove_copies is not None
        ):
            parser.error("--source-record cannot be combined with other modes")
        # setup.md adds --module to every call when the user names a module; it does not apply here.
        print_json(source_record_report(project_root, *args.source_record))
        return 0
    if args.remove_retired is not None or args.remove_copies is not None:
        if (
            args.status
            or args.list_config_questions
            or args.module_answers is not None
            or (args.remove_retired is not None and args.remove_copies is not None)
        ):
            parser.error("--remove-retired and --remove-copies cannot be combined with other modes")
        if args.remove_copies is not None:
            print_json(remove_copies(project_root, skill_root, args.remove_copies, roots=roots))
        else:
            print_json(remove_retired(project_root, skill_root, args.remove_retired, module=args.module, roots=roots))
        return 0
    if args.status:
        if args.list_config_questions or args.module_answers is not None:
            parser.error("--status cannot be combined with questions or answers")
        extra_project_roots = _default_status_extra_roots(
            project_root,
            explicit_project_root=(args.project_root is not None),
        )
        print_json(
            status_report(
                project_root,
                skill_root,
                module=args.module,
                roots=roots,
                extra_project_roots=extra_project_roots,
            )
        )
        return 0
    if args.list_config_questions:
        if args.module_answers is not None:
            parser.error("--list-config-questions cannot be combined with answer files")
        listing = list_config_questions(project_root, skill_root, module=args.module, roots=roots)
        print_json(listing)
        return 0
    report = setup(
        project_root,
        skill_root,
        module=args.module,
        roots=roots,
        module_answers=(load_module_answers(args.module_answers) if args.module_answers is not None else None),
        module_answers_source=args.module_answers,
    )
    print_json(report)
    return 0


def print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, default=str))


def setup(
    project_root: Path,
    skill_root: Path,
    *,
    module: str | None = None,
    module_answers: dict[tuple[str, str], str] | None = None,
    module_answers_source: Path | None = None,
    roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    """Coordinate setup with personal settings writers from the first read through publication."""
    with config_lock(user_config_path(project_root), worktree_fallback_user_config_candidate(project_root)):
        return _setup_locked(project_root, skill_root, module, module_answers, module_answers_source, roots)


def _setup_locked(
    project_root: Path,
    skill_root: Path,
    module: str | None,
    module_answers: dict[tuple[str, str], str] | None,
    module_answers_source: Path | None,
    roots: tuple[Path, ...],
) -> dict[str, object]:
    bmad = project_root / "_bmad"
    reject_unusable_bmad(project_root)
    scripts_src, config_src = payload(skill_root)
    installation = discover_installation(skill_root, roots)
    selected, unknown = select_module(installation, module, mode="setup")
    if unknown is not None:
        return unknown
    scoped = installation.modules if selected is None else (selected,)

    existing_text, merged, base_text = team_config_plan(project_root, config_src)
    user_existing_text, user_existing = existing_user_config(project_root)
    local_user_present = present(user_config_path(project_root))
    user_effective = user_existing if local_user_present else effective_user_config(project_root)
    missing_defaults = find_missing_defaults(scoped, merged, project_root)
    pending = find_pending_questions(scoped, merged, user_effective, project_root)
    has_user_answers = any(q.scope == "user" for q in pending)
    if local_user_present:
        user_base_text = user_existing_text
        user_merged = copy.deepcopy(user_existing)
    elif has_user_answers:
        user_base_text, seed_data = load_seed_user_config(project_root)
        user_merged = copy.deepcopy(seed_data)
    else:
        user_base_text = None
        user_merged = {}

    answers = validate_module_answers(
        module_answers,
        pending,
        source=module_answers_source,
        already_saved=stored_module_answers(scoped, merged, user_effective),
    )
    team_added: list[tuple[tuple[str, ...], object]] = []
    user_added: list[tuple[tuple[str, ...], str]] = []
    for default in missing_defaults:
        path = ("modules", default.module, *default.key.split("."))
        set_missing_value(merged, path, default.value, project_root / "_bmad" / "config.toml")
        team_added.append((path, default.value))
    for question in pending:
        path = ("modules", question.module, *question.key.split("."))
        value = answers[(question.module, question.key)]
        if question.scope == "user":
            set_missing_value(user_merged, path, value, user_config_path(project_root))
            user_added.append((path, value))
        else:
            set_missing_value(merged, path, value, project_root / "_bmad" / "config.toml")
            team_added.append((path, value))
    config_text = text_with_answers(base_text, team_added, merged) if team_added else base_text
    user_text = text_with_answers(user_base_text, user_added, user_merged) if user_added else None
    if user_added:
        reject_unwritable_user_config(project_root)
        core = user_merged.get("core")
        if isinstance(core, dict) and "working_preferences" in core:
            fallback = worktree_fallback_user_config_path(project_root)
            if fallback is not None:
                require_private_config(fallback)
            require_private_config(
                user_config_path(project_root), installing_ignore=custom_gitignore_state(project_root) == "missing"
            )

    retired = retired_skills(scoped, installation.modules)
    retirement = retirement_report(project_root, skill_root, installation, retired)

    module_trees: dict[str, PlainTree] = {}
    for installed in scoped:
        reject_unusable_module_root(bmad / installed.module)
        module_trees[installed.module] = declared_scripts_tree(read_module_scripts(installed))

    created = not bmad.exists()
    done = {"missing": "created", "stale": "repaired", "current": "current"}
    shared_state = done[tree_state(bmad / "scripts", shared_scripts_tree(scripts_src))]
    module_states = {code: done[tree_state(bmad / code / "scripts", tree)] for code, tree in module_trees.items()}
    config_state = team_config_state(project_root, existing_text, config_text)
    gitignore_state = custom_gitignore_state(project_root)
    custom = bmad / "custom"
    changed = (
        created
        or shared_state != "current"
        or config_state != "current"
        or bool(user_added)
        or gitignore_state == "missing"
        or render_gitignore_missing(project_root)
        or not present(custom)
        or any(state != "current" for state in module_states.values())
        or bool(retirement.renames)
    )
    if changed:
        materialize_bmad(
            project_root,
            scripts_src,
            config_text,
            module_trees,
            user_config_text=user_text,
            custom_renames=retirement.renames,
        )
    output, is_fallback_output = _output_folder_details(config_text, project_root)
    if not is_fallback_output:
        if not present(output):
            changed = True
        ensure_dir(output)

    unmet = unmet_requirements(installation, project_root, module=None if selected is None else selected.module)
    recommended = unmet_recommendations(
        installation, project_root, module=None if selected is None else selected.module
    )
    fallback_path = None if (user_added or local_user_present) else worktree_fallback_user_config_path(project_root)
    user_source_file = shown_path(fallback_path, project_root) if fallback_path is not None else USER_CONFIG
    remaining_user = user_merged if (user_added or local_user_present) else user_effective
    remaining = find_pending_questions(installation.modules, merged, remaining_user, project_root)
    remaining_defaults = find_missing_defaults(installation.modules, merged, project_root)
    next_command = next_step(
        installation.missing_records, unmet, setup_owed=bool(remaining) or bool(remaining_defaults)
    )
    added_modules = {question.module for question in pending} | {default.module for default in missing_defaults}
    problems = [*installation.problems, *custom_gitignore_problems(gitignore_state)]
    scoped_skills = None if selected is None else {selected.folder, *selected.skills}
    incompatible = incompatible_customizations(
        project_root,
        installation,
        scoped_skills=scoped_skills,
        retired_names={entry.name for entry in retired},
    )
    try:
        languages = project_language_report(project_root)
    except ConfigError as error:
        languages = {"error": str(error)}
    return {
        "mode": "setup",
        "languages": languages,
        "status": "created" if created else "repaired" if changed else "current",
        "changed": changed,
        "module": None if selected is None else selected.module,
        "bmad": bmad_report(installation, skill_root),
        "shared_scripts": shared_state,
        "config": config_state,
        "custom_gitignore": "created" if gitignore_state == "missing" else gitignore_state,
        "modules": [
            {
                **module_summary(installed, project_root),
                "scripts": module_states[installed.module],
                "first_setup": (
                    created or module_states[installed.module] == "created" or installed.module in added_modules
                ),
                **message_json("post_install_message", installed.parsed.post_install_message),
            }
            for installed in scoped
        ],
        "answers_added": [
            {
                "module": question.module,
                "key": question.key,
                "scope": question.scope,
                "file": scope_file(question.scope),
            }
            for question in pending
        ],
        "defaults_added": [
            {
                "module": default.module,
                "key": default.key,
                "scope": "team",
                "file": TEAM_CONFIG,
            }
            for default in missing_defaults
        ],
        "answers": current_answers(
            scoped,
            merged,
            remaining_user,
            project_root=project_root,
            include_core=selected is None,
            user_file=user_source_file,
        ),
        "pending_questions": [question_json(question) for question in remaining],
        "unmet_requirements": unmet,
        "unmet_recommendations": recommended,
        "missing_module_records": list(installation.missing_records),
        "duplicate_skills": duplicates_json(installation.duplicates, project_root),
        "problems": problems,
        **retirement_json(retirement),
        "custom_incompatible": incompatible,
        "current": (
            next_command is None
            and not unmet
            and not problems
            and not incompatible
            and not installation.missing_records
        ),
        "next": next_command,
    }


def payload(skill_root: Path) -> tuple[Path, Path]:
    scripts_src = skill_root / "scripts"
    assets_src = skill_root / "assets"
    config_src = assets_src / "config.template.toml"
    resolve_config = scripts_src / "resolve_config.py"
    for kind, target in (
        ("directory", scripts_src),
        ("directory", assets_src),
        ("file", resolve_config),
        ("file", config_src),
    ):
        try:
            st = target.stat()
        except FileNotFoundError as error:
            raise Exception(f"missing {kind}: {target}") from error
        except OSError as error:
            raise Exception(f"cannot read {kind} {target}: {error}") from error
        matches = stat.S_ISDIR(st.st_mode) if kind == "directory" else stat.S_ISREG(st.st_mode)
        if not matches:
            raise Exception(f"missing {kind}: {target}")
    return (scripts_src, config_src)


def _merge_outer_dicts(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge_outer_dicts(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _outer_workspace_layers(project_root: Path) -> tuple[Path | None, dict, dict]:
    """Read-only outer workspace team and user config layers inherited by `project_root`, if any."""
    try:
        outer_root = find_outer_workspace_root(project_root)
    except ConfigError:
        return None, {}, {}
    if outer_root is None:
        return None, {}, {}
    outer_team: dict = {}
    for cfg_path in (outer_root / "_bmad" / "config.toml", outer_root / "_bmad" / "custom" / "config.toml"):
        try:
            data = load_cross_boundary_toml(cfg_path)
        except Exception:
            data = {}
        if isinstance(data, dict) and data:
            outer_team = _merge_outer_dicts(outer_team, data)
    outer_user: dict = {}
    user_candidate = user_config_path(outer_root)
    if not present(user_candidate):
        user_candidate = worktree_fallback_user_config_path(outer_root) or user_candidate
    try:
        user_data = load_cross_boundary_toml(user_candidate)
    except Exception:
        user_data = {}
    if isinstance(user_data, dict):
        outer_user = user_data
    return outer_root, outer_team, outer_user


def team_config_plan(project_root: Path, config_src: Path) -> tuple[str | None, dict, str]:
    """The team file's text, its values with the template's new keys filled in, and the text setup would write."""
    template_text = fill_team_config(config_src.read_text(encoding="utf-8"), project_root)
    template = parse_toml(template_text, config_src)
    existing_text, existing = existing_team_config(project_root)
    outer_root, outer_team, _outer_user = _outer_workspace_layers(project_root)
    if (
        outer_root is not None
        and lookup(outer_team, ("core", "output_folder")) is not _MISSING
        and lookup(existing, ("core", "output_folder")) is _MISSING
        and isinstance(template.get("core"), dict)
    ):
        # Preserve workspace-inherited output_folder instead of stamping a repo default over it.
        template["core"].pop("output_folder", None)
    merged = fill_keep(template, existing)
    if not isinstance(merged, dict):
        raise Exception(f"invalid team config: {project_root / '_bmad' / 'config.toml'}")
    if existing_text is None:
        base_text = render_toml(merged)
    elif merged == existing:
        base_text = existing_text
    else:
        # The template gained keys: add them to the file's own text, so its comments and layout survive.
        base_text = text_with_answers(existing_text, missing_scalars(merged, existing), merged)
    return existing_text, merged, base_text


def missing_scalars(merged: dict, existing: dict, prefix: tuple[str, ...] = ()) -> list[tuple[tuple[str, ...], object]]:
    """Each leaf of `merged` that `existing` lacks, as (path, value), in the template's order."""
    out: list[tuple[tuple[str, ...], object]] = []
    for key, value in merged.items():
        path = (*prefix, str(key))
        if isinstance(value, dict):
            inner = existing.get(key) if isinstance(existing, dict) else None
            out.extend(missing_scalars(value, inner if isinstance(inner, dict) else {}, path))
        elif not isinstance(existing, dict) or key not in existing:
            out.append((path, value))
    return out


def is_junction(path: Path) -> bool:
    """A Windows directory junction, which is_symlink() does not report."""
    if hasattr(os.path, "isjunction"):
        return os.path.isjunction(path)
    if sys.platform != "win32":
        return False
    try:
        return os.lstat(path).st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    except OSError:
        return False


def is_link(path: Path) -> bool:
    return path.is_symlink() or is_junction(path)


def _link_target(path: Path) -> Path:
    try:
        raw = os.readlink(path)
    except OSError:
        return path.resolve()
    raw_str = os.fspath(raw)
    if sys.platform == "win32" and raw_str.startswith("\\\\?\\") and not raw_str.startswith("\\\\?\\UNC\\"):
        raw_str = raw_str[4:]
    return Path(raw_str)


def unlink_force(path: Path) -> None:
    try:
        path.unlink()
    except PermissionError:
        # Only Windows refuses to delete a read-only file; elsewhere the mode does not matter.
        if sys.platform != "win32" or is_link(path):
            raise
        os.chmod(path, stat.S_IWRITE)
        path.unlink()


def rmtree_force(path: Path, *, ignore_errors: bool = False) -> None:
    """Remove a tree, clearing read-only bits inside it; a link is removed, never followed or chmodded."""
    root = os.fspath(path)

    def retry_writable(func, failed, exc) -> None:
        if func not in (os.unlink, os.rmdir):
            raise exc if isinstance(exc, BaseException) else exc[1]
        failed = os.fspath(failed)
        # chmod follows links, so a link is skipped: its target lies outside the tree.
        for entry in (failed,) if failed == root else (os.path.dirname(failed), failed):
            if is_link(Path(entry)):
                continue
            try:
                os.chmod(entry, os.lstat(entry).st_mode | stat.S_IRWXU)
            except OSError:
                pass
        func(failed)

    try:
        if is_link(path):
            unlink_force(path)
        elif sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=retry_writable)
        else:
            shutil.rmtree(path, onerror=retry_writable)
    except OSError:
        if not ignore_errors:
            raise


def team_config_state(project_root: Path, existing_text: str | None, config_text: str) -> str:
    if existing_text is None:
        return "created"
    path = project_root / "_bmad" / "config.toml"
    if is_link(path) or fill_toml(existing_text, config_text) != existing_text:
        return "updated"
    return "current"


def reject_unusable_module_root(module_root: Path) -> None:
    if is_link(module_root) or (module_root.exists() and not module_root.is_dir()):
        raise Exception(f"module runtime is not a plain directory: {module_root}")


def pending_config_questions(
    project_root: Path,
    skill_root: Path,
    modules: tuple[InstalledModule, ...],
) -> tuple[ConfigQuestion, ...]:
    _scripts, config_src = payload(skill_root)
    _existing_text, merged, _base_text = team_config_plan(project_root, config_src)
    user_config = effective_user_config(project_root)
    return find_pending_questions(modules, merged, user_config, project_root)


def list_config_questions(
    project_root: Path, skill_root: Path, *, module: str | None = None, roots: tuple[Path, ...] = ()
) -> object:
    """The pending questions as a JSON list, or the unknown-module report."""
    reject_unusable_bmad(project_root)
    installation = discover_installation(skill_root, roots)
    selected, unknown = select_module(installation, module, mode="list-config-questions")
    if unknown is not None:
        return unknown
    scoped = installation.modules if selected is None else (selected,)
    return [question_json(question) for question in pending_config_questions(project_root, skill_root, scoped)]


def question_json(question: ConfigQuestion) -> dict[str, str]:
    return {
        "module": question.module,
        "key": question.key,
        "prompt": question.prompt,
        "default": question.default,
        "scope": question.scope,
    }


def scope_file(scope: str) -> str:
    return USER_CONFIG if scope == "user" else TEAM_CONFIG


CORE_ANSWER_KEYS = ("project_name", "output_folder")


def core_answers(
    project_root: Path | None,
    team: dict,
    user: dict,
    *,
    user_file: str | None = None,
) -> list[dict[str, object]]:
    """Effective core answers (project_name, output_folder) and the config file holding each."""
    layers: list[tuple[str, str, dict]] = [("team", TEAM_CONFIG, team)]
    if project_root is not None:
        custom_team_path = project_root / "_bmad" / "custom" / "config.toml"
        try:
            has_custom_team = custom_team_path.is_file()
        except OSError:
            has_custom_team = False
        if has_custom_team:
            try:
                layers.append(
                    (
                        "team",
                        "_bmad/custom/config.toml",
                        parse_toml(custom_team_path.read_text(encoding="utf-8-sig"), custom_team_path),
                    )
                )
            except Exception:
                pass
    if user:
        layers.append(("user", user_file or USER_CONFIG, user))
    elif project_root is not None:
        try:
            local_present = present(user_config_path(project_root))
        except OSError:
            local_present = False
        if not local_present:
            fallback = worktree_fallback_user_config_path(project_root)
            if fallback is not None:
                fallback_data = load_cross_boundary_toml(fallback)
                if fallback_data:
                    layers.append(("user", shown_path(fallback, project_root), fallback_data))
    entries: list[dict[str, object]] = []
    for key in CORE_ANSWER_KEYS:
        found_scope: str | None = None
        found_file: str | None = None
        found_value: object = _MISSING
        for scope, file_label, layer in layers:
            value = lookup(layer, ("core", key))
            if value is not _MISSING:
                found_scope, found_file, found_value = scope, file_label, value
        if found_value is not _MISSING and found_scope is not None and found_file is not None:
            entries.append({"key": key, "scope": found_scope, "file": found_file, "value": found_value})
    return entries


def current_answers(
    modules: tuple[InstalledModule, ...],
    team: dict,
    user: dict,
    *,
    project_root: Path | None = None,
    include_core: bool = False,
    user_file: str | None = None,
) -> dict[str, list[dict[str, object]]]:
    answers: dict[str, list[dict[str, object]]] = {}
    if include_core:
        core_entries = core_answers(project_root, team, user, user_file=user_file)
        if core_entries:
            answers["core"] = core_entries
    for installed in modules:
        entries: list[dict[str, object]] = []
        for question in installed.questions:
            config = user if question.scope == "user" else team
            value = lookup(config, ("modules", question.module, *question.key.split(".")))
            if value is _MISSING:
                continue
            entries.append(
                {
                    "key": question.key,
                    "scope": question.scope,
                    "file": (user_file or USER_CONFIG) if question.scope == "user" else scope_file(question.scope),
                    "value": value,
                }
            )
        for default in installed.defaults:
            value = lookup(team, ("modules", default.module, *default.key.split(".")))
            if value is _MISSING:
                continue
            entries.append(
                {
                    "key": default.key,
                    "scope": "team",
                    "file": TEAM_CONFIG,
                    "value": value,
                }
            )
        if entries:
            answers[installed.module] = entries
    return answers


def lookup(data: object, keys: tuple[str, ...]) -> object:
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return _MISSING
        current = current[key]
    return current


def reject_unusable_bmad(project_root: Path) -> None:
    bmad = project_root / "_bmad"
    if is_link(bmad):
        kind = "junction" if is_junction(bmad) else "symlink"
        target = _link_target(bmad) if kind == "junction" else bmad.resolve()
        raise Exception(
            f"{bmad} is a {kind} to {target}; setup replaces "
            f"_bmad in place, so run it with --project-root "
            f"{target.parent} to fix the real installation"
        )
    if bmad.exists() and not bmad.is_dir():
        raise Exception(f"existing BMad runtime is not a directory: {bmad}")


def user_config_path(project_root: Path) -> Path:
    return project_root / "_bmad" / "custom" / "config.user.toml"


def existing_user_config(project_root: Path) -> tuple[str | None, dict]:
    path = user_config_path(project_root)
    if not present(path):
        return None, {}
    if not path.is_file():
        raise Exception(f"user config is not a file: {path}")
    try:
        # utf-8-sig: Windows editors can save a byte-order mark, which tomllib rejects.
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise Exception(f"cannot read user config {path}: {error}") from error
    return text, parse_toml(text, path)


def effective_user_config(project_root: Path) -> dict:
    """Read personal config from `<project-root>/_bmad/custom/config.user.toml`, or read-only main fallback."""
    path = user_config_path(project_root)
    if present(path):
        return existing_user_config(project_root)[1]
    fallback = worktree_fallback_user_config_path(project_root)
    return load_cross_boundary_toml(fallback) if fallback is not None else {}


def load_seed_user_config(project_root: Path) -> tuple[str | None, dict]:
    """Read main-checkout `config.user.toml` strictly before seeding a worktree copy; treat absence as empty."""
    seed = worktree_fallback_user_config_candidate(project_root)
    if seed is None:
        return None, {}
    try:
        st = seed.stat()
    except FileNotFoundError:
        return None, {}
    except OSError as error:
        raise ConfigError(f"cannot read worktree user config seed {seed}: {error}") from error
    if not stat.S_ISREG(st.st_mode):
        raise ConfigError(f"cannot seed worktree user config: {seed} is not a file")
    try:
        raw = seed.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise ConfigError(f"cannot read worktree user config seed {seed}: {error}") from error
    try:
        parsed = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"cannot parse worktree user config seed {seed}: {error}") from error
    if not isinstance(parsed, dict):
        raise ConfigError(f"worktree user config seed did not parse to a table: {seed}")
    drop_inherited_selection(parsed)
    return raw, parsed


def reject_unwritable_user_config(project_root: Path) -> None:
    """Setup writes a user answer only into a plain file in a plain folder."""
    path = user_config_path(project_root)
    for candidate in (path.parent, path):
        if is_link(candidate):
            raise Exception(f"cannot add a user answer: {candidate} is a symlink or junction")
    if path.parent.exists() and not path.parent.is_dir():
        raise Exception(f"cannot add a user answer: {path.parent} is not a directory")


def custom_gitignore_state(project_root: Path) -> str:
    custom = project_root / "_bmad" / "custom"
    if is_link(custom) or (custom.exists() and not custom.is_dir()):
        return "skipped"
    gitignore = custom / ".gitignore"
    if not present(gitignore):
        return "missing"
    try:
        lines = {line.strip() for line in gitignore.read_text(encoding="utf-8-sig").splitlines()}
    except (OSError, UnicodeError):
        return "unprotected"
    return "current" if lines & GITIGNORE_COVERS_USER_CONFIG else "unprotected"


def render_gitignore_missing(project_root: Path) -> bool:
    render = project_root / "_bmad" / "render"
    if is_link(render) or (render.exists() and not render.is_dir()):
        return False
    gitignore = render / ".gitignore"
    return not present(gitignore)


def custom_gitignore_problems(state: str) -> list[dict[str, object]]:
    if state != "unprotected":
        return []
    return [
        {
            "kind": "custom-gitignore",
            "message": (
                f"_bmad/custom/.gitignore has no line that ignores {USER_CONFIG}, so user answers may be "
                "committed; add the line *.user.toml"
            ),
        }
    ]


def retired_skills(
    scoped: tuple[InstalledModule, ...],
    installed: tuple[InstalledModule, ...],
) -> tuple[Retired, ...]:
    """Old names the modules renamed or removed. A name an installed module still lists is not retired,
    unless that module's own record is retired: a module another one replaced goes whole.
    """
    old_names = {
        name for module in installed for name in (*module.retired.removed, *(r.old for r in module.retired.renamed))
    }
    current = {
        name
        for module in installed
        if module.folder not in old_names
        for name in (*module.skills, *module.absent_skills)
    }
    retired: list[Retired] = []
    for module in scoped:
        entries = [(rename.old, rename.new) for rename in module.retired.renamed]
        entries += [(name, None) for name in module.retired.removed]
        retired.extend(
            Retired(name, module.module, new, module.parsed.update_source, module.source)
            for name, new in entries
            if name not in current
        )
    return tuple(retired)


def skill_folders(project_root: Path, installation: Installation) -> tuple[Path, ...]:
    """Where retired skills are looked for: the active roots, which may be global, and every `.<tool>/skills`
    in the project, where a classic installer may have left copies for tools this host does not load.
    """
    candidates: list[Path] = list(installation.roots)
    try:
        entries = sorted(project_root.iterdir(), key=lambda path: path.name)
    except OSError:
        entries = []
    inside = project_root.resolve()
    active = {root.resolve() for root in installation.roots}
    # A tool folder linked outside the project is not a project copy; deleting through it would hit the target.
    candidates += [
        folder
        for entry in entries
        if entry.name.startswith(".") and (folder := entry / "skills").is_dir()
        if folder.resolve().is_relative_to(inside) or folder.resolve() in active
    ]
    folders: list[Path] = []
    seen: set[Path] = set()
    for folder in candidates:
        resolved = folder.resolve()
        if resolved not in seen:
            seen.add(resolved)
            folders.append(folder)
    return tuple(folders)


def is_global(path: Path, project_root: Path, *, extra_project_roots: tuple[Path, ...] = ()) -> bool:
    """A skill or skills folder outside the project belongs to the skills CLI's global scope."""
    return not any(path.is_relative_to(root) for root in (project_root, *extra_project_roots))


def shown_path(path: Path, project_root: Path) -> str:
    """Relative inside the project, `~/`-based under the home folder, absolute otherwise."""
    if path.is_relative_to(project_root):
        return path.relative_to(project_root).as_posix()
    try:
        home = Path.home()
    except (RuntimeError, OSError):
        return path.as_posix()
    if path.is_relative_to(home):
        return "~/" + path.relative_to(home).as_posix()
    return path.as_posix()


def lock_path(project_root: Path, path: Path, *, extra_project_roots: tuple[Path, ...] = ()) -> Path:
    """The skills CLI lock of the scope a skill folder is in: the project's, or the global one."""
    for root in (*extra_project_roots, project_root):
        if path.is_relative_to(root):
            return root / "skills-lock.json"
    state = os.environ.get("XDG_STATE_HOME")
    if state:
        return Path(state) / "skills" / ".skill-lock.json"
    return Path.home() / ".agents" / ".skill-lock.json"


def present(path: Path) -> bool:
    return path.exists() or is_link(path)


def shipped_in(folder: Path) -> set[str]:
    """The skills a module record in this skills folder still lists and does not retire. A record shadowed by a newer
    copy in another root (an older global install behind a project one) still ships these to every other project
    using that folder, so a skill the newer copy retired is not retired here. A record another record in the folder
    retired was replaced whole and ships nothing, as in `retired_skills()`."""
    records: list[tuple[InstalledFile, set[str]]] = []
    try:
        siblings = sorted(folder.iterdir())
    except OSError:
        return set()
    for sibling in siblings:
        try:
            parsed = read_module_metadata(sibling / MANIFEST_NAME)
            retired = read_retired_file(sibling) if parsed is not None and parsed.bmod is not None else None
        except Exception:  # an unreadable record protects nothing; the check reports it as a problem
            continue
        if parsed is not None and retired is not None:
            gone = {rename.old for rename in retired.renamed} | set(retired.removed)
            records.append((InstalledFile(sibling.name, sibling, sibling / MANIFEST_NAME, parsed), gone))
    replaced = set().union(*(gone for _, gone in records))
    return {
        name
        for record, gone in records
        if record.folder not in replaced
        for name in member_names(record)
        if name not in gone
    }


def retired_paths(folders: tuple[Path, ...], name: str, shipped: dict[Path, set[str]]) -> list[Path]:
    """Copies of a retired skill to remove: present, and not shipped by a module record in their own folder.
    `shipped` caches `shipped_in()` per folder for one report or removal."""
    paths = []
    for folder in folders:
        if not present(folder / name):
            continue
        if folder not in shipped:
            shipped[folder] = shipped_in(folder)
        if name not in shipped[folder]:
            paths.append(folder / name)
    return paths


def retirement_report(
    project_root: Path, skill_root: Path, installation: Installation, retired: tuple[Retired, ...]
) -> Retirement:
    """Where the retired skills are still installed or customized, and what setup does about it."""
    folders = skill_folders(project_root, installation)
    shipped: dict[Path, set[str]] = {}
    custom = project_root / "_bmad" / "custom"
    plain_custom = custom.is_dir() and not is_link(custom)
    in_use: list[dict[str, object]] = []
    renames: list[tuple[str, str]] = []
    unmoved: list[tuple[str, str]] = []
    unused: list[tuple[str, str]] = []
    used: set[str] = set()
    for skill in retired:
        paths = retired_paths(folders, skill.name, shipped)
        if paths:
            used.add(skill.name)
            in_use.append(
                {
                    "skill": skill.name,
                    "module": skill.module,
                    "renamed_to": skill.renamed_to,
                    "paths": [shown_path(path, project_root) for path in paths],
                    "global": any(is_global(path, project_root) for path in paths),
                }
            )
        if not plain_custom:
            continue
        for suffix in (".toml", ".user.toml"):
            old = f"{skill.name}{suffix}"
            if old in RESERVED_CUSTOM_FILES or not present(custom / old):
                continue
            used.add(skill.name)
            if skill.renamed_to is None:
                unused.append((skill.name, old))
                continue
            new = f"{skill.renamed_to}{suffix}"
            if new in RESERVED_CUSTOM_FILES:
                continue
            taken = present(custom / new) or any(target == new for _old, target in renames)
            (unmoved if taken else renames).append((old, new))
    offers: dict[str, dict[str, object]] = {}
    for skill in retired:
        new = skill.renamed_to
        if new is None or skill.name not in used or new in offers or new in installation.folders:
            continue
        offers[new] = {
            "skill": new,
            "replaces": skill.name,
            "module": skill.module,
            "install": install_command(
                skill.update_source, new, global_install=is_global(skill.record_folder, project_root)
            ),
        }
    return Retirement(tuple(in_use), tuple(renames), tuple(unmoved), tuple(unused), tuple(offers.values()))


def retirement_json(retirement: Retirement) -> dict[str, object]:
    def custom(name: str) -> str:
        return f"_bmad/custom/{name}"

    return {
        "retired_skills": list(retirement.in_use),
        "custom_renames": [{"from": custom(old), "to": custom(new)} for old, new in retirement.renames],
        "custom_not_renamed": [{"from": custom(old), "to": custom(new)} for old, new in retirement.unmoved],
        "custom_unused": [{"skill": skill, "file": custom(name)} for skill, name in retirement.unused],
        "install_offers": list(retirement.install_offers),
    }


_WORKFLOW_ENUM_GUARD = re.compile(
    r"\{%-?\s*if\s+(?P<path>(?:workflow|agent)(?:\.[A-Za-z0-9_-]+)+)\s+not\s+in\s+"
    r"(?P<allowed>\([^)]*\)|\[[^\]]*\])\s*-?%\}\s*\{\{-?\s*halt\s*\(",
    re.DOTALL,
)
_WORKFLOW_MIN_GUARD = re.compile(
    r"\{%-?\s*if\s+(?P<path>(?:workflow|agent)(?:\.[A-Za-z0-9_-]+)+)\s*<\s*"
    r"(?P<minimum>-?\d+)\s*-?%\}\s*\{\{-?\s*halt\s*\(",
    re.DOTALL,
)


def _custom_leaf_paths(table: dict[str, object], prefix: tuple[str, ...] = ()) -> set[tuple[str, ...]]:
    """Key path tuples in a customization override table (empty tables yield their own path)."""
    leaves: set[tuple[str, ...]] = set()
    for key, value in table.items():
        path = (*prefix, key)
        if isinstance(value, dict) and value:
            leaves |= _custom_leaf_paths(value, path)
        else:
            leaves.add(path)
    return leaves


def _schema_declares(defaults: dict[str, object], path: tuple[str, ...]) -> bool:
    """True when `defaults` (from `customize.toml`) declares key `path`, allowing keys under open `{}` subtables."""
    node: object = defaults
    for index, part in enumerate(path):
        if not isinstance(node, dict):
            return False
        if index > 0 and len(node) == 0:
            return True
        if part not in node:
            return False
        node = node[part]
    return True


def _extract_template_guards(skill_dir: Path) -> tuple[dict[str, tuple[object, ...]], dict[str, int]]:
    """Extract literal enum and lower-bound `halt(...)` guards from a rendered skill's `workflow.md`."""
    workflow_md = skill_dir / "workflow.md"
    try:
        if not workflow_md.is_file():
            return {}, {}
        text = workflow_md.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return {}, {}
    enum_guards: dict[str, tuple[object, ...]] = {}
    for match in _WORKFLOW_ENUM_GUARD.finditer(text):
        try:
            parsed = ast.literal_eval(match.group("allowed"))
        except (SyntaxError, ValueError):
            continue
        if isinstance(parsed, (tuple, list)) and parsed and all(isinstance(x, (str, int, float, bool)) for x in parsed):
            enum_guards[match.group("path")] = tuple(parsed)
    min_guards: dict[str, int] = {
        match.group("path"): int(match.group("minimum")) for match in _WORKFLOW_MIN_GUARD.finditer(text)
    }
    return enum_guards, min_guards


def _keyed_table_field(items: list[object]) -> str | None:
    """Return the keyed merge field (`code` or `id`) when every default entry declares it as a non-empty string."""
    if not items or not all(isinstance(item, dict) for item in items):
        return None
    for candidate in _KEYED_MERGE_FIELDS:
        if all(isinstance(item.get(candidate), str) and item[candidate] for item in items):
            return candidate
    return None


def _validate_declared_values(
    override: dict[str, object],
    defaults: dict[str, object],
    enum_guards: dict[str, tuple[object, ...]],
    min_guards: dict[str, int],
    *,
    is_rendered: bool = False,
    prefix: str = "",
    issues: list[dict[str, object]],
) -> None:
    """Validate declared override leaves against `customize.toml` types and `workflow.md` halt guards."""
    for key, value in sorted(override.items()):
        path = f"{prefix}{key}"
        if key not in defaults:
            continue
        default = defaults[key]
        if isinstance(default, dict):
            if not isinstance(value, dict):
                issues.append(
                    {
                        "key": path,
                        "value": value,
                        "reason": f"{path} must be a table, got {type(value).__name__}",
                    }
                )
            elif default:
                _validate_declared_values(
                    value,
                    default,
                    enum_guards,
                    min_guards,
                    is_rendered=is_rendered,
                    prefix=f"{path}.",
                    issues=issues,
                )
            continue
        if isinstance(value, dict):
            if not value:
                issues.append(
                    {
                        "key": path,
                        "value": value,
                        "reason": f"{path} must be {type(default).__name__}, got table",
                    }
                )
            continue
        # Non-rendered skills allow polymorphic `workflow.on_complete` (either a string scalar or list of strings).
        if not is_rendered and path == "workflow.on_complete" and isinstance(default, (str, list)):
            if isinstance(value, str):
                continue
            if isinstance(value, list):
                if any(not isinstance(item, str) for item in value):
                    issues.append(
                        {
                            "key": path,
                            "value": value,
                            "reason": f"{path} entries must be strings",
                        }
                    )
                continue
            issues.append(
                {
                    "key": path,
                    "value": value,
                    "reason": f"{path} must be str or list of strings, got {type(value).__name__}",
                }
            )
            continue
        if isinstance(default, list):
            if not isinstance(value, list):
                issues.append(
                    {
                        "key": path,
                        "value": value,
                        "reason": f"{path} must be a list, got {type(value).__name__}",
                    }
                )
            elif default and all(isinstance(item, dict) for item in default):
                if any(not isinstance(item, dict) for item in value):
                    issues.append(
                        {
                            "key": path,
                            "value": value,
                            "reason": f"{path} entries must be tables",
                        }
                    )
                else:
                    merge_key = _keyed_table_field(default)
                    if merge_key is not None:
                        for item in value:
                            raw_id = item.get(merge_key)
                            if not isinstance(raw_id, str) or not raw_id:
                                issues.append(
                                    {
                                        "key": path,
                                        "value": value,
                                        "reason": f"{path} entries must define a non-empty string `{merge_key}`",
                                    }
                                )
                                break
            elif (default and all(isinstance(item, str) for item in default)) or (
                not default and (is_rendered or key in _STRING_LIST_CUSTOM_KEYS)
            ):
                if any(not isinstance(item, str) for item in value):
                    issues.append(
                        {
                            "key": path,
                            "value": value,
                            "reason": f"{path} entries must be strings",
                        }
                    )
            continue
        if type(value) is not type(default):
            issues.append(
                {
                    "key": path,
                    "value": value,
                    "reason": f"{path} must be {type(default).__name__}, got {type(value).__name__}",
                }
            )
            continue
        if path in enum_guards:
            allowed = enum_guards[path]
            if not any(type(value) is type(opt) and value == opt for opt in allowed):
                allowed_list = list(allowed)
                issues.append(
                    {
                        "key": path,
                        "value": value,
                        "allowed": allowed_list,
                        "reason": f"{path} must be one of {', '.join(str(opt) for opt in allowed_list)}, not {value!r}",
                    }
                )
                continue
        if path in min_guards and isinstance(value, int) and not isinstance(value, bool):
            minimum = min_guards[path]
            if value < minimum:
                issues.append(
                    {
                        "key": path,
                        "value": value,
                        "minimum": minimum,
                        "reason": f"{path} must be at least {minimum}, not {value}",
                    }
                )


def incompatible_customizations(
    project_root: Path,
    installation: Installation,
    *,
    scoped_skills: set[str] | None = None,
    retired_names: set[str] = frozenset(),
) -> list[dict[str, object]]:
    """Installed skills whose `_bmad/custom/<skill>{,.user}.toml` sets undeclared keys, invalid values, or bad TOML."""
    custom = project_root / "_bmad" / "custom"
    try:
        has_custom_dir = custom.is_dir()
    except OSError:
        has_custom_dir = False

    entries: list[dict[str, object]] = []
    for skill_name in sorted(installation.folders):
        if skill_name in retired_names:
            continue
        if scoped_skills is not None and skill_name not in scoped_skills:
            continue
        skill_dir = installation.folders[skill_name]
        customize_path = skill_dir / "customize.toml"
        try:
            has_customize = customize_path.is_file()
        except OSError:
            continue
        if not has_customize:
            continue

        candidates: list[tuple[Path, str, bool]] = []
        for suffix in (".toml", ".user.toml"):
            filename = f"{skill_name}{suffix}"
            if filename in RESERVED_CUSTOM_FILES:
                continue
            local_path = custom / filename
            local_exists = False
            if has_custom_dir:
                try:
                    local_exists = local_path.is_file()
                except OSError:
                    local_exists = False
            if local_exists:
                candidates.append((local_path, f"_bmad/custom/{filename}", False))
            elif suffix == ".user.toml":
                fallback = worktree_fallback_custom_file_path(project_root, filename)
                if fallback is not None:
                    candidates.append((fallback, shown_path(fallback, project_root), True))

        if not candidates:
            continue

        try:
            defaults = tomllib.loads(customize_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError):
            continue
        if not isinstance(defaults, dict):
            continue

        is_rendered = (skill_dir / "workflow.md").is_file()
        enum_guards, min_guards = _extract_template_guards(skill_dir)

        for override_path, label, cross_boundary in candidates:
            try:
                if cross_boundary:
                    override = load_cross_boundary_toml(override_path)
                else:
                    override = tomllib.loads(override_path.read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError, tomllib.TOMLDecodeError, ConfigError) as error:
                entries.append(
                    {
                        "skill": skill_name,
                        "file": label,
                        "undeclared_keys": [],
                        "parse_error": str(error),
                    }
                )
                continue
            if not isinstance(override, dict):
                continue
            undeclared = sorted(
                ".".join(path) for path in _custom_leaf_paths(override) if not _schema_declares(defaults, path)
            )
            invalid_values: list[dict[str, object]] = []
            for key, reason in workflow_list_errors(skill_name, override).items():
                invalid_values.append(
                    {"key": f"workflow.{key}", "value": override["workflow"].pop(key), "reason": reason}
                )
            _validate_declared_values(
                override,
                defaults,
                enum_guards,
                min_guards,
                is_rendered=is_rendered,
                issues=invalid_values,
            )
            if undeclared or invalid_values:
                entry: dict[str, object] = {
                    "skill": skill_name,
                    "file": label,
                    "undeclared_keys": undeclared,
                }
                if invalid_values:
                    entry["invalid_values"] = invalid_values
                entries.append(entry)

    return entries


def remove_retired(
    project_root: Path,
    skill_root: Path,
    names: list[str],
    *,
    module: str | None = None,
    roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    """Delete retired skills from the skills folders and drop them from the skills CLI locks."""
    installation = discover_installation(skill_root, roots)
    selected, unknown = select_module(installation, module, mode="remove-retired")
    if unknown is not None:
        return unknown
    scoped = installation.modules if selected is None else (selected,)
    retired = {skill.name for skill in retired_skills(scoped, installation.modules)}
    names = list(dict.fromkeys(names))
    for name in names:
        if name not in retired:
            raise Exception(f"{name!r} is not a renamed or removed skill of an installed module")
    folders = skill_folders(project_root, installation)
    shipped: dict[Path, set[str]] = {}
    targets = [(name, path) for name in names for path in retired_paths(folders, name, shipped)]
    return {"mode": "remove-retired", **remove_skill_paths(project_root, folders, targets)}


def remove_copies(
    project_root: Path,
    skill_root: Path,
    paths: list[str],
    *,
    roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    """Delete copies of duplicated skills, keeping at least one copy of each."""
    installation = discover_installation(skill_root, roots)
    copies: dict[str, tuple[str, Path]] = {}
    listed: list[tuple[str, list[str]]] = []
    for duplicate in installation.duplicates:
        skill = str(duplicate["skill"])
        shown = []
        for folder in duplicate["folders"]:  # type: ignore[attr-defined]
            copies[shown_path(folder, project_root)] = (skill, folder)
            shown.append(shown_path(folder, project_root))
        listed.append((skill, shown))
    paths = list(dict.fromkeys(paths))
    for path in paths:
        if path not in copies:
            raise Exception(f"{path!r} is not a copy listed in duplicate_skills")
    for skill, shown in listed:
        if all(path in paths for path in shown):
            raise Exception(f"removing every copy of {skill!r} is not a duplicate cleanup")
    targets = [copies[path] for path in paths]
    return {
        "mode": "remove-copies",
        **remove_skill_paths(project_root, skill_folders(project_root, installation), targets),
    }


def remove_skill_paths(
    project_root: Path,
    folders: tuple[Path, ...],
    targets: list[tuple[str, Path]],
) -> dict[str, object]:
    """Delete skill folders, then drop each name from the lock of its scope once no copy is left there.

    Every affected lock is read before anything is deleted, so a bad lock stops the run first.
    """
    locks: dict[Path, dict | None] = {}
    for _name, path in targets:
        lock_file = lock_path(project_root, path)
        if lock_file not in locks:
            locks[lock_file] = read_skills_lock(lock_file)
    removed: list[str] = []
    failure: Exception | None = None
    for _name, path in targets:
        try:
            if is_link(path) or path.is_file():
                unlink_force(path)
            elif path.is_dir():
                rmtree_force(path)
            else:
                continue
        except OSError as error:
            # The locks still drop what is gone, so a skill deleted before the failure never stays listed.
            failure = Exception(
                f"could not remove {shown_path(path, project_root)} ({error}); close what holds it, then run again"
            )
            break
        removed.append(shown_path(path, project_root))
    changed: list[dict[str, object]] = []
    for lock_file, lock in locks.items():
        if lock is None:
            continue
        scope_folders = [folder for folder in folders if lock_path(project_root, folder) == lock_file]
        dropped = [
            name
            for name in dict.fromkeys(name for name, path in targets if lock_path(project_root, path) == lock_file)
            if name in lock["skills"] and not any(present(folder / name) for folder in scope_folders)
        ]
        if not dropped:
            continue
        for name in dropped:
            del lock["skills"][name]
        old = lock_file.read_bytes()
        ending = "\n" if old.endswith(b"\n") else ""
        lock_file.write_bytes(encode_like(json.dumps(lock, indent=2, ensure_ascii=False) + ending, old))
        changed.append({"file": shown_path(lock_file, project_root), "entries_removed": dropped})
    if failure is not None:
        raise failure
    return {"removed": removed, "locks": changed}


def read_skills_lock(path: Path) -> dict | None:
    """The skills CLI's lock, read before anything is deleted so a bad file stops the run."""
    if not path.is_file():
        return None
    try:
        lock = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise Exception(f"cannot read {path}: {error}") from error
    if not isinstance(lock, dict) or not isinstance(lock.get("skills"), dict):
        raise Exception(f"{path} has no skills table")
    return lock


def select_module(
    installation: Installation,
    name: str | None,
    *,
    mode: str,
) -> tuple[InstalledModule | None, dict[str, object] | None]:
    """The module a name means, or the report that lists what is installed."""
    if name is None:
        return None, None
    for names in (
        lambda installed: installed.module,
        lambda installed: f"bmod-{installed.module}",
        lambda installed: installed.folder,
    ):
        for installed in installation.modules:
            if name == names(installed):
                return installed, None
    wanted = {name, f"bmod-{name}"}
    return None, {
        "mode": mode,
        "status": "unknown-module",
        "changed": False,
        "module": name,
        "installed_modules": [installed.module for installed in installation.modules],
        "missing_module_records": [record for record in installation.missing_records if record["bmod"] in wanted],
    }


def module_summary(
    installed: InstalledModule,
    project_root: Path,
    *,
    extra_project_roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    global_install = is_global(installed.source, project_root, extra_project_roots=extra_project_roots)
    return {
        "module": installed.module,
        "folder": installed.folder,
        "version": installed.parsed.version,
        "update_source": installed.parsed.update_source,
        "skills": list(installed.skills),
        "scope": "global" if global_install else "project",
        "absent_skills": list(installed.absent_skills),
        "absent_install": install_command(
            installed.parsed.update_source, *installed.absent_skills, global_install=global_install
        ),
    }


def bmad_report(installation: Installation, skill_root: Path) -> dict[str, object]:
    """The bmad skill in use. Its version is its module's, and unknown when that record is absent."""
    report: dict[str, object] = {"skill": skill_root.name, "version": None, "module": None}
    resolved = skill_root.resolve()
    by_folder = {installed.folder: installed for installed in installation.files}
    for installed in installation.files:
        if installed.source.resolve() != resolved:
            continue
        record = installed.parsed.bmod
        if record is None and installed.parsed.skill is not None and installed.parsed.skill.bmod is not None:
            other = by_folder.get(installed.parsed.skill.bmod)
            record = other.parsed.bmod if other is not None else None
        if record is not None:
            report.update({"version": record.version, "module": record.code})
        break
    return report


def unmet_requirements(
    installation: Installation,
    project_root: Path,
    *,
    extra_project_roots: tuple[Path, ...] = (),
    module: str | None = None,
) -> list[dict[str, object]]:
    """Required skills the current install does not satisfy."""
    return unmet_entries(installation, project_root, "required_skills", module, extra_project_roots)


def unmet_recommendations(
    installation: Installation,
    project_root: Path,
    *,
    extra_project_roots: tuple[Path, ...] = (),
    module: str | None = None,
) -> list[dict[str, object]]:
    """Recommended skills that are absent or too old. Worth offering, never a fault."""
    return unmet_entries(installation, project_root, "recommended_skills", module, extra_project_roots)


def unmet_entries(
    installation: Installation,
    project_root: Path,
    field: str,
    module: str | None,
    extra_project_roots: tuple[Path, ...] = (),
) -> list[dict[str, object]]:
    """A module's list is checked once for the module, a skill's own list once for the skill."""
    by_folder = {installed.folder: installed for installed in installation.files}
    declared: list[tuple[str, str | None, str, Requirement]] = []
    for installed in installation.modules:
        for requirement in getattr(installed.parsed, field):
            declared.append((installed.folder, installed.module, installed.parsed.update_source, requirement))
    for installed in installation.files:
        skill = installed.parsed.skill
        if skill is None:
            continue
        record = installed.parsed.bmod
        if record is None and skill.bmod is not None and skill.bmod in by_folder:
            record = by_folder[skill.bmod].parsed.bmod
        default_source = skill.source if skill.source is not None else record.update_source if record else None
        for requirement in getattr(skill, field):
            declared.append((installed.folder, record.code if record else None, default_source or "", requirement))

    modules = {item.folder: item for item in installation.modules}
    unmet: list[dict[str, object]] = []
    for folder, code, default_source, requirement in declared:
        if requirement.skill == folder or (module is not None and code != module):
            continue
        state, present = requirement_check(installation.folders, requirement)
        if state is None:
            continue
        source = requirement.source if requirement.source is not None else default_source
        dependency = by_folder.get(requirement.skill)
        owner = requirement.skill
        if dependency and dependency.parsed.skill and dependency.parsed.skill.bmod:
            owner = dependency.parsed.skill.bmod
        pin = None
        if state in UPDATE_FIXES and owner in modules and requirement_channel(source) == "skills-cli":
            pin = pinned_ref(project_root, modules[owner], extra_project_roots=extra_project_roots)
        unmet.append(
            {
                "skill": folder,
                "module": code,
                "requires": requirement.skill,
                "minimum": requirement.version,
                "installed": present,
                "state": state,
                "source": source,
                "channel": requirement_channel(source),
                "install": None if pin else fix_command(state, source, requirement.skill),
                **(
                    {
                        "pinned_ref": pin,
                        "instruction": (
                            f"{owner} is pinned to {pin}. Ask whether to keep the pin or select a release "
                            f"satisfying {requirement.skill} {requirement.version} or later in the same scope."
                        ),
                    }
                    if pin
                    else {}
                ),
            }
        )
    return unmet


UPDATE_FIXES = ("outdated", "unknown-version")


def requirement_channel(source: str) -> str:
    """How a missing or stale requirement is installed, so help offers the right command."""
    if source.startswith("plugin:"):
        return "plugin"
    if source.startswith("file:"):
        return "local"
    return "skills-cli"


def fix_command(state: str, source: str, skill: str) -> str | None:
    """Adding a skill does not raise its module's version, so an outdated one is updated instead."""
    if state == "missing":
        return install_command(source, skill)
    if state in UPDATE_FIXES and requirement_channel(source) == "skills-cli":
        return "bmad update"
    return None


def next_step(
    missing_records: tuple[dict[str, object], ...],
    unmet: list[dict[str, object]],
    *,
    update_available: bool = False,
    setup_owed: bool = False,
    module: str | None = None,
) -> str | None:
    """The one command to run next: install what is absent, then update, then setup."""
    for record in missing_records:
        if record["install"] is not None:
            return str(record["install"])
    for entry in unmet:
        if entry["state"] == "missing" and entry["install"] is not None:
            return str(entry["install"])
    if any(entry.get("pinned_ref") for entry in unmet):
        return None  # changing a dependency pin needs a decision before another command
    outdated = any(entry["install"] == "bmad update" for entry in unmet)
    if outdated or update_available:
        return "bmad update"
    if setup_owed:
        return "bmad setup" if module is None else f"bmad setup {module}"
    return None


def existing_team_config(project_root: Path) -> tuple[str | None, dict]:
    path = project_root / "_bmad" / "config.toml"
    if not present(path):
        return None, {}
    if not path.is_file():
        raise Exception(f"team config is not a file: {path}")
    try:
        # utf-8-sig: Windows editors can save a byte-order mark, which tomllib rejects.
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise Exception(f"cannot read team config {path}: {error}") from error
    return text, parse_toml(text, path)


def discover_installation(skill_root: Path, roots: tuple[Path, ...] = ()) -> Installation:
    """Every bmod.toml in the active roots, sorted into module records, their skills, and problems.

    The folder the bmad skill runs from is always a root. The first root holding a skill wins it, so a
    project copy shadows a global one; the other copies are reported as duplicates.
    """
    problems: list[dict[str, object]] = []
    roots = unique_folders((*roots, skill_root.parent))
    folders, duplicates = locate_skills(roots, skill_root.parent)
    files = discover_installed_files(folders, problems)
    by_folder = {installed.folder: installed for installed in files}
    winners = select_module_records(files, problems)

    modules: list[InstalledModule] = []
    for code in sorted(winners):
        record_file = winners[code]
        record = record_file.parsed.bmod
        assert record is not None
        if record.guidance is not None:
            try:
                read_guidance(record_file.source, record.guidance)
            except ValueError as error:
                problems.append(
                    {"kind": "guidance", "module": code, "message": f"{error}. Repair the installed module."}
                )
        listed = member_names(record_file)
        present = tuple(name for name in listed if name in folders)
        members: list[InstalledFile] = []
        for name in present:
            member = by_folder.get(name)
            if member is None or member.parsed.skill is None:
                continue
            if member is record_file or (member.parsed.bmod is None and member.parsed.skill.bmod == record_file.folder):
                members.append(member)
                continue
            detail = (
                f"names {member.parsed.skill.bmod!r} as its bmod"
                if member.parsed.bmod is None
                else "is a module record of its own"
            )
            problems.append(
                {
                    "kind": "membership",
                    "skill": name,
                    "bmod": record_file.folder,
                    "message": f"{record_file.file} lists the skill {name!r}, but {member.file} {detail}",
                }
            )
        try:
            retired = read_retired_file(record_file.source)
        except Exception as error:
            problems.append({"kind": "retired-file", "folder": record_file.folder, "message": str(error)})
            retired = ParsedRetired()
        modules.append(
            InstalledModule(
                code,
                record_file.folder,
                record_file.source,
                record_file.file,
                record,
                present,
                tuple(name for name in listed if name not in present),
                tuple(members),
                record.questions,
                retired,
                record.config_defaults,
            )
        )

    missing_records: list[dict[str, object]] = []
    for installed in files:
        skill = installed.parsed.skill
        if skill is not None and installed.parsed.bmod is not None and installed.folder not in member_names(installed):
            problems.append(
                {
                    "kind": "membership",
                    "skill": installed.folder,
                    "bmod": installed.folder,
                    "message": f"{installed.file} holds [bmod] and [skill], but its skills list leaves out {installed.folder!r}",
                }
            )
        if skill is None or installed.parsed.bmod is not None or skill.bmod is None:
            continue
        record_file = by_folder.get(skill.bmod)
        if record_file is None or record_file.parsed.bmod is None:
            source = skill.source or ""
            missing_records.append(
                {
                    "skill": installed.folder,
                    "bmod": skill.bmod,
                    "source": source,
                    "channel": requirement_channel(source),
                    "install": install_command(source, skill.bmod),
                }
            )
        elif installed.folder not in member_names(record_file):
            problems.append(
                {
                    "kind": "membership",
                    "skill": installed.folder,
                    "bmod": skill.bmod,
                    "message": (
                        f"{installed.file} names {skill.bmod!r} as its bmod, but "
                        f"{record_file.file} does not list the skill {installed.folder!r}"
                    ),
                }
            )
    return Installation(files, tuple(modules), tuple(missing_records), tuple(problems), roots, folders, duplicates)


def copy_version(folder: Path) -> str | None:
    """The module version of one installed copy, read through the record beside it."""
    try:
        parsed = read_module_metadata(folder / MANIFEST_NAME)
        if parsed is None:
            return None
        if parsed.bmod is not None:
            return parsed.bmod.version
        if parsed.skill is None or parsed.skill.bmod is None:
            return None
        record = read_module_metadata(folder.parent / parsed.skill.bmod / MANIFEST_NAME)
    except Exception:
        return None
    return record.bmod.version if record is not None and record.bmod is not None else None


def duplicates_json(
    duplicates: tuple[dict[str, object], ...],
    project_root: Path,
    *,
    extra_project_roots: tuple[Path, ...] = (),
) -> list[dict[str, object]]:
    """Each duplicate with the copy in use first, and whether a copy not in use is newer."""
    report: list[dict[str, object]] = []
    for duplicate in duplicates:
        folders: tuple[Path, ...] = duplicate["folders"]  # type: ignore[assignment]
        copies = [
            {
                "path": shown_path(folder, project_root),
                "global": is_global(folder, project_root, extra_project_roots=extra_project_roots),
                "version": copy_version(folder),
            }
            for folder in folders
        ]
        used = copies[0]["version"]
        newer_elsewhere = any(
            (compare_semver(str(copy["version"]), str(used)) or 0) > 0
            for copy in copies[1:]
            if copy["version"] is not None and used is not None
        )
        report.append(
            {
                "skill": duplicate["skill"],
                "used": copies[0]["path"],
                "newer_copy_unused": newer_elsewhere,
                "copies": copies,
            }
        )
    return report


def discover_installed_files(folders: dict[str, Path], problems: list[dict[str, object]]) -> tuple[InstalledFile, ...]:
    """One unusable file must not stop the install: it becomes a problem and its folder is skipped."""
    files: list[InstalledFile] = []
    for sibling in folders.values():
        path = sibling / MANIFEST_NAME
        try:
            errors: list[str] = []
            parsed = read_bmod_file(path, guidance_errors=errors)
            for error_text in errors:
                problems.append(
                    {
                        "kind": "guidance",
                        "folder": sibling.name,
                        "message": f"{error_text}. Repair the installed module.",
                    }
                )
        except Exception as error:
            problems.append({"kind": "bmod-file", "folder": sibling.name, "message": str(error)})
            continue
        if parsed is not None:
            files.append(InstalledFile(sibling.name, sibling, path, parsed))
    return tuple(files)


def select_module_records(
    files: tuple[InstalledFile, ...],
    problems: list[dict[str, object]],
) -> dict[str, InstalledFile]:
    """Use the first record in active root order, as activation does."""
    casefolded: dict[str, InstalledFile] = {}
    winners: dict[str, InstalledFile] = {}
    for installed in files:
        record = installed.parsed.bmod
        if record is None:
            continue
        previous = casefolded.get(record.code.casefold())
        if previous is None:
            casefolded[record.code.casefold()] = installed
            winners[record.code] = installed
            continue
        assert previous.parsed.bmod is not None
        if previous.parsed.bmod.code != record.code:
            raise Exception(
                "installed module codes differ only by case: "
                f"{previous.parsed.bmod.code!r} from {previous.file} and "
                f"{record.code!r} from {installed.file}"
            )
        problems.append(
            {
                "kind": "duplicate-module",
                "module": record.code,
                "folder": installed.folder,
                "kept": previous.folder,
                "message": (
                    f"module code {record.code!r} is declared by {previous.file} and by "
                    f"{installed.file}; the first is used"
                ),
            }
        )
    return winners


def member_names(record_file: InstalledFile) -> tuple[str, ...]:
    record = record_file.parsed.bmod
    assert record is not None
    if record.skills is not None:
        return record.skills
    return (record_file.folder,) if record_file.parsed.skill is not None else ()


def read_module_scripts(installed: InstalledModule) -> tuple[tuple[PurePosixPath, bytes], ...]:
    """The scripts a module's record and installed skills place in `_bmad/<code>/scripts/`."""
    placed: dict[PurePosixPath, tuple[bytes, Path]] = {}
    scripts: list[tuple[PurePosixPath, bytes]] = []
    sources: list[tuple[Path, Path, tuple[PurePosixPath, ...]]] = [
        (installed.source, installed.file, installed.parsed.scripts)
    ]
    for member in installed.members:
        assert member.parsed.skill is not None
        sources.append((member.source, member.file, member.parsed.skill.scripts))
    for source_root, manifest_file, declared in sources:
        for relative in declared:
            content = read_declared_script(source_root, relative, manifest_file)
            destination = PurePosixPath(*relative.parts[1:])
            previous = placed.get(destination)
            if previous is None:
                for other, (_, other_file) in placed.items():
                    if destination in other.parents or other in destination.parents:
                        raise Exception(
                            f"module {installed.module!r} has conflicting script paths "
                            f"{other.as_posix()!r} and {destination.as_posix()!r}: {other_file} and {manifest_file}"
                        )
                placed[destination] = (content, manifest_file)
                scripts.append((relative, content))
            elif previous[0] != content:
                raise Exception(
                    f"module {installed.module!r} has two different scripts for "
                    f"{destination.as_posix()!r}: {previous[1]} and {manifest_file}"
                )
    return tuple(scripts)


def read_retired_file(folder: Path) -> ParsedRetired:
    """The skills a module renamed or removed, from the `retired.toml` beside its record."""
    path = folder / RETIRED_NAME
    if not path.is_file():
        return ParsedRetired()
    try:
        data = parse_toml(path.read_bytes().decode("utf-8-sig"), path)
    except (OSError, UnicodeError) as error:
        raise Exception(f"cannot read {path}: {error}") from error
    renamed = parse_renamed(data.get("renamed"), path)
    removed = parse_skill_names(data.get("removed", []), "removed", path)
    retired = [rename.old for rename in renamed] + list(removed)
    repeated = next((name for name in retired if retired.count(name) > 1), None)
    if repeated is not None:
        raise Exception(f"bmod file {path} retires {repeated!r} more than once in renamed and removed")
    return ParsedRetired(renamed, removed)


def parse_renamed(value: object, path: Path) -> tuple[Rename, ...]:
    """Skills the module renamed, as `{ from, to }` tables."""
    if value is None:
        return ()
    if not isinstance(value, list):
        raise Exception(f"bmod file {path} field 'renamed' must be a list of tables")
    renamed: list[Rename] = []
    for index, entry in enumerate(value):
        field = f"renamed[{index}]"
        if not isinstance(entry, dict):
            raise Exception(f"bmod file {path} field {field} must be a table")
        names: list[str] = []
        for key in ("from", "to"):
            name = entry.get(key)
            if not isinstance(name, str) or SKILL_NAME.fullmatch(name) is None:
                raise Exception(f"bmod file {path} field '{field}.{key}' must be a skill name; found {name!r}")
            names.append(name)
        if names[0] == names[1]:
            raise Exception(f"bmod file {path} field {field} renames {names[0]!r} to itself")
        renamed.append(Rename(*names))
    return tuple(renamed)


def read_declared_script(skill_root: Path, relative: PurePosixPath, file: Path) -> bytes:
    root = skill_root.resolve()
    candidate = root.joinpath(*relative.parts)
    try:
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, RuntimeError, ValueError) as error:
        raise Exception(f"bmod file {file} declares unsafe or missing script {relative.as_posix()!r}") from error
    if not resolved.is_file():
        raise Exception(f"bmod file {file} declared script {relative.as_posix()!r} is not a file")
    try:
        return resolved.read_bytes()
    except OSError as error:
        raise Exception(f"cannot read script {resolved} declared by {file}: {error}") from error


def scope_report(
    modules: tuple[InstalledModule, ...],
    project_root: Path,
    *,
    extra_project_roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    """Summarize project vs. global install scopes across installed modules."""
    project_mods = [
        m.module for m in modules if not is_global(m.source, project_root, extra_project_roots=extra_project_roots)
    ]
    global_mods = [
        m.module for m in modules if is_global(m.source, project_root, extra_project_roots=extra_project_roots)
    ]
    mixed = bool(project_mods and global_mods)
    default_scope = "global" if (global_mods and not project_mods) else "project"
    warning = (
        f"Mixed install scopes detected: project ({', '.join(project_mods)}) and global ({', '.join(global_mods)}). "
        "Mixing project and global BMad modules can cause partial updates and shadowing; "
        "install all modules in one scope when possible."
        if mixed
        else None
    )
    return {
        "mixed": mixed,
        "project": project_mods,
        "global": global_mods,
        "default_scope": default_scope,
        "warning": warning,
    }


def parallel_update_reports(
    project_root: Path,
    modules: tuple[InstalledModule, ...],
    *,
    timeout: float = PARALLEL_UPDATE_TIMEOUT,
    extra_project_roots: tuple[Path, ...] = (),
) -> dict[str, dict[str, object]]:
    """Run module_update_report concurrently across modules with bounded timeout per source."""
    if not modules:
        return {}
    extra_kwargs = {"extra_project_roots": extra_project_roots} if extra_project_roots else {}
    if len(modules) == 1:
        only = modules[0]
        return {only.module: module_update_report(project_root, only, timeout=timeout, **extra_kwargs)}
    results: dict[str, dict[str, object]] = {}
    max_workers = min(8, len(modules))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(module_update_report, project_root, installed, timeout=timeout, **extra_kwargs): installed
            for installed in modules
        }
        for future in concurrent.futures.as_completed(futures):
            installed = futures[future]
            try:
                results[installed.module] = future.result()
            except Exception as error:
                results[installed.module] = {
                    "state": "could-not-check",
                    "source": installed.parsed.update_source,
                    "reason": str(error),
                }
    return results


def module_changelog_url(update_source: str, explicit_url: str = "") -> str | None:
    """Release or changelog URL for a module update, from explicit [bmod].changelog_url or github: source."""
    cleaned = explicit_url.strip()
    if cleaned.startswith("https://") and not any(ch.isspace() for ch in cleaned):
        return cleaned
    if update_source.startswith("github:"):
        parts = update_source.removeprefix("github:").split("/")
        if len(parts) >= 2 and parts[0] and parts[1]:
            owner = urllib.parse.quote(parts[0], safe="")
            repository = urllib.parse.quote(parts[1], safe="")
            return f"https://github.com/{owner}/{repository}/releases"
    return None


def status_report(
    project_root: Path,
    skill_root: Path,
    *,
    module: str | None = None,
    roots: tuple[Path, ...] = (),
    extra_project_roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    """Everything `bmad status` says. Reads only; nothing under the project is written."""
    reject_unusable_bmad(project_root)
    bmad = project_root / "_bmad"
    installation = discover_installation(skill_root, roots)
    selected, unknown = select_module(installation, module, mode="status")
    if unknown is not None:
        return unknown
    scoped = installation.modules if selected is None else (selected,)
    code = None if selected is None else selected.module
    problems = list(installation.problems)

    updates_by_module = parallel_update_reports(
        project_root,
        scoped,
        timeout=PARALLEL_UPDATE_TIMEOUT,
        extra_project_roots=extra_project_roots,
    )
    modules: list[dict[str, object]] = []
    update_states: list[str] = []
    for installed in scoped:
        update = updates_by_module[installed.module]
        update_states.append(str(update["state"]))
        try:
            reject_unusable_module_root(bmad / installed.module)
            scripts = tree_state(
                bmad / installed.module / "scripts", declared_scripts_tree(read_module_scripts(installed))
            )
        except Exception as error:
            scripts = "could-not-check"
            problems.append({"kind": "scripts", "module": installed.module, "message": str(error)})
        modules.append(
            {
                **module_summary(installed, project_root, extra_project_roots=extra_project_roots),
                "scripts": scripts,
                "update": update,
            }
        )

    scopes = scope_report(installation.modules, project_root, extra_project_roots=extra_project_roots)
    scripts_src, config_src = payload(skill_root)
    shared_state = tree_state(bmad / "scripts", shared_scripts_tree(scripts_src))
    existing_text, _merged, base_text = team_config_plan(project_root, config_src)
    output = output_folder(base_text, project_root)
    custom = bmad / "custom"
    pending = pending_config_questions(project_root, skill_root, scoped)
    missing_defaults = find_missing_defaults(scoped, _merged, project_root)
    unmet = unmet_requirements(installation, project_root, module=code, extra_project_roots=extra_project_roots)
    gitignore_state = custom_gitignore_state(project_root)
    problems.extend(custom_gitignore_problems(gitignore_state))
    retired = retired_skills(scoped, installation.modules)
    retirement = retirement_report(project_root, skill_root, installation, retired)
    scoped_skills = None if selected is None else {selected.folder, *selected.skills}
    incompatible = incompatible_customizations(
        project_root,
        installation,
        scoped_skills=scoped_skills,
        retired_names={entry.name for entry in retired},
    )
    setup_owed = (
        not bmad.is_dir()
        or shared_state != "current"
        or team_config_state(project_root, existing_text, base_text) != "current"
        or not present(custom)
        or not present(output)
        or bool(pending)
        or bool(missing_defaults)
        or gitignore_state == "missing"
        or render_gitignore_missing(project_root)
        or any(item["scripts"] in ("missing", "stale") for item in modules)
        or bool(retirement.renames)
    )
    next_command = next_step(
        installation.missing_records,
        unmet,
        update_available="newer-available" in update_states,
        setup_owed=setup_owed,
        module=code,
    )
    settled = ("current", "ahead", "plugin-managed", "pinned", "could-not-check")
    link_diag = workspace_link_diagnostics(project_root) or workspace_link_diagnostics()
    return {
        "mode": "status",
        "module": code,
        "bmad_exists": bmad.is_dir(),
        "bmad": bmad_report(installation, skill_root),
        "shared_scripts": shared_state,
        "custom_gitignore": gitignore_state,
        "scopes": scopes,
        **({"scope_warning": scopes["warning"]} if scopes["warning"] else {}),
        **({"workspace_link": link_diag} if link_diag is not None else {}),
        "modules": modules,
        "missing_module_records": list(installation.missing_records),
        "duplicate_skills": duplicates_json(
            installation.duplicates,
            project_root,
            extra_project_roots=extra_project_roots,
        ),
        "pending_questions": [question_json(question) for question in pending],
        "pending_defaults": [{"module": default.module, "key": default.key} for default in missing_defaults],
        "unmet_requirements": unmet,
        "unmet_recommendations": unmet_recommendations(
            installation, project_root, module=code, extra_project_roots=extra_project_roots
        ),
        "problems": problems,
        **retirement_json(retirement),
        "custom_incompatible": incompatible,
        "current": (
            next_command is None
            and not unmet
            and not problems
            and not incompatible
            and not installation.missing_records
            and all(state in settled for state in update_states)
        ),
        "next": next_command,
    }


def module_update_report(
    project_root: Path,
    installed: InstalledModule,
    *,
    timeout: float = 10,
    extra_project_roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    """How the installed module compares with the `[bmod] version` at its source."""
    update_source = installed.parsed.update_source
    if update_source.startswith("plugin:"):
        plugin = update_source.removeprefix("plugin:")
        return {
            "state": "plugin-managed",
            "plugin": plugin,
            "instruction": (
                f"this module ships inside the {plugin} plugin — update the "
                "plugin through its marketplace, not these files"
            ),
        }
    source = update_source
    try:
        source = source_file_location(project_root, update_source, installed.folder)
        source_version, pre_message, source_changelog = parse_source_record_details(
            source, read_source_file(source, update_source, timeout=timeout)
        )
    except Exception as error:
        return {"state": "could-not-check", "source": source, "reason": str(error)}
    state = version_state(installed.parsed.version, source_version)
    changelog = (
        module_changelog_url(update_source, source_changelog or installed.parsed.changelog_url)
        if state == "newer-available"
        else None
    )
    report: dict[str, object] = {
        "state": state,
        "source": source,
        "source_version": source_version,
        **(message_json("pre_install_message", pre_message) if state == "newer-available" else {}),
        **({"changelog_url": changelog} if changelog is not None else {}),
    }
    pinned = (
        pinned_ref(project_root, installed, extra_project_roots=extra_project_roots)
        if state == "newer-available"
        else None
    )
    if pinned is not None:
        # `npx skills update` keeps a pinned install on its ref, so it cannot apply the newer version.
        tag = f"v{source_version}" if pinned.startswith("v") else source_version
        # One command covers one scope: the skills that sit with the module record.
        global_install = is_global(installed.source, project_root, extra_project_roots=extra_project_roots)
        beside = (
            member.folder
            for member in installed.members
            if is_global(member.source, project_root, extra_project_roots=extra_project_roots) == global_install
        )
        # The source reads `main`, which carries `X-next` before tag `X` exists.
        released = (parse_orderable_semver(source_version) or (None, ()))[1] is None
        command = (
            install_command(
                update_source,
                *dict.fromkeys((installed.folder, *beside)),
                global_install=global_install,
                ref=tag,
            )
            if released
            else None
        )
        report.update(
            {
                "state": "pinned",
                "pinned_ref": pinned,
                "instruction": (
                    f"this module is pinned to {pinned}, which `npx skills update` keeps; "
                    + (
                        f"to move to {source_version}, add it again at the newer tag: {command}"
                        if command is not None
                        else f"to move to {source_version}, add it again from the module's source"
                        if released
                        else f"{source_version} is not tagged yet, so stay on {pinned} until it is released"
                    )
                ),
                **({"install": command} if command is not None else {}),
            }
        )
    return report


def pinned_ref(
    project_root: Path,
    installed: InstalledModule,
    *,
    extra_project_roots: tuple[Path, ...] = (),
) -> str | None:
    """The version tag the skills CLI lock holds for the module's record, when it was installed at one.

    A branch or commit ref is not a pin: `npx skills update` follows a branch and fetches it again.
    """
    try:
        lock = read_skills_lock(lock_path(project_root, installed.source, extra_project_roots=extra_project_roots))
    except Exception:
        return None
    entry = lock["skills"].get(installed.folder) if lock is not None else None
    if isinstance(entry, dict) and not same_repository(entry.get("source"), installed.parsed.update_source):
        return None
    ref = entry.get("ref") if isinstance(entry, dict) else None
    return ref if isinstance(ref, str) and SEMVER.fullmatch(ref.removeprefix("v")) else None


def same_repository(lock_source: object, update_source: str) -> bool:
    """Whether a lock entry came from the repository the module updates from; true when either side names none."""
    if not isinstance(lock_source, str) or not update_source.startswith("github:"):
        return True
    owner, repository, *_ = update_source.removeprefix("github:").split("/")
    shown = lock_source.strip().lower().removeprefix("https://github.com/").removesuffix("/").removesuffix(".git")
    return shown == f"{owner}/{repository}".lower()


def source_record_report(project_root: Path, update_source: str, folder: str) -> dict[str, object]:
    """The version and pre-install message of a module record at its source, before the module is added."""
    report: dict[str, object] = {"mode": "source-record", "folder": folder, "source": update_source}
    try:
        if SKILL_NAME.fullmatch(folder) is None:
            raise Exception(f"unsafe module record folder {folder!r}")
        validate_source(update_source, "source", Path("--source-record"))
        if update_source.startswith("plugin:"):
            raise Exception("a plugin source has no module record to read")
        source = source_file_location(project_root, update_source, folder)
        report["source"] = source
        version, pre_message = parse_source_record(source, read_source_file(source, update_source))
    except Exception as error:
        return {**report, "state": "could-not-check", "reason": str(error)}
    return {**report, "state": "read", "version": version, **message_json("pre_install_message", pre_message)}


def message_json(key: str, message: str) -> dict[str, str]:
    """An install message for a report; an empty one is left out, so it is never shown."""
    return {key: message} if message.strip() else {}


def source_file_location(project_root: Path, update_source: str, folder: str) -> str:
    quoted_folder = urllib.parse.quote(folder, safe="")
    quoted_name = urllib.parse.quote(MANIFEST_NAME, safe="")
    if update_source.startswith("file:"):
        root_text = update_source.removeprefix("file:")
        root = Path(root_text)
        if not root.is_absolute():
            root = project_root / root
        return str((root / folder / MANIFEST_NAME).resolve())
    if update_source.startswith("https://"):
        try:
            parsed = urllib.parse.urlsplit(update_source)
        except ValueError as error:
            raise Exception(f"invalid update_source {update_source!r}: {error}") from error
        return urllib.parse.urlunsplit(
            parsed._replace(path=(parsed.path.rstrip("/") + f"/{quoted_folder}/{quoted_name}"))
        )
    github = update_source.removeprefix("github:")
    owner, repository, *tree = github.split("/")
    # With no path the repo root is the skill, so its bmod.toml sits at the root.
    parts = (*tree, folder, MANIFEST_NAME) if tree else (MANIFEST_NAME,)
    path = "/".join(urllib.parse.quote(part, safe="") for part in parts)
    return (
        "https://raw.githubusercontent.com/"
        f"{urllib.parse.quote(owner, safe='')}/"
        f"{urllib.parse.quote(repository, safe='')}/main/{path}"
    )


def read_source_file(source: str, update_source: str, *, timeout: float = 10) -> bytes:
    if update_source.startswith("file:"):
        path = Path(source)
        try:
            raw = path.read_bytes()
        except OSError as error:
            raise Exception(f"cannot read source bmod file {path}: {error}") from error
    else:
        request = urllib.request.Request(
            source,
            headers={"Accept": "text/plain", "User-Agent": "bmad-status"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read(SOURCE_READ_LIMIT + 1)
        except (OSError, urllib.error.URLError) as error:
            raise Exception(f"cannot read source bmod file {source}: {error}") from error
    if len(raw) > SOURCE_READ_LIMIT:
        raise Exception(f"source bmod file {source} exceeds {SOURCE_READ_LIMIT} bytes")
    return raw


def parse_source_record_details(source: str, raw: bytes) -> tuple[str, str, str]:
    """The `[bmod]` version, pre-install message, and optional changelog URL of a source record."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeError as error:
        raise Exception(f"invalid source bmod file {source}: {error}") from error
    table = parse_toml(text, source).get("bmod")
    version = table.get("version") if isinstance(table, dict) else None
    if not isinstance(version, str) or not version.strip():
        raise Exception(f"source bmod file {source} field 'bmod.version' must be a non-empty string")
    # Lenient: bad optional metadata at the source must not hide a newer version.
    message = table.get("pre_install_message", "")
    changelog = table.get("changelog_url", "")
    return (
        version,
        message if isinstance(message, str) else "",
        changelog if isinstance(changelog, str) else "",
    )


def parse_source_record(source: str, raw: bytes) -> tuple[str, str]:
    """The `[bmod]` version and pre-install message of a source record, from the one fetch status makes."""
    version, message, _changelog = parse_source_record_details(source, raw)
    return version, message


def version_state(installed: str, source: str) -> str:
    comparison = compare_semver(installed, source)
    if comparison is None:
        return "differing-unordered"
    if comparison == 0:
        return "current"
    if comparison < 0:
        return "newer-available"
    return "ahead"


def declared_scripts_tree(scripts: tuple[tuple[PurePosixPath, bytes], ...]) -> PlainTree:
    by_path = {PurePosixPath(*relative.parts[1:]): content for relative, content in scripts}
    files = tuple(sorted(by_path.items(), key=lambda item: item[0].as_posix()))
    directories = {
        PurePosixPath(*relative.parts[:index])
        for relative, _content in files
        for index in range(1, len(relative.parts))
    }
    return PlainTree(tuple(sorted(directories, key=str)), files)


def _is_bytecode_artifact(relative: PurePosixPath) -> bool:
    return "__pycache__" in relative.parts or relative.suffix in (".pyc", ".pyo")


def read_plain_tree(root: Path) -> PlainTree:
    if not root.is_dir() or is_link(root):
        raise Exception(f"payload scripts are not a plain directory: {root}")
    directories: list[PurePosixPath] = []
    files: list[tuple[PurePosixPath, bytes]] = []
    try:
        entries = sorted(root.rglob("*"), key=lambda path: path.as_posix())
    except OSError as error:
        raise Exception(f"cannot inspect payload scripts {root}: {error}") from error
    for entry in entries:
        relative = PurePosixPath(entry.relative_to(root).as_posix())
        if _is_bytecode_artifact(relative):
            continue
        if is_link(entry):
            raise Exception(f"payload scripts contain a symlink: {entry}")
        if entry.is_dir():
            directories.append(relative)
            continue
        if not entry.is_file():
            raise Exception(f"payload scripts contain a non-file entry: {entry}")
        try:
            content = entry.read_bytes()
        except OSError as error:
            raise Exception(f"cannot read payload script {entry}: {error}") from error
        files.append((relative, content))
    return PlainTree(tuple(directories), tuple(files))


def shared_scripts_tree(src: Path) -> PlainTree:
    """Only the shared runtime scripts belong in `_bmad/scripts/`; installer and authoring tools stay in the skill."""
    tree = read_plain_tree(src)
    files = tuple(item for item in tree.files if len(item[0].parts) == 1 and item[0].name in SHARED_SCRIPTS)
    return PlainTree((), files)


def tree_matches(root: Path, expected: PlainTree) -> bool:
    if not expected.directories and not expected.files:
        return not present(root)
    if not root.is_dir() or is_link(root):
        return False
    try:
        actual = read_plain_tree(root)
    except Exception:
        return False
    return actual == expected


def tree_state(root: Path, expected: PlainTree) -> str:
    if not expected.directories and not expected.files:
        return "stale" if present(root) else "current"
    if not present(root):
        return "missing"
    return "current" if tree_matches(root, expected) else "stale"


def find_missing_defaults(
    modules: tuple[InstalledModule, ...],
    config: dict,
    project_root: Path,
) -> tuple[ConfigDefault, ...]:
    """Module defaults not yet recorded under `_bmad/config.toml`."""
    missing: list[ConfigDefault] = []
    config_file = project_root / "_bmad" / "config.toml"
    for installed in modules:
        for default in installed.defaults:
            path = ("modules", default.module, *default.key.split("."))
            if not has_path(config, path, config_file):
                resolved = (
                    default.value.replace("{directory_name}", project_root.name)
                    if isinstance(default.value, str)
                    else default.value
                )
                missing.append(default._replace(value=resolved))
    return tuple(missing)


def find_pending_questions(
    modules: tuple[InstalledModule, ...],
    config: dict,
    user_config: dict,
    project_root: Path,
) -> tuple[ConfigQuestion, ...]:
    """A team question is pending once per project, a user question once per person."""
    outer_root, outer_team, outer_user = _outer_workspace_layers(project_root)
    pending: list[ConfigQuestion] = []
    for installed in modules:
        for question in installed.questions:
            path = ("modules", question.module, *question.key.split("."))
            if question.scope == "user":
                answered = has_path(user_config, path, user_config_path(project_root)) or (
                    outer_root is not None and has_path(outer_user, path, user_config_path(outer_root))
                )
            else:
                answered = has_path(config, path, project_root / "_bmad" / "config.toml") or (
                    outer_root is not None and has_path(outer_team, path, outer_root / "_bmad" / "config.toml")
                )
            if not answered:
                pending.append(
                    question._replace(default=question.default.replace("{directory_name}", project_root.name))
                )
    return tuple(pending)


def has_path(data: object, path: tuple[str, ...], source: Path) -> bool:
    current = data
    for part in path:
        if not isinstance(current, dict):
            raise Exception(f"cannot inspect {'.'.join(path)}: parent value in {source} is not a table")
        if part not in current:
            return False
        current = current[part]
    return True


def load_module_answers(path: Path) -> dict[tuple[str, str], str]:
    if not path.is_file():
        raise Exception(f"missing file: {path}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise Exception(f"cannot parse module answers {path}: {error}") from error
    if not data:
        return {}
    if set(data) != {"modules"} or not isinstance(data["modules"], dict):
        raise Exception(f"--module-answers {path} must contain only module answer tables")
    answers: dict[tuple[str, str], str] = {}
    for module, values in data["modules"].items():
        if not isinstance(module, str) or not isinstance(values, dict):
            raise Exception(f"--module-answers {path} has an invalid module table")
        flatten_module_answers(path, module, values, (), answers)
    return answers


def flatten_module_answers(
    source: Path,
    module: str,
    values: dict,
    prefix: tuple[str, ...],
    answers: dict[tuple[str, str], str],
) -> None:
    for key, value in values.items():
        parts = (*prefix, str(key))
        if isinstance(value, dict):
            flatten_module_answers(source, module, value, parts, answers)
            continue
        dotted = ".".join(parts)
        if not isinstance(value, str):
            raise Exception(f"--module-answers {source} value modules.{module}.{dotted} must be a string")
        identifier = (module, dotted)
        if identifier in answers:
            raise Exception(f"--module-answers {source} defines modules.{module}.{dotted} more than once")
        answers[identifier] = value


def stored_module_answers(
    modules: tuple[InstalledModule, ...],
    config: dict,
    user_config: dict,
) -> dict[tuple[str, str], object]:
    """Current values for already-answered questions so retrying an interrupted --module-answers run stays valid."""
    saved: dict[tuple[str, str], object] = {}
    for installed in modules:
        for question in installed.questions:
            current: object = user_config if question.scope == "user" else config
            for part in ("modules", question.module, *question.key.split(".")):
                if not isinstance(current, dict) or part not in current:
                    break
                current = current[part]
            else:
                saved[(question.module, question.key)] = current
    return saved


def validate_module_answers(
    supplied: dict[tuple[str, str], str] | None,
    pending: tuple[ConfigQuestion, ...],
    *,
    source: Path | None = None,
    already_saved: dict[tuple[str, str], object] | None = None,
) -> dict[tuple[str, str], str]:
    answers = supplied or {}
    if source is not None:
        source_label = f"--module-answers {source}"
    elif supplied is None:
        source_label = "no --module-answers file"
    else:
        source_label = "in-process module answers"
    for identifier, value in answers.items():
        if (
            not isinstance(identifier, tuple)
            or len(identifier) != 2
            or not all(isinstance(part, str) for part in identifier)
            or not isinstance(value, str)
        ):
            raise Exception(f"{source_label} must map (module, key) pairs to strings")
    expected = {(question.module, question.key) for question in pending}
    saved = already_saved or {}
    extra = sorted(key for key in set(answers) - expected if not (key in saved and saved[key] == answers[key]))
    if extra:
        module, key = extra[0]
        raise Exception(f"{source_label} contains modules.{module}.{key}, which is not a pending question")
    missing = [question for question in pending if (question.module, question.key) not in answers]
    if missing and supplied is None:
        question = missing[0]
        raise Exception(
            f"pending question modules.{question.module}.{question.key} has no answer; "
            "pass --module-answers (run --list-config-questions first)"
        )
    if missing:
        question = missing[0]
        raise Exception(
            f"{source_label} is missing an answer for pending question "
            f"modules.{question.module}.{question.key}; run "
            "--list-config-questions first"
        )
    return answers


TABLE_HEADER = re.compile(r"\s*\[(?P<array>\[)?(?P<name>[^\[\]]+)\]\]?\s*(?:#.*)?\Z")


def text_with_answers(text: str | None, added: list[tuple[tuple[str, ...], object]], expected: dict) -> str:
    """The file's own text with the new answers added, so comments and layout survive.

    The result must parse to exactly the expected values. When it does not, or
    a table cannot be placed by text, the whole file is rendered instead.
    """
    if text is not None:
        try:
            for path, value in added:
                text = insert_answer(text, path, value)
            if tomllib.loads(text) == expected:
                return text
        except (ValueError, tomllib.TOMLDecodeError):
            pass
    return render_toml(expected)


def insert_answer(text: str, path: tuple[str, ...], value: object) -> str:
    table, leaf = path[:-1], path[-1]
    entry = f"{toml_key(leaf)} = {toml_value(value)}"
    lines = text.split("\n")
    headers = [(index, header_path(line)) for index, line in enumerate(lines) if TABLE_HEADER.match(line)]
    for position, (index, name) in enumerate(headers):
        if name != table:
            continue
        end = headers[position + 1][0] if position + 1 < len(headers) else len(lines)
        last = max(
            (row for row in range(index, end) if lines[row].strip() and not lines[row].lstrip().startswith("#")),
            default=index,
        )
        return "\n".join([*lines[: last + 1], entry, *lines[last + 1 :]])
    if lookup(tomllib.loads(text), table) is not _MISSING:
        raise ValueError(f"{'.'.join(table)} is not written as a table header")
    header = ".".join(toml_key(part) for part in table)
    separator = "" if not text or text.endswith("\n\n") else "\n" if text.endswith("\n") else "\n\n"
    return f"{text}{separator}[{header}]\n{entry}\n"


def header_path(line: str) -> tuple[str, ...] | None:
    match = TABLE_HEADER.match(line)
    if match is None or match.group("array"):
        return None
    try:
        data = tomllib.loads(f"{match.group('name')} = 1")
    except tomllib.TOMLDecodeError:
        return None
    parts: list[str] = []
    while isinstance(data, dict):
        ((key, data),) = data.items()
        parts.append(key)
    return tuple(parts)


def set_missing_value(
    data: dict,
    path: tuple[str, ...],
    value: object,
    source: Path,
) -> None:
    current = data
    for part in path[:-1]:
        child = current.get(part)
        if child is None:
            child = {}
            current[part] = child
        elif not isinstance(child, dict):
            dotted = ".".join(path)
            raise Exception(f"cannot add {dotted}: parent value in {source} is not a table")
        current = child
    leaf = path[-1]
    if leaf in current:
        raise Exception(f"refusing to overwrite existing {'.'.join(path)} in {source}")
    current[leaf] = value


def fill_team_config(text: str, project_root: Path) -> str:
    return text.replace("{directory_name}", project_root.name)


def _output_folder_details(config_text: str, project_root: Path) -> tuple[Path, bool]:
    """Return `(output_path, is_external)` from the highest-precedence layer setting `core.output_folder`."""
    outer_root, outer_team, outer_user = _outer_workspace_layers(project_root)
    layers: list[tuple[dict, bool]] = []
    if outer_root is not None and outer_team:
        layers.append((_anchor_layer_paths(outer_team, outer_root), True))
    layers.append((tomllib.loads(config_text), False))
    team_custom = project_root / "_bmad" / "custom" / "config.toml"
    try:
        has_team_custom = team_custom.is_file()
    except OSError:
        has_team_custom = False
    if has_team_custom:
        try:
            layers.append((parse_toml(team_custom.read_text(encoding="utf-8-sig"), team_custom), False))
        except OSError:
            pass
    if outer_root is not None and outer_user:
        layers.append((_anchor_layer_paths(outer_user, outer_root), True))
    local_user = project_root / "_bmad" / "custom" / "config.user.toml"
    try:
        local_user_present = present(local_user)
        has_local_user = local_user.is_file()
    except OSError:
        local_user_present = False
        has_local_user = False
    if has_local_user:
        try:
            layers.append((parse_toml(local_user.read_text(encoding="utf-8-sig"), local_user), False))
        except OSError:
            pass
    elif not local_user_present:
        fallback_user = worktree_fallback_user_config_path(project_root)
        if fallback_user is not None:
            layers.append((load_cross_boundary_toml(fallback_user), False))
    folder = ""
    is_external = False
    for layer, layer_external in layers:
        core = layer.get("core")
        value = core.get("output_folder") if isinstance(core, dict) else None
        if isinstance(value, str):
            folder = value
            is_external = layer_external
    path, fallback = resolve_output_folder(folder.strip() or "_bmad-output", project_root.resolve())
    return path, is_external or fallback


def output_folder(config_text: str, project_root: Path) -> Path:
    """Return the output folder from the last config layer that sets `core.output_folder`,
    resolving `{project-root}` as `render_skill` does: team config first, then
    `_bmad/custom/config.toml` and `_bmad/custom/config.user.toml` (or main-checkout fallback)."""
    return _output_folder_details(config_text, project_root)[0]


def materialize_bmad(
    project_root: Path,
    scripts_src: Path,
    config_text: str,
    module_trees: dict[str, PlainTree],
    *,
    user_config_text: str | None = None,
    custom_renames: tuple[tuple[str, str], ...] = (),
) -> None:
    bmad = project_root / "_bmad"
    project_root.mkdir(parents=True, exist_ok=True)

    def stage(root: Path) -> None:
        stage_bmad(
            root,
            scripts_src=scripts_src,
            config_text=config_text,
            module_trees=module_trees,
            user_config_text=user_config_text,
            custom_renames=custom_renames,
        )

    if bmad.exists():
        # Only what setup owns changes, in place: other sessions write memory, state, and renders under _bmad meanwhile.
        stage(bmad)
    else:
        build_beside(bmad, stage)


def build_beside(dest: Path, fill: Callable[[Path], None]) -> None:
    """Fill a new folder beside `dest`, then swap it in, so a failed copy leaves `dest` as it was."""
    # One attempt, not mkdtemp: on Windows, older Pythons' mkdtemp takes "access denied"
    # for a name collision and tries the next name, some two billion times. Setup
    # would hang in a folder it cannot write to instead of reporting the failure.
    staging = dest.with_name(f"{dest.name}.setup-{os.urandom(8).hex()}")
    staging.parent.mkdir(parents=True, exist_ok=True)
    staging.mkdir()
    try:
        fill(staging)
        if dest.is_file():
            unlink_force(dest)
        replace_dir(staging, dest)
    except BaseException:
        rmtree_force(staging, ignore_errors=True)
        raise


def replace_dir(src: Path, dest: Path) -> None:
    if not present(dest):
        src.rename(dest)
        return
    # Not mkdtemp: Windows refuses a rename onto an existing directory.
    backup = dest.with_name(f"{dest.name}.old-{os.urandom(8).hex()}")
    try:
        dest.rename(backup)
    except PermissionError as error:
        if not WINDOWS:
            raise
        # Windows refuses to move a folder while any process uses something inside it; a missing rename
        # permission raises the same error, so both causes are named.
        raise Exception(
            f"cannot replace {dest}: a file or folder inside it may be in use, such as a terminal or editor open "
            f"there; close it and run setup again, or check that you may rename {dest} ({error})"
        ) from error
    try:
        src.rename(dest)
    except Exception:
        backup.rename(dest)
        raise
    try:
        rmtree_force(backup)
    except OSError as error:
        raise Exception(f"{dest} was updated, but old backup {backup} could not be removed: {error}") from error


def stage_bmad(
    staging: Path,
    *,
    scripts_src: Path,
    config_text: str,
    module_trees: dict[str, PlainTree],
    user_config_text: str | None,
    custom_renames: tuple[tuple[str, str], ...] = (),
) -> None:
    # Scripts and directories first: a failed copy or mkdir leaves config and answers untouched for retries.
    ensure_scripts(staging / "scripts", scripts_src)
    for code, tree in module_trees.items():
        ensure_plain_tree(staging / code / "scripts", tree)
    render = staging / "render"
    ensure_dir(render)
    render_gitignore = render / ".gitignore"
    if render.is_dir() and not is_link(render) and not present(render_gitignore):
        write_text(render_gitignore, RENDER_GITIGNORE)
    custom = staging / "custom"
    ensure_dir(custom)
    custom_ready = not is_link(custom) and custom.is_dir()
    if custom_ready:
        gitignore = custom / ".gitignore"
        if not present(gitignore):
            write_text(gitignore, CUSTOM_GITIGNORE)
    ensure_file(staging / "config.toml", config_text)
    if not custom_ready:
        return
    if user_config_text is not None:
        write_force(custom / "config.user.toml", user_config_text, private=True)
    for old, new in custom_renames:
        (custom / old).rename(custom / new)


def ensure_scripts(dest: Path, src: Path) -> None:
    source = shared_scripts_tree(src)
    if tree_matches(dest, source):
        return

    def fill(staging: Path) -> None:
        for relative in source.directories:
            staging.joinpath(*relative.parts).mkdir(parents=True, exist_ok=True)
        for relative, _content in source.files:
            target = staging.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src.joinpath(*relative.parts), target)
            os.chmod(target, target.stat().st_mode | stat.S_IWUSR)

    build_beside(dest, fill)


def ensure_plain_tree(dest: Path, source: PlainTree) -> None:
    if not source.directories and not source.files:
        if is_link(dest) or dest.is_file():
            unlink_force(dest)
        elif dest.exists():
            rmtree_force(dest)
        if dest.parent.is_dir() and not is_link(dest.parent) and not any(dest.parent.iterdir()):
            dest.parent.rmdir()
        return
    if tree_matches(dest, source):
        return

    def fill(staging: Path) -> None:
        for relative in source.directories:
            staging.joinpath(*relative.parts).mkdir(parents=True, exist_ok=True)
        for relative, content in source.files:
            target = staging.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)

    build_beside(dest, fill)


def write_text(path: Path, content: str) -> None:
    """Write a small file setup creates, LF on every platform; `Path.write_text` would use the platform's ending."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = content if content.endswith("\n") else content + "\n"
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def write_force(path: Path, content: str, *, ensure_newline: bool = True, private: bool = False) -> None:
    """Write text, clearing a read-only flag on an existing regular file if needed; never chmods links. An existing
    file keeps its line endings and byte-order mark (see `encode_like`); a new one is LF on every platform."""
    text = content if (not ensure_newline or content.endswith("\n")) else content + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = encode_like(text, path.read_bytes() if path.is_file() and not is_link(path) else None)
    if is_link(path):
        path.write_bytes(data)
        return
    # Written beside, then renamed over: other sessions read these config files while setup runs.
    existing_mode = os.lstat(path).st_mode if path.is_file() else None
    with staging_path(path, private=private) as tmp:
        open_mode = 0o600 if (private or existing_mode is not None) else 0o666
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), open_mode)
        fd_owned = False
        try:
            if not WINDOWS:
                if existing_mode is not None:
                    os.fchmod(fd, stat.S_IMODE(existing_mode) | stat.S_IWUSR)
                elif private:
                    os.fchmod(fd, 0o600)
            fd_owned = True
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.replace(tmp, path)
            except PermissionError:
                if not WINDOWS or existing_mode is None:
                    raise
                os.chmod(path, existing_mode | stat.S_IWRITE)  # Windows refuses to replace a read-only file
                os.replace(tmp, path)
        except BaseException:
            if not fd_owned:
                with contextlib.suppress(OSError):
                    os.close(fd)
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)
            raise


def encode_like(text: str, old: bytes | None) -> bytes:
    """Text as the file held it: CRLF when most of its old lines ended so, a byte-order mark kept when it had one,
    LF for a new file on every platform."""
    # A caller that read the file as plain utf-8 still holds its mark; it is added back once, from the old bytes.
    data = text.removeprefix("\ufeff").replace("\r\n", "\n").encode("utf-8")
    crlf = old.count(b"\r\n") if old else 0
    if crlf and crlf > old.count(b"\n") - crlf:
        data = data.replace(b"\n", b"\r\n")
    if old and old.startswith(b"\xef\xbb\xbf"):
        data = b"\xef\xbb\xbf" + data
    return data


def ensure_file(path: Path, content: str) -> None:
    if is_link(path):
        unlink_force(path)
    elif path.is_file():
        # utf-8-sig, as every config reader: PowerShell 5.1 and some editors save a byte-order mark.
        existing = path.read_text(encoding="utf-8-sig")
        filled = fill_toml(existing, content)
        if filled == existing:
            return
        content = filled
    elif path.exists():
        rmtree_force(path)
    write_force(path, content)


def ensure_dir(path: Path) -> None:
    if not is_link(path) and not path.exists():
        path.mkdir(parents=True)


def toml_string(value: str) -> str:
    replacements = {
        "\\": "\\\\",
        '"': '\\"',
        "\b": "\\b",
        "\t": "\\t",
        "\n": "\\n",
        "\f": "\\f",
        "\r": "\\r",
    }
    escaped = "".join(replacements.get(character, toml_control(character)) for character in value)
    return f'"{escaped}"'


def toml_control(value: str) -> str:
    codepoint = ord(value)
    if codepoint < 0x20 or codepoint == 0x7F:
        return f"\\u{codepoint:04X}"
    return value


def toml_key(key: str) -> str:
    if key and key.isascii() and key[0].isalpha() and all(c.isalnum() or c in "-_" for c in key):
        return key
    return toml_string(key)


def toml_value(value: object) -> str:
    if isinstance(value, str):
        return toml_string(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(value)
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if value is None:
        return '""'
    if isinstance(value, list):
        return "[ " + ", ".join(toml_value(item) for item in value) + " ]"
    if isinstance(value, dict):
        rendered = ", ".join(f"{toml_key(str(key))} = {toml_value(item)}" for key, item in value.items())
        return "{ " + rendered + " }"
    return toml_string(str(value))


def fill_keep(template: object, existing: object) -> object:
    if isinstance(template, dict) and isinstance(existing, dict):
        result = dict(template)
        for key, value in existing.items():
            result[key] = fill_keep(result[key], value) if key in result else value
        return result
    return existing


def render_toml(data: dict) -> str:
    lines: list[str] = []

    def emit_scalars(table: dict) -> None:
        for key, value in table.items():
            if not isinstance(value, dict):
                lines.append(f"{toml_key(str(key))} = {toml_value(value)}")

    def emit_tables(table: dict, prefix: tuple[str, ...]) -> None:
        for key, value in table.items():
            if not isinstance(value, dict):
                continue
            header = (*prefix, str(key))
            scalars = any(not isinstance(item, dict) for item in value.values())
            nested = any(isinstance(item, dict) for item in value.values())
            if scalars or not nested:
                if lines:
                    lines.append("")
                lines.append(f"[{'.'.join(toml_key(part) for part in header)}]")
                emit_scalars(value)
            emit_tables(value, header)

    emit_scalars(data)
    emit_tables(data, ())
    return "\n".join(lines) + "\n"


def fill_toml(existing_text: str, template_text: str) -> str:
    try:
        existing = tomllib.loads(existing_text)
        template = tomllib.loads(template_text)
    except tomllib.TOMLDecodeError as error:
        raise Exception(f"cannot merge malformed TOML: {error}") from error
    if not isinstance(existing, dict) or not isinstance(template, dict):
        return template_text
    merged = fill_keep(template, existing)
    if merged == existing:
        return existing_text
    if merged == template:
        return template_text
    return render_toml(merged)


def cli() -> int:
    try:
        return main()
    except PermissionError as error:
        msg = " ".join(str(error).splitlines())
        read_only = any(flag in sys.argv[1:] for flag in ("--status", "--list-config-questions", "--source-record"))
        if read_only:
            sys.stderr.write(f"error: permission denied reading: {msg}\n")
        else:
            sys.stderr.write(
                f"error: permission denied writing: {msg}; pass --project-root pointing to a writable project directory\n"
            )
        return 1
    except Exception as error:
        sys.stderr.write(f"error: {error}\n")
        return 1


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(cli())
