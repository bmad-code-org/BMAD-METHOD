# /// script
# requires-python = ">=3.11"
# ///
"""Shared strict TOML loading, project layer resolution, and core config helpers."""

from __future__ import annotations

import contextlib
import copy
import fnmatch
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import tempfile
import tomllib
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a present configuration layer cannot be used safely."""


_KEYED_MERGE_FIELDS = ("code", "id")
RESERVED_CUSTOM_FILES = frozenset(
    {"config.toml", "config.user.toml", "bmad-state.user.toml", "rules.toml", "rules.user.toml"}
)
CUSTOM_RULES_FILES = ("rules.toml", "rules.user.toml")
DEFAULT_SKILL_ROOT_CANDIDATES = (
    ".agents/skills",
    ".claude/skills",
    ".agent/skills",
    ".cline/skills",
    ".codex/skills",
    ".cursor/skills",
    ".windsurf/skills",
    ".bob/skills",
    ".adal/skills",
    "skills",
)
HOME_SKILL_ROOT_CANDIDATES = (
    ".agents/skills",
    ".claude/skills",
    ".agent/skills",
    ".cline/skills",
    ".codex/skills",
    ".cursor/skills",
    ".windsurf/skills",
    ".bob/skills",
    ".adal/skills",
)
LANGUAGE_KEYS = ("communication_language", "document_output_language")
_CORE_CONFIG_KEYS = frozenset(
    {
        *LANGUAGE_KEYS,
        "working_preferences",
        "project_name",
        "output_folder",
        "active_initiative",
        "projections",
        "standalone",
        "models",
        "capabilities",
        "tooling",
        "knowledge_sources",
        "artifact_destinations",
    }
)
_STRING_LIST_CUSTOM_KEYS = frozenset(
    {
        "persistent_facts",
        "activation_steps_prepend",
        "activation_steps_append",
        "principles",
        "on_complete",
        "template_libraries",
    }
)
_SKIP = object()
_FILE_REF_RE = re.compile(r'(?:^|\s)file:(?:"([^"]+)"|([^\s,;\'")]+))')
_RULE_ENTRY_FIELDS = frozenset({"id", "match", "surface", "agent", "workflow"})
_RULE_SURFACES = ("agent", "workflow")
MODEL_TIERS = ("quick", "standard", "deep", "router")
_CAPABILITY_KEYS = frozenset({"subagents", "inline_visuals", "computer_use", "browser_interaction"})
KNOWLEDGE_SOURCE_KINDS = ("mcp", "cli", "path", "url")
KNOWLEDGE_SOURCE_MODES = ("active", "disabled")
ARTIFACT_DESTINATION_KINDS = ("mcp", "cli", "path", "host")
ARTIFACT_DESTINATION_MODES = ("ask", "manual", "auto", "disabled")
ARTIFACT_DESTINATION_FORMATS = ("markdown", "html", "both")
_KNOWLEDGE_SOURCE_FIELDS = frozenset({"kind", "target", "tool", "scope", "guidance", "mode"})
_ARTIFACT_DESTINATION_FIELDS = frozenset({"kind", "target", "for", "tool", "format", "mode", "guidance"})
_ENTRY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*\Z")
_HARNESS_SLUG_RE = re.compile(r"[^a-z0-9]+")
_PATH_KEY_EXACT = frozenset({"output_folder", "template_libraries", "design_system"})
_PATH_KEY_SUFFIXES = ("_folder", "_folders", "_dir", "_dirs", "_path", "_paths", "_file", "_files", "_guide")


def _safe_exists(path: Path) -> bool:
    try:
        return path.exists()
    except OSError:
        return False


def _safe_is_symlink(path: Path) -> bool:
    try:
        return path.is_symlink()
    except OSError:
        return False


def _safe_is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


def _safe_is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _safe_resolve(path: Path) -> Path | None:
    try:
        return path.resolve()
    except OSError:
        return None


def _first_nonempty_line(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def _find_worktree_roots(start: Path | None = None) -> tuple[Path, Path] | None:
    """Resolve `(worktree_root, main_root)` for a linked git worktree via `.git` -> `gitdir` -> `commondir`."""
    try:
        base = Path.cwd() if start is None else start
    except OSError:
        return None
    current = _safe_resolve(base)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent

    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_is_dir(git_entry):
            return None
        if not _safe_is_file(git_entry):
            continue
        first_line = _first_nonempty_line(git_entry)
        if not first_line or not first_line.startswith("gitdir:"):
            continue
        raw_gitdir = first_line[len("gitdir:") :].strip()
        if not raw_gitdir:
            continue
        gitdir_candidate = Path(raw_gitdir)
        if not gitdir_candidate.is_absolute():
            gitdir_candidate = candidate / gitdir_candidate
        gitdir = _safe_resolve(gitdir_candidate)
        if gitdir is None:
            continue
        commondir_file = gitdir / "commondir"
        if not _safe_is_file(commondir_file):
            # Submodules use a `.git` gitfile without `commondir`; keep walking upward.
            continue
        raw_common = _first_nonempty_line(commondir_file)
        if not raw_common:
            continue
        common_candidate = Path(raw_common)
        if not common_candidate.is_absolute():
            common_candidate = gitdir / common_candidate
        common = _safe_resolve(common_candidate)
        if common is None or not _safe_is_dir(common):
            continue
        return candidate, common.parent
    return None


def find_worktree_root(start: Path | None = None) -> Path | None:
    """Return the linked git worktree root containing `start`, or `None` if not in a linked worktree."""
    roots = _find_worktree_roots(start)
    return roots[0] if roots is not None else None


def find_worktree_boundary(start: Path | None = None) -> Path | None:
    """Return the enclosing linked-worktree root even when `.git` or `commondir` metadata is unreadable."""
    try:
        base = Path.cwd() if start is None else start
    except OSError:
        return None
    current = _safe_resolve(base)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent

    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_is_dir(git_entry):
            return None
        try:
            st = git_entry.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            return candidate
        if not (stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode)):
            continue
        first_line = _first_nonempty_line(git_entry)
        if first_line is None:
            return candidate
        if not first_line.startswith("gitdir:"):
            continue
        raw_gitdir = first_line[len("gitdir:") :].strip()
        if not raw_gitdir:
            return candidate
        gitdir_candidate = Path(raw_gitdir)
        if not gitdir_candidate.is_absolute():
            gitdir_candidate = candidate / gitdir_candidate
        gitdir = _safe_resolve(gitdir_candidate)
        if gitdir is None or not _safe_is_dir(gitdir):
            return candidate
        commondir_file = gitdir / "commondir"
        try:
            commondir_file.lstat()
        except FileNotFoundError:
            # Submodules use a `.git` gitfile whose readable `gitdir` has no `commondir`.
            continue
        except OSError:
            return candidate
        return candidate
    return None


def find_worktree_main_root(start: Path | None = None) -> Path | None:
    """Resolve the main repository/workspace root for a linked git worktree via `.git` -> `gitdir` -> `commondir`.

    Pure filesystem lookup (zero `git` subprocesses, zero home-directory config access). Cleanly skips
    git submodules (whose `gitdir` lacks a `commondir` file) and hostile/unreadable boundaries.
    Returns `None` for normal checkouts (`.git` directory) and non-git directories.
    """
    roots = _find_worktree_roots(start)
    return roots[1] if roots is not None else None


def _worktree_counterpart_root(resolved_root: Path) -> Path | None:
    """Map a resolved project root inside a linked worktree to its counterpart path in the main checkout."""
    roots = _find_worktree_roots(resolved_root)
    if roots is None:
        return None
    worktree_root, main_root = roots
    try:
        rel_sub = resolved_root.relative_to(worktree_root)
    except ValueError:
        return None
    counterpart = main_root / rel_sub if rel_sub.parts else main_root
    return None if counterpart == resolved_root else counterpart


def _holds_checkout(main_root: Path) -> bool:
    """True when `main_root` is a repository's own working tree, not the folder holding a bare repository."""
    git_dir = main_root / ".git"
    bare = _read_raw_git_config_bmad_workspace(git_dir / "config", "core", "bare")
    return _safe_is_dir(git_dir) and (bare is None or bare.lower() not in ("", "true", "yes", "on", "1"))


def find_local_bmad_root(start: Path | None = None, *, stop_at: Path | None = None) -> Path | None:
    """Phase 1 only: walk up `(start, *start.parents)` looking for `_bmad/`, stopping at `stop_at` if given."""
    try:
        base = Path.cwd() if start is None else start
    except OSError:
        return None
    current = _safe_resolve(base)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    boundary = _safe_resolve(stop_at) if stop_at is not None else None
    for candidate in (current, *current.parents):
        if _safe_is_dir(candidate / "_bmad"):
            return candidate
        if boundary is not None and candidate == boundary:
            break
    return None


def find_git_repo_root(start: Path | None = None) -> Path | None:
    """Return the nearest ancestor directory holding a `.git` directory or file."""
    try:
        base = Path.cwd() if start is None else start
    except OSError:
        return None
    current = _safe_resolve(base)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_exists(git_entry) or _safe_is_symlink(git_entry):
            return candidate
    return None


def _logical_git_config_lines(text: str) -> list[str]:
    """Join backslash-continued git-config lines while keeping `#`/`;` comments unjoined."""
    logical: list[str] = []
    pending: list[str] = []
    in_quotes = False
    for raw_line in text.splitlines():
        line = raw_line[:-1] if raw_line.endswith("\r") else raw_line
        in_comment = False
        escaped_eol = False
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if in_quotes:
                if ch == "\\":
                    if i + 1 < n:
                        i += 2
                        continue
                    escaped_eol = True
                    break
                if ch == '"':
                    in_quotes = False
                i += 1
                continue
            if ch in ("#", ";"):
                in_comment = True
                break
            if ch == '"':
                in_quotes = True
                i += 1
                continue
            if ch == "\\":
                if i + 1 < n:
                    i += 2
                    continue
                escaped_eol = True
                break
            i += 1
        if escaped_eol and not in_comment:
            pending.append(line[:-1])
            continue
        pending.append(line)
        logical.append("".join(pending))
        pending.clear()
        in_quotes = False
    if pending:
        logical.append("".join(pending))
    return logical


def _strip_git_config_inline_comment_and_unquote(raw: str) -> str:
    """Decode a git-config value, preserving quoted spaces and escapes in/outside quotes."""
    out: list[str] = []
    escapes = {"n": "\n", "t": "\t", "b": "\b"}
    in_quotes = False
    seen_content = False
    last_significant = 0
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if in_quotes:
            if ch == "\\" and i + 1 < n:
                nxt = raw[i + 1]
                out.append(escapes.get(nxt, nxt))
                i += 2
            elif ch == '"':
                in_quotes = False
                i += 1
            else:
                out.append(ch)
                i += 1
            seen_content = True
            last_significant = len(out)
            continue
        if ch in ("#", ";"):
            break
        if ch == '"':
            in_quotes = True
            seen_content = True
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            nxt = raw[i + 1]
            out.append(escapes.get(nxt, nxt))
            seen_content = True
            last_significant = len(out)
            i += 2
            continue
        if ch in (" ", "\t"):
            if seen_content:
                out.append(ch)
            i += 1
            continue
        out.append(ch)
        seen_content = True
        last_significant = len(out)
        i += 1
    return "".join(out[:last_significant])


def _read_raw_git_config_bmad_workspace(config_path: Path, section: str = "bmad", key: str = "workspace") -> str | None:
    """Pure-Python INI reader for one local git config value, `[bmad] workspace` by default (no subprocesses)."""
    if not _safe_is_file(config_path):
        return None
    try:
        text = config_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None
    in_bmad = False
    found: str | None = None
    for raw_line in _logical_git_config_lines(text):
        stripped = raw_line.strip()
        if not stripped or stripped[0] in ("#", ";"):
            continue
        if stripped.startswith("["):
            end = stripped.find("]")
            if end == -1:
                in_bmad = False
                continue
            header = stripped[1:end].strip()
            in_bmad = header.lower() == section
            # Handle optional `[bmad] workspace = ...` trailing assignment on the header line cleanly.
            remainder = stripped[end + 1 :].strip()
            if not remainder or remainder[0] in ("#", ";"):
                continue
            stripped = remainder
        if not in_bmad:
            continue
        if "=" in stripped:
            key_part, val_part = stripped.split("=", 1)
            if key_part.strip().lower() != key:
                continue
            found = _strip_git_config_inline_comment_and_unquote(val_part)
            continue
        bare_key = stripped.split("#", 1)[0].split(";", 1)[0].strip().lower()
        if bare_key == key:
            found = ""
    return found


def _find_git_common_dir(start: Path | None = None) -> tuple[Path, Path] | None:
    """Return `(repo_root, common_git_dir)` for standard repos, linked worktrees, or linked submodules."""
    try:
        base = Path.cwd() if start is None else start
    except OSError:
        return None
    current = _safe_resolve(base)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent

    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_is_dir(git_entry):
            resolved_git = _safe_resolve(git_entry)
            return (candidate, resolved_git) if resolved_git is not None else None
        if not _safe_is_file(git_entry):
            continue
        first_line = _first_nonempty_line(git_entry)
        if not first_line or not first_line.startswith("gitdir:"):
            continue
        raw_gitdir = first_line[len("gitdir:") :].strip()
        if not raw_gitdir:
            continue
        gitdir_candidate = Path(raw_gitdir)
        if not gitdir_candidate.is_absolute():
            gitdir_candidate = candidate / gitdir_candidate
        gitdir = _safe_resolve(gitdir_candidate)
        if gitdir is None:
            continue
        commondir_file = gitdir / "commondir"
        if _safe_is_file(commondir_file):
            raw_common = _first_nonempty_line(commondir_file)
            if not raw_common:
                continue
            common_candidate = Path(raw_common)
            if not common_candidate.is_absolute():
                common_candidate = gitdir / common_candidate
            common = _safe_resolve(common_candidate)
            if common is not None and _safe_is_dir(common):
                return candidate, common
            continue
        if _read_raw_git_config_bmad_workspace(gitdir / "config") is not None:
            return candidate, gitdir
    return None


def _resolve_workspace_link(start: Path | None = None) -> tuple[Path | None, dict[str, Any] | None]:
    """Resolve `git config bmad.workspace` from the repository's common git config without spawning git."""
    git_info = _find_git_common_dir(start)
    if git_info is None:
        return None, None
    _repo_root, common_git_dir = git_info
    config_path = common_git_dir / "config"
    raw = _read_raw_git_config_bmad_workspace(config_path)
    if raw is None:
        return None, None
    if not raw or "\x00" in raw or "\n" in raw or "\r" in raw:
        return None, {"status": "invalid", "raw": raw, "config": str(config_path)}

    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = common_git_dir.parent / candidate
    resolved = _safe_resolve(candidate)
    target = resolved if resolved is not None else Path(os.path.normpath(str(candidate)))

    try:
        st = target.stat()
    except FileNotFoundError:
        return None, {"status": "missing", "raw": raw, "resolved": str(target), "config": str(config_path)}
    except OSError as error:
        return None, {
            "status": "unreadable",
            "raw": raw,
            "resolved": str(target),
            "config": str(config_path),
            "error": str(error),
        }
    if not stat.S_ISDIR(st.st_mode):
        return None, {"status": "not_dir", "raw": raw, "resolved": str(target), "config": str(config_path)}

    if target.name == "_bmad":
        ws_root = target.parent
        bmad_dir = target
    else:
        ws_root = target
        bmad_dir = ws_root / "_bmad"

    try:
        bmad_st = bmad_dir.stat()
    except FileNotFoundError:
        return None, {
            "status": "missing_bmad",
            "raw": raw,
            "resolved": str(ws_root),
            "config": str(config_path),
        }
    except OSError as error:
        return None, {
            "status": "unreadable",
            "raw": raw,
            "resolved": str(ws_root),
            "config": str(config_path),
            "error": str(error),
        }
    if not stat.S_ISDIR(bmad_st.st_mode):
        return None, {"status": "missing_bmad", "raw": raw, "resolved": str(ws_root), "config": str(config_path)}

    final_root = _safe_resolve(ws_root) or ws_root
    return final_root, {"status": "ok", "raw": raw, "resolved": str(final_root), "config": str(config_path)}


def find_linked_workspace_root(start: Path | None = None) -> Path | None:
    """Return the linked BMad workspace root from local `git config bmad.workspace`, if valid."""
    ws_root, _diag = _resolve_workspace_link(start)
    return ws_root


def workspace_link_diagnostics(start: Path | None = None) -> dict[str, Any] | None:
    """Return status metadata for local `git config bmad.workspace`, or `None` when unconfigured."""
    _ws_root, diag = _resolve_workspace_link(start)
    return diag


def find_project_root(
    start: Path | None = None,
    *,
    fallback_to_git: bool = False,
    include_workspace: bool = True,
) -> Path | None:
    """Three-phase `_bmad/` discovery: cwd walk-up, linked-worktree `commondir`, then `bmad.workspace`."""
    try:
        base = Path.cwd() if start is None else start
    except OSError:
        return None
    current = _safe_resolve(base)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent

    stop_at = (find_worktree_boundary(current) or find_git_repo_root(current)) if not include_workspace else None
    git_root: Path | None = None
    for candidate in (current, *current.parents):
        if _safe_is_dir(candidate / "_bmad"):
            return candidate
        if fallback_to_git and git_root is None and _safe_exists(candidate / ".git"):
            git_root = candidate
        if stop_at is not None and candidate == stop_at:
            break

    roots = _find_worktree_roots(current)
    if roots is not None:
        wt_root, main_root = roots
        try:
            rel_sub = current.relative_to(wt_root)
        except ValueError:
            rel_sub = Path()
        search_start = (main_root / rel_sub) if rel_sub.parts else main_root
        for candidate in (search_start, *search_start.parents):
            if _safe_is_dir(candidate / "_bmad"):
                return candidate
            if not include_workspace and candidate == main_root:
                break

    if include_workspace:
        linked_ws = find_linked_workspace_root(current)
        if linked_ws is not None:
            return linked_ws

    return git_root if fallback_to_git else None


def find_outer_workspace_root(project_root: Path, *, fallback_start: Path | None = None) -> Path | None:
    """Return the outer workspace `_bmad/` root inherited by `project_root`, or `None`."""
    resolved = _safe_resolve(project_root)
    if resolved is None:
        return None
    outer = _outer_workspace_candidate(resolved, fallback_start)
    if outer and _safe_is_dir(resolved / "_bmad") and is_standalone(resolved):
        return None
    return outer


def _outer_workspace_candidate(resolved: Path, fallback_start: Path | None) -> Path | None:
    linked = find_linked_workspace_root(resolved) or (
        find_linked_workspace_root(fallback_start) if fallback_start is not None else None
    )
    if linked is not None and linked != resolved:
        return linked
    roots = _find_worktree_roots(resolved)
    nested = roots is not None and _holds_checkout(roots[1]) and roots[0].is_relative_to(roots[1])
    for parent in resolved.parents:
        # A worktree nested in its main checkout: that checkout is the same repository, not a workspace around it.
        if nested and parent.is_relative_to(roots[1]) and not parent.is_relative_to(roots[0]):
            continue
        if _safe_is_dir(parent / "_bmad"):
            return parent
    counterpart = _worktree_counterpart_root(resolved)
    if counterpart is not None:
        for parent in counterpart.parents:
            if _safe_is_dir(parent / "_bmad"):
                return parent
    return None


def is_standalone(project_root: Path) -> bool:
    """Return True when `core.standalone = true` is set in central config layers for `project_root`."""
    bmad_dir = project_root / "_bmad"
    merged = merge_layers(
        (
            load_toml(bmad_dir / "config.toml"),
            load_toml(project_team_config_path(project_root)),
            _user_layer_for_root(project_root),
        )
    )
    core = merged.get("core")
    return isinstance(core, dict) and core.get("standalone") is True


def find_bmad_roots(start: Path | None = None, *, include_workspace: bool = True) -> tuple[Path, ...]:
    """Return ordered `_bmad/` roots (`(workspace_root, repo_root)` or `(single_root,)` or `()`)."""
    inner = find_project_root(start, include_workspace=include_workspace)
    if inner is None:
        return ()
    if not include_workspace:
        return (inner,)
    outer = find_outer_workspace_root(inner, fallback_start=start)
    if outer is not None and outer != inner:
        return (outer, inner)
    return (inner,)


def _extract_project_relative(raw: str) -> str | None:
    """Extract a project-relative path suffix when `raw` is relative or `{project-root}/...`."""
    cleaned = raw.strip()
    if not cleaned or "\n" in cleaned or "\r" in cleaned or "\x00" in cleaned or cleaned.startswith("~"):
        return None
    if cleaned.startswith("{project-root}"):
        rest = cleaned[len("{project-root}") :]
        if not rest:
            return None
        if rest[0] == "/" or (os.sep != "/" and rest[0] == os.sep):
            rel = rest[1:]
            if not rel or "{project-root}" in rel or Path(rel).is_absolute():
                return None
            return rel
        return None
    if "{project-root}" in cleaned or Path(cleaned).is_absolute():
        return None
    return cleaned


def _is_path_key(key: str) -> bool:
    return key in _PATH_KEY_EXACT or key.endswith(_PATH_KEY_SUFFIXES)


def is_path_field(
    path_parts: tuple[str, ...],
    parent_table: dict[str, Any] | None = None,
    *,
    inherited_kind: str | None = None,
) -> bool:
    """Return True when the scalar/list field addressed by `path_parts` holds filesystem paths."""
    if not path_parts:
        return False
    if (
        len(path_parts) == 4
        and path_parts[:2] in (("core", "knowledge_sources"), ("core", "artifact_destinations"))
        and path_parts[3] == "target"
    ):
        kind = parent_table.get("kind") if isinstance(parent_table, dict) and "kind" in parent_table else inherited_kind
        return kind == "path"
    return _is_path_key(path_parts[-1])


def resolve_worktree_path_fallback(raw: str, project_root: Path) -> Path | None:
    """If a relative path leaving `project_root` is missing at a linked worktree, resolve against main checkout."""
    rel = _extract_project_relative(raw)
    if not rel:
        return None
    resolved_root = _safe_resolve(project_root)
    if resolved_root is None:
        return None
    try:
        primary = Path(os.path.realpath(resolved_root / rel))
    except OSError:
        primary = Path(os.path.normpath(str(resolved_root / rel)))
    if primary.is_relative_to(resolved_root):
        return None
    if _safe_exists(primary):
        return None
    counterpart = _worktree_counterpart_root(resolved_root)
    if counterpart is None:
        return None
    fallback = _safe_resolve(counterpart / rel)
    if fallback is None:
        return None
    return fallback if _safe_exists(fallback) else None


def _output_setting(raw: str) -> str:
    """Keep ordinary relative paths portable in config and rendered instructions."""
    value = raw.strip()
    return expand_config_path(value) if value.startswith("~") else value


def resolve_output_folder(raw: str, project_root: Path) -> tuple[Path, bool]:
    """Return the output path and whether setup must leave a main-checkout fallback alone."""
    value = _output_setting(raw)
    fallback = resolve_worktree_path_fallback(value, project_root)
    if fallback is not None:
        return fallback, True
    # Keep '..' until filesystem resolution so a preceding link is followed first.
    return project_root / value.replace("{project-root}", project_root.as_posix()), False


def apply_worktree_path_fallbacks(value: Any, project_root: Path) -> Any:
    """Resolve missing worktree-escaping relative paths on path-valued fields against the linked main checkout."""
    resolved_root = _safe_resolve(project_root)
    if resolved_root is None:
        return value
    if _worktree_counterpart_root(resolved_root) is None:
        return value

    def _walk(node: Any, path: tuple[str, ...] = (), *, is_path: bool = False) -> Any:
        if isinstance(node, dict):
            out: dict[str, Any] = {}
            for k, v in node.items():
                child_path = (*path, k)
                out[k] = _walk(v, child_path, is_path=is_path_field(child_path, node))
            return out
        if isinstance(node, list):
            return [_walk(item, path, is_path=is_path) for item in node]
        if isinstance(node, str) and is_path:
            fallback = resolve_worktree_path_fallback(node, resolved_root)
            if fallback is not None:
                return fallback.as_posix()
        return node

    return _walk(value)


def project_team_config_path(project_root: Path) -> Path:
    """Return the project-local committed team override central config path."""
    return project_root / "_bmad" / "custom" / "config.toml"


def project_user_config_path(project_root: Path) -> Path:
    """Return the project-local personal central config path."""
    return project_root / "_bmad" / "custom" / "config.user.toml"


@contextlib.contextmanager
def config_lock(target: Path, seed: Path | None = None) -> Iterator[None]:
    """Keep an inherited seed stable until the local copy is published."""
    paths = {target.resolve()}
    if seed is not None:
        paths.add(seed.resolve())
    with contextlib.ExitStack() as stack:
        for path in sorted(paths):
            stack.enter_context(_lock_config_file(path))
        yield


@contextlib.contextmanager
def _lock_config_file(target: Path) -> Iterator[None]:
    """Hold an advisory lock in the system temp dir keyed by target path across read-merge-replace."""
    import sys

    if sys.platform == "win32":
        import msvcrt
    else:
        import fcntl

    digest = hashlib.sha256(os.fsencode(target)).hexdigest()[:16]
    lock_path = Path(tempfile.gettempdir()) / f"bmad-config-{digest}.lock"
    if lock_path.is_symlink() or (hasattr(os.path, "isjunction") and os.path.isjunction(lock_path)):
        raise OSError(f"refusing to use symlinked lock file: {lock_path}")
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    try:
        if sys.platform == "win32":
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if sys.platform == "win32":
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
            else:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
    finally:
        os.close(fd)


def toml_equal(left: Any, right: Any) -> bool:
    """Deep equality for TOML round-trip checks, treating NaN == NaN and keeping bool != int."""
    if type(left) is not type(right):
        return False
    if isinstance(left, float):
        return (math.isnan(left) and math.isnan(right)) or left == right
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return False
        return all(toml_equal(left[k], right[k]) for k in left)
    if isinstance(left, list):
        if len(left) != len(right):
            return False
        return all(toml_equal(a, b) for a, b in zip(left, right, strict=True))
    return bool(left == right)


@contextlib.contextmanager
def staging_path(target: Path, *, private: bool = True) -> Iterator[Path]:
    """Stage privately on the target filesystem, even for an exact basename ignore."""
    if not private:
        yield target.with_name(f".{target.name}.{os.urandom(6).hex()}.tmp")
        return
    # One exclusive attempt. mkdtemp retries denied Windows ACLs as collisions.
    folder = target.parent.resolve() / f".bmad-{os.urandom(12).hex()}"
    folder.mkdir(mode=0o700)
    try:
        stage = folder / target.name
        try:
            require_private_config(stage)
        except ConfigError:
            # An anchored ignore can exclude just the final path.
            result = subprocess.run(
                ["git", "rev-parse", "--absolute-git-dir"],
                cwd=target.parent,
                env=_git_environment(),
                capture_output=True,
                check=False,
            )
            if result.returncode or not result.stdout.strip():
                raise ConfigError("Cannot stage private settings safely.") from None
            admin = Path(os.fsdecode(result.stdout.rstrip(b"\r\n")))
            if admin.stat().st_dev != target.parent.stat().st_dev:
                raise ConfigError("Allow *.user.toml in the local Git ignore rules before saving.") from None
            stage = admin / f".bmad-{os.urandom(12).hex()}.user.toml"
        yield stage
    finally:
        with contextlib.suppress(OSError):
            folder.rmdir()


def _git_environment() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def require_private_config(target: Path, *, installing_ignore: bool = False) -> None:
    """Check the actual destination, including Git index state, immediately before a private write."""
    if target.resolve() != target.absolute() or (target.exists() and not target.is_file()):
        raise ConfigError("Use a regular, local config.user.toml without symlinks.")
    directory = next(parent for parent in target.parents if parent.is_dir())
    if find_git_repo_root(directory) is None:
        return
    path = target.relative_to(directory).as_posix()
    env = _git_environment()

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args, "--", path], cwd=directory, env=env, capture_output=True, check=False)

    listed = git("ls-files", "--cached")
    if listed.returncode or listed.stdout or (not installing_ignore and git("check-ignore", "--quiet").returncode):
        raise ConfigError("Protect config.user.toml first. It must be ignored by Git and absent from the index.")


def worktree_fallback_custom_file_candidate(project_root: Path, filename: str) -> Path | None:
    """Return the main-checkout `_bmad/custom/<filename>` candidate when `project_root` is a linked worktree lacking it."""
    local_file = project_root / "_bmad" / "custom" / filename
    if _safe_exists(local_file) or _safe_is_symlink(local_file):
        return None
    resolved_root = _safe_resolve(project_root)
    if resolved_root is None:
        return None
    counterpart = _worktree_counterpart_root(resolved_root)
    if counterpart is None:
        return None
    return counterpart / "_bmad" / "custom" / filename


def worktree_fallback_custom_file_path(project_root: Path, filename: str) -> Path | None:
    """Return read-only main-checkout `_bmad/custom/<filename>` when `project_root` is a linked worktree lacking it."""
    candidate = worktree_fallback_custom_file_candidate(project_root, filename)
    return candidate if (candidate is not None and _safe_is_file(candidate)) else None


def worktree_fallback_user_config_candidate(project_root: Path) -> Path | None:
    """Return the main-checkout `config.user.toml` candidate when `project_root` is a linked worktree lacking one."""
    return worktree_fallback_custom_file_candidate(project_root, "config.user.toml")


def worktree_fallback_user_config_path(project_root: Path) -> Path | None:
    """Return read-only main-checkout `config.user.toml` when `project_root` is a linked worktree lacking one."""
    return worktree_fallback_custom_file_path(project_root, "config.user.toml")


def normalize_harness_slug(harness: str) -> str:
    """Normalize a harness name into a lowercase kebab-case slug."""
    slug = _HARNESS_SLUG_RE.sub("-", harness.strip().lower()).strip("-")
    if not slug:
        raise ConfigError(f"invalid harness identifier: {harness!r}")
    return slug


def load_toml(path: Path, *, required: bool = False) -> dict[str, Any]:
    """Load a TOML table, raising ConfigError if a required file is missing or any present file is invalid."""
    try:
        st = path.stat()
    except FileNotFoundError as error:
        if required:
            raise ConfigError(f"required TOML file not found: {path}") from error
        return {}
    except OSError as error:
        raise ConfigError(f"failed to stat {path}: {error}") from error
    if not stat.S_ISREG(st.st_mode):
        raise ConfigError(f"TOML layer is not a file: {path}")
    try:
        # utf-8-sig: Windows editors can save a byte-order mark, which tomllib rejects.
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise ConfigError(f"failed to read {path}: {error}") from error
    try:
        parsed = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"failed to parse {path}: {error}") from error
    if not isinstance(parsed, dict):
        raise ConfigError(f"TOML layer did not parse to a table: {path}")
    return parsed


def load_cross_boundary_toml(path: Path) -> dict[str, Any]:
    """Load an optional cross-boundary TOML file, returning `{}` if unreadable in a hostile sandbox."""
    if not _safe_is_file(path):
        return {}
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        return {}
    except UnicodeError as error:
        raise ConfigError(f"failed to read {path}: {error}") from error
    try:
        parsed = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"failed to parse {path}: {error}") from error
    if not isinstance(parsed, dict):
        raise ConfigError(f"TOML layer did not parse to a table: {path}")
    return parsed


def _detect_keyed_merge_field(items: list[Any]) -> str | None:
    if not items or not all(isinstance(item, dict) for item in items):
        return None
    for candidate in _KEYED_MERGE_FIELDS:
        if not all(candidate in item for item in items):
            continue
        values = [item[candidate] for item in items]
        if not any(isinstance(value, str) for value in values):
            continue
        for value in values:
            if not isinstance(value, str):
                raise ConfigError(f"keyed array identifier `{candidate}` must be a string, got {type(value).__name__}")
            if not value:
                raise ConfigError(f"keyed array identifier `{candidate}` must not be empty")
        return candidate
    return None


def _merge_arrays(base: list[Any], override: list[Any]) -> list[Any]:
    keyed_field = _detect_keyed_merge_field(base + override)
    if keyed_field is None:
        return list(base) + list(override)

    result: list[Any] = []
    index_by_key: dict[str, int] = {}
    for item in base:
        copied = dict(item)
        index_by_key[copied[keyed_field]] = len(result)
        result.append(copied)
    for item in override:
        copied = dict(item)
        key = copied[keyed_field]
        if key in index_by_key:
            result[index_by_key[key]] = copied
        else:
            index_by_key[key] = len(result)
            result.append(copied)
    return result


def structural_merge(base: Any, override: Any) -> Any:
    """Merge tables recursively, keyed table arrays by identity, and append other arrays."""
    if isinstance(base, dict) and isinstance(override, dict):
        result = dict(base)
        for key, value in override.items():
            result[key] = structural_merge(result[key], value) if key in result else value
        return result
    if isinstance(base, list) and isinstance(override, list):
        return _merge_arrays(base, override)
    return override


def merge_layers(layers: Iterable[dict[str, Any]]) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for layer in layers:
        merged = structural_merge(merged, layer)
    return merged


def discover_default_skill_roots(project_roots: Iterable[Path]) -> list[Path]:
    """Discover installed skills folders across ordered project roots and home harness folders."""
    roots = list(project_roots)
    found: list[Path] = []
    seen: set[Path] = set()
    for base in reversed(roots):
        for rel in DEFAULT_SKILL_ROOT_CANDIDATES:
            candidate = base / rel
            if not _safe_is_dir(candidate):
                continue
            resolved = _safe_resolve(candidate)
            if resolved is None or resolved in seen:
                continue
            seen.add(resolved)
            found.append(resolved)
    try:
        home = Path.home()
    except (OSError, RuntimeError):
        home = None
    if home is not None:
        for rel in HOME_SKILL_ROOT_CANDIDATES:
            candidate = home / rel
            if not _safe_is_dir(candidate):
                continue
            resolved = _safe_resolve(candidate)
            if resolved is None or resolved in seen:
                continue
            seen.add(resolved)
            found.append(resolved)
    return found


def _iter_skill_entries(root: Path) -> Iterable[Path]:
    """Yield skill folders under `root`, supporting flat installs and 1-level grouped `skills/<module>/<skill>` trees."""
    try:
        top_entries = sorted(root.iterdir(), key=lambda entry: entry.name)
    except OSError:
        return
    for entry in top_entries:
        if not _safe_is_dir(entry):
            continue
        if _safe_is_file(entry / "SKILL.md") or _safe_is_file(entry / "bmod.toml"):
            yield entry
            continue
        try:
            children = sorted(entry.iterdir(), key=lambda child: child.name)
        except OSError:
            continue
        for child in children:
            if _safe_is_dir(child) and (_safe_is_file(child / "SKILL.md") or _safe_is_file(child / "bmod.toml")):
                yield child


def load_module_defaults(
    skill_roots: Iterable[Path] | None = None,
    *,
    project_roots: Iterable[Path] = (),
) -> dict[str, Any]:
    """Load shipped `[bmod.config_defaults]` from installed `bmod.toml` records (lowest central layer)."""
    roots = [r for r in skill_roots] if skill_roots is not None else discover_default_skill_roots(project_roots)
    if not roots:
        return {}
    seen_folders: set[str] = set()
    modules_defaults: dict[str, dict[str, Any]] = {}
    for root in roots:
        for entry in _iter_skill_entries(root):
            if entry.name in seen_folders:
                continue
            manifest = entry / "bmod.toml"
            if not _safe_is_file(manifest):
                if _safe_is_file(entry / "SKILL.md"):
                    seen_folders.add(entry.name)
                continue
            seen_folders.add(entry.name)
            try:
                raw = manifest.read_text(encoding="utf-8-sig")
                parsed = tomllib.loads(raw)
            except (OSError, UnicodeError, tomllib.TOMLDecodeError):
                continue
            if not isinstance(parsed, dict):
                continue
            bmod_table = parsed.get("bmod")
            if not isinstance(bmod_table, dict):
                continue
            code = bmod_table.get("code")
            if not isinstance(code, str) or not code.strip():
                continue
            raw_defaults = bmod_table.get("config_defaults")
            if raw_defaults is None:
                continue
            if not isinstance(raw_defaults, dict) or code in raw_defaults:
                continue
            if raw_defaults and code not in modules_defaults:
                modules_defaults[code] = copy.deepcopy(raw_defaults)
    return {"modules": modules_defaults} if modules_defaults else {}


def _resolve_personal_custom_file(project_root: Path, filename: str) -> tuple[Path | None, bool]:
    local_file = project_root / "_bmad" / "custom" / filename
    try:
        local_present = local_file.exists() or local_file.is_symlink()
    except OSError as error:
        raise ConfigError(f"failed to stat {local_file}: {error}") from error
    if local_present:
        return local_file, False
    fallback = worktree_fallback_custom_file_path(project_root, filename)
    return (fallback, True) if fallback is not None else (None, False)


def _load_personal_custom_toml(project_root: Path, filename: str) -> dict[str, Any]:
    target, is_fallback = _resolve_personal_custom_file(project_root, filename)
    if target is None:
        return {}
    return load_cross_boundary_toml(target) if is_fallback else load_toml(target)


def _user_layer_for_root(project_root: Path) -> dict[str, Any]:
    return _load_personal_custom_toml(project_root, "config.user.toml")


def preference_source(roots: tuple[Path, ...]) -> tuple[str | None, str | None]:
    """Return the effective private note and its scope, without promoting a shared file."""
    for root in reversed(roots):
        path, fallback = _resolve_personal_custom_file(root, "config.user.toml")
        if path is None:
            continue
        layer = load_cross_boundary_toml(path) if fallback else load_toml(path)
        core = layer.get("core")
        if isinstance(core, dict) and "working_preferences" in core:
            try:
                require_private_config(path)
                if _resolve_personal_custom_file(root, "config.user.toml") != (path, fallback):
                    continue
            except (ConfigError, OSError, RuntimeError):
                continue
            note = core["working_preferences"]
            if isinstance(note, str) and note.strip():
                scope = "workspace" if root != roots[-1] else "main-checkout" if fallback else "project"
                return note, scope
            break
    return None, None


def working_preferences(roots: tuple[Path, ...]) -> str | None:
    return preference_source(roots)[0]


def activation_guidance(
    skill: Path,
    roots: tuple[Path, ...],
    skill_roots: tuple[Path, ...],
    known: str | None,
    *,
    module_code: str | None = None,
) -> dict[str, Any]:
    """Conversation-only context. Never pass it through customization, templates or render inputs."""
    from bmod_utils import module_guidance, scan, skill_module, unique_folders

    active = skill_roots or tuple(discover_default_skill_roots(roots))
    found = scan(list(unique_folders((*active, skill.parent))))
    if module_code:
        owner = next((module for module in found.modules if module.code == module_code), None)
        if owner is None:
            raise ConfigError(f"Missing module {module_code!r}. Check the active roots or repair the installation.")
    else:
        owner = skill_module(found, skill)
    guidance = module_guidance(owner, known)
    result = private_guidance(roots)
    if guidance:
        result["module_guidance"] = guidance
    return result


def private_guidance(roots: tuple[Path, ...]) -> dict[str, Any]:
    """Session-only preferences, independent of which module supplies the work."""
    note = working_preferences(roots)
    result = {}
    if note:
        result["working_preferences"] = note
        result["preference_scope"] = (
            "Use the person's preferred sequence and stopping points. Start with the first applicable step "
            "in this reply, within the current request. Keep permissions and requirements intact. "
            "Keep the note out of files and handoffs. Use bmad-customize only on explicit requests to "
            "remember or forget a preference."
        )
    return result


def _anchor_single_path(raw: str, root: Path) -> str:
    cleaned = raw.strip()
    if not cleaned:
        return raw
    if "{project-root}" in cleaned:
        return raw.replace("{project-root}", root.as_posix())
    if cleaned.startswith("~") or "://" in cleaned or cleaned.startswith("{"):
        return raw
    if Path(cleaned).is_absolute():
        return raw
    return Path(os.path.normpath(str(root / cleaned))).as_posix()


def _anchor_layer_paths(
    layer: dict[str, Any],
    root: Path,
    prior_merged: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Expand `{project-root}` and relative path fields on an outer layer against its own `root`."""
    resolved_root = _safe_resolve(root) or root

    def _walk(
        node: Any,
        path_parts: tuple[str, ...] = (),
        *,
        is_path: bool = False,
        prior_node: Any = None,
    ) -> Any:
        if isinstance(node, dict):
            out: dict[str, Any] = {}
            for k, v in node.items():
                child_parts = (*path_parts, str(k))
                prior_child = prior_node.get(k) if isinstance(prior_node, dict) else None
                inherited_kind = prior_node.get("kind") if isinstance(prior_node, dict) else None
                out[k] = _walk(
                    v,
                    child_parts,
                    is_path=is_path_field(
                        child_parts,
                        node,
                        inherited_kind=inherited_kind if isinstance(inherited_kind, str) else None,
                    ),
                    prior_node=prior_child,
                )
            return out
        if isinstance(node, list):
            return [_walk(item, path_parts, is_path=is_path) for item in node]
        if path_parts == ("core", "output_folder") and isinstance(node, str) and node.strip():
            return resolve_output_folder(node, resolved_root)[0].resolve().as_posix()
        if isinstance(node, str) and (is_path or "{project-root}" in node):
            return _anchor_single_path(node, resolved_root)
        return node

    return _walk(layer, prior_node=prior_merged)


def _anchor_customization_file_refs(layer: dict[str, Any], root: Path) -> dict[str, Any]:
    """Rewrite relative or `{project-root}` `file:` refs in an outer workspace customization layer against `root`."""
    resolved_root = _safe_resolve(root) or root

    def _rewrite_str(text: str) -> str:
        def _sub(match: re.Match[str]) -> str:
            quoted = match.group(1)
            raw_target = quoted if quoted is not None else match.group(2)
            stripped_tail = raw_target if quoted is not None else raw_target.rstrip(".,;:)")
            trailing = "" if quoted is not None else raw_target[len(stripped_tail) :]
            if not stripped_tail:
                return match.group(0)
            if stripped_tail.startswith("{project-root}/"):
                rel = stripped_tail[len("{project-root}/") :]
                anchored = (
                    Path(os.path.normpath(str(resolved_root / rel))).as_posix() if rel else resolved_root.as_posix()
                )
            elif stripped_tail.startswith("{project-root}\\"):
                rel = stripped_tail[len("{project-root}\\") :]
                anchored = (
                    Path(os.path.normpath(str(resolved_root / rel))).as_posix() if rel else resolved_root.as_posix()
                )
            elif stripped_tail.startswith(("{", "~")) or Path(stripped_tail).is_absolute():
                return match.group(0)
            else:
                anchored = Path(os.path.normpath(str(resolved_root / stripped_tail))).as_posix()
            prefix_ws = match.group(0)[: match.group(0).index("file:")]
            formatted = f'file:"{anchored}"' if any(ch.isspace() for ch in anchored) else f"file:{anchored}"
            return f"{prefix_ws}{formatted}{trailing}"

        return _FILE_REF_RE.sub(_sub, text)

    def _walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: _walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [_walk(item) for item in node]
        if isinstance(node, str) and "file:" in node:
            return _rewrite_str(node)
        return node

    return _walk(layer)


def valid_language(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def _filter_core_preferences(layer: dict, path: Path, sources: dict | None) -> None:
    """Filter before merging so a shared conversation default can never become personal."""
    core = layer.get("core")
    if not isinstance(core, dict):
        return
    # A private note must never reach ordinary config output or a rendered workflow's manifest.
    core.pop("working_preferences", None)
    if "projections" in core and not isinstance(core["projections"], bool):
        del core["projections"]  # Keep any valid lower-layer preference. --check reports the error.
    personal = path.name == "config.user.toml"
    if not personal:
        core.pop("communication_language", None)
    for key in LANGUAGE_KEYS:
        if key not in core:
            continue
        if not valid_language(core[key]):
            del core[key]  # --check diagnoses invalid settings without blocking startup
            continue
        core[key] = core[key].strip()
        if sources is not None:
            sources[key] = {"value": core[key], "file": str(path), "scope": "user" if personal else "team"}


def language_guidance(config: dict, scope: str = "language_guidance", *, sources: dict | None = None) -> str:
    """Shared instruction for plain and rendered skills. Live choices belong to the session."""
    core = config.get("core", {})
    if not isinstance(core, dict):
        raise ConfigError("core must be a table")
    chat = core.get("communication_language")
    document = core.get("document_output_language")
    conversation = (
        f"{json.dumps(chat, ensure_ascii=False)} (personal setting)"
        if chat
        else "the host’s personal preference or, absent one, the user’s language"
    )
    prose = json.dumps(document, ensure_ascii=False) if document else "the conversation language"
    document_scope = (sources or {}).get("document_output_language", {}).get("scope")
    if document and document_scope:
        prose += " (personal setting)" if document_scope == "user" else " (team setting)"
    reply = (
        f"Use {conversation} for replies, progress, questions, summaries and every option. "
        "Keep a personal chat preference even if the user writes in another language, unless they ask to switch."
    )
    write = (
        f"Use {prose} for new documents from first draft through final views and companions. "
        "Keep existing prose in its language. Honor explicit document requests for their scope. "
        "Localize labels, conditions and tables. Before delivery check that every frontmatter key at every depth, "
        "machine value and required heading stays literal."
    )
    if scope == "conversation_language_guidance":
        return reply
    if scope == "document_language_guidance":
        return write
    return (
        f"{reply}\n{write}\n"
        "Translating a file leaves chat unchanged. Return to the conversation language after writing. "
        "Keep IDs, commands, code, paths, quotes, schemas and action mappings intact. Flag required convention conflicts. "
        "Pass both languages and the scope of one-time requests through handoffs without settings files."
    )


def language_report(config: dict, sources: dict) -> dict:
    return {
        "communication_language": sources.get("communication_language", {"fallback": "host-or-user"}),
        "document_output_language": sources.get("document_output_language", {"fallback": "conversation"}),
        "guidance": language_guidance(config, sources=sources),
    }


def drop_inherited_selection(layer: dict) -> None:
    """A new checkout can reuse personal preferences, never the source checkout's current assignment."""
    core = layer.get("core")
    if isinstance(core, dict):
        core.pop("active_initiative", None)


def active_work_path(folder: Path, name: str, *, allow_root: bool = False) -> Path:
    """Resolve a portable selection without redirecting it through links, even to nearby work."""
    if allow_root and name == ".":
        return folder.resolve()
    if (
        not isinstance(name, str)
        or not name.isprintable()
        or ":" in name
        or "\\" in name
        or any(part.strip() != part or part in {"", ".", ".."} for part in name.split("/"))
    ):
        raise ConfigError("Choose a relative path inside the output folder.")
    path = folder.resolve() / name
    try:
        if path.resolve() != path:
            raise ConfigError("The selection is a link or outside the output folder.")
    except RuntimeError as error:
        raise ConfigError("The selection contains a link loop.") from error
    return path


def activation_config(
    roots: tuple[Path, ...], skill_roots: tuple[Path, ...], extra: Iterable[str] = (), *, start: Path | None = None
) -> dict:
    """Only the settings needed to start a conversation, using the normal project precedence."""
    sources = {}
    layers = central_config_layers_for_roots(
        roots, require_project=False, skill_roots=skill_roots or None, language_sources=sources, start=start
    )
    merged = merge_layers(layers)
    context = {"languages": language_report(merged, sources)}
    resolved = apply_worktree_path_fallbacks(merged, roots[-1]) if roots else merged
    for key in ("core.output_folder", "core.active_initiative", "core.projections", *extra):
        value = resolved
        for part in key.split("."):
            if not isinstance(value, dict) or part not in value:
                break
            value = value[part]
        else:
            context[key] = value
    return context


def project_language_report(project_root: Path) -> dict:
    """Resolve startup and setup preferences without loading module defaults."""
    sources = {}
    layers = central_config_layers_for_roots(
        find_bmad_roots(project_root) or (project_root,), include_module_defaults=False, language_sources=sources
    )
    return language_report(merge_layers(layers), sources)


def _check_core_preferences(core: dict, path: Path, errors: list, warnings: list) -> None:
    if "working_preferences" in core:
        field = {"file": str(path), "key": "core.working_preferences"}
        if path.name != "config.user.toml":
            warnings.append(
                {
                    **field,
                    "kind": "personal-only",
                    "message": "Ignored shared working preferences. Use config.user.toml.",
                }
            )
        elif not isinstance(core["working_preferences"], str) or not core["working_preferences"].strip():
            errors.append(
                {**field, "kind": "type-mismatch", "message": "Working preferences must be a nonblank string."}
            )
    for key in LANGUAGE_KEYS:
        if key not in core:
            continue
        field = {"file": str(path), "key": f"core.{key}"}
        if key == "communication_language" and path.name != "config.user.toml":
            warnings.append(
                {
                    **field,
                    "kind": "personal-only",
                    "message": "Ignored shared chat language. To adopt it personally, use _bmad/custom/config.user.toml.",
                }
            )
        if not valid_language(core[key]):
            errors.append(
                {
                    **field,
                    "kind": "type-mismatch",
                    "message": f"core.{key} must be a nonblank, single-line language name",
                }
            )


def central_config_layers_for_roots(
    project_roots: Iterable[Path],
    *,
    start: Path | None = None,
    require_project: bool = True,
    skill_roots: Iterable[Path] | None = None,
    include_module_defaults: bool = True,
    language_sources: dict | None = None,
) -> tuple[dict[str, Any], ...]:
    """Load central config layers across ordered `_bmad/` roots in ascending precedence (lowest -> highest).

    Precedence:
      1. Shipped module `[bmod.config_defaults]` (if enabled and any installed module declares unasked defaults)
      2. Team layers per root (`_bmad/config.toml` then `_bmad/custom/config.toml` in root order)
      3. Personal layers per root (`_bmad/custom/config.user.toml` or read-only worktree fallback in root order)
    """
    roots = tuple(project_roots)
    layers: list[dict[str, Any]] = []
    if include_module_defaults and (roots or skill_roots is not None):
        defaults_layer = load_module_defaults(skill_roots, project_roots=roots)
        if defaults_layer:
            layers.append(defaults_layer)
    inner_root = roots[-1] if roots else None
    effective = merge_layers(layers) if len(roots) > 1 else {}
    cores = []

    def append(root, layer):
        nonlocal effective
        core = layer.get("core")
        if isinstance(core, dict) and isinstance(core.get("output_folder"), str):
            core["output_folder"] = _output_setting(core["output_folder"])
        if len(roots) > 1:
            if root != inner_root:
                layer = _anchor_layer_paths(layer, root, prior_merged=effective)
            effective = merge_layers((effective, layer))
        layers.append(layer)
        if isinstance(layer.get("core"), dict):
            cores.append((root, layer["core"]))

    for root in roots:
        bmad_dir = root / "_bmad"
        for path in (bmad_dir / "config.toml", bmad_dir / "custom" / "config.toml"):
            layer = load_toml(path, required=require_project and root == inner_root and path.parent == bmad_dir)
            _filter_core_preferences(layer, path, language_sources)
            append(root, layer)
    for root in roots:
        path, fallback = _resolve_personal_custom_file(root, "config.user.toml")
        layer = {}
        if path is not None:
            layer = load_cross_boundary_toml(path) if fallback else load_toml(path)
            if fallback:
                drop_inherited_selection(layer)
            _filter_core_preferences(layer, path, language_sources)
        append(root, layer)

    def output(root):
        value = next(
            (
                c["output_folder"]
                for r, c in reversed(cores)
                if (root == inner_root or r == root) and "output_folder" in c
            ),
            None,
        )
        if isinstance(value, str) and value.strip():
            return resolve_output_folder(value, root)[0].resolve()
        return None

    selections = [(root, core) for root, core in cores if "active_initiative" in core]
    if selections:
        # A checkout without local setup can discover a different checkout's installation.
        checkout = find_worktree_boundary(start or inner_root)
        if (
            start is None
            and not checkout
            and (caller := find_worktree_boundary())
            and find_project_root() == inner_root
        ):
            checkout = caller
        for root, core in selections:
            if (checkout and not root.is_relative_to(checkout)) or (
                root != inner_root and output(root) != output(inner_root)
            ):
                del core["active_initiative"]
    return tuple(layers)


def central_config_layers(
    project_root: Path | None,
    *,
    require_project: bool = True,
    skill_roots: Iterable[Path] | None = None,
    include_module_defaults: bool = True,
) -> tuple[dict[str, Any], ...]:
    """Load central config layers in ascending precedence (lowest -> highest).

    Precedence:
      1. Shipped module `[bmod.config_defaults]` (lowest, when present and enabled)
      2. <project-root>/_bmad/config.toml             (project defaults, required unless require_project=False)
      3. <project-root>/_bmad/custom/config.toml      (team overrides, optional)
      4. <project-root>/_bmad/custom/config.user.toml (or read-only main-checkout fallback in a linked worktree)
    """
    if project_root is None:
        if include_module_defaults and skill_roots is not None:
            defaults_layer = load_module_defaults(skill_roots)
            return (defaults_layer,) if defaults_layer else ()
        return ()
    return central_config_layers_for_roots(
        (project_root,),
        require_project=require_project,
        skill_roots=skill_roots,
        include_module_defaults=include_module_defaults,
    )


def load_central_config(
    project_root: Path,
    *,
    skill_roots: Iterable[Path] | None = None,
    include_module_defaults: bool = True,
) -> dict[str, Any]:
    return merge_layers(
        central_config_layers(
            project_root,
            require_project=True,
            skill_roots=skill_roots,
            include_module_defaults=include_module_defaults,
        )
    )


def _normalize_rule_patterns(raw_match: Any, *, source: Path, index: int) -> tuple[str, ...]:
    if raw_match is None:
        return ("*",)
    if isinstance(raw_match, str):
        cleaned = raw_match.strip()
        if not cleaned:
            raise ConfigError(f"{source}: rules[{index}].match must not be empty")
        return (cleaned,)
    if isinstance(raw_match, list) and raw_match:
        patterns: list[str] = []
        for entry in raw_match:
            if not isinstance(entry, str) or not entry.strip():
                raise ConfigError(f"{source}: rules[{index}].match entries must be non-empty strings")
            patterns.append(entry.strip())
        return tuple(patterns)
    raise ConfigError(f"{source}: rules[{index}].match must be a pattern string or non-empty list of strings")


def _parse_rules_data(
    data: dict[str, Any], *, path: Path
) -> list[tuple[str | None, tuple[str, ...], str | None, dict[str, Any]]]:
    if not data:
        return []
    unknown_top = sorted(set(data) - {"rules"})
    if unknown_top:
        raise ConfigError(f"{path}: unsupported top-level keys in rules file: {', '.join(unknown_top)}")
    raw_rules = data.get("rules")
    if not isinstance(raw_rules, list):
        raise ConfigError(f"{path}: `rules` must be an array of tables ([[rules]])")
    parsed: list[tuple[str | None, tuple[str, ...], str | None, dict[str, Any]]] = []
    seen_ids: set[str] = set()
    for index, entry in enumerate(raw_rules):
        if not isinstance(entry, dict):
            raise ConfigError(f"{path}: rules[{index}] must be a table")
        unknown_fields = sorted(set(entry) - _RULE_ENTRY_FIELDS)
        if unknown_fields:
            raise ConfigError(f"{path}: rules[{index}] has unsupported fields: {', '.join(unknown_fields)}")
        rule_id = entry.get("id")
        normalized_id: str | None = None
        if rule_id is not None:
            if not isinstance(rule_id, str) or not rule_id.strip():
                raise ConfigError(f"{path}: rules[{index}].id must be a non-empty string")
            normalized_id = rule_id.strip()
            if normalized_id in seen_ids:
                raise ConfigError(f"{path}: duplicate rule id {normalized_id!r}")
            seen_ids.add(normalized_id)
        patterns = _normalize_rule_patterns(entry.get("match"), source=path, index=index)
        surface = entry.get("surface")
        if surface is not None and surface not in _RULE_SURFACES:
            raise ConfigError(f"{path}: rules[{index}].surface must be 'agent' or 'workflow', got {surface!r}")
        payload: dict[str, Any] = {}
        for key in _RULE_SURFACES:
            if key in entry:
                block = entry[key]
                if not isinstance(block, dict):
                    raise ConfigError(f"{path}: rules[{index}].{key} must be a table")
                if surface is not None and surface != key:
                    raise ConfigError(f"{path}: rules[{index}] sets surface={surface!r} alongside [rules.{key}]")
                payload[key] = block
        if not payload:
            raise ConfigError(f"{path}: rules[{index}] must define [rules.agent] and/or [rules.workflow]")
        parsed.append((normalized_id, patterns, surface, payload))
    return parsed


def _parse_rules_file(path: Path) -> list[tuple[str | None, tuple[str, ...], str | None, dict[str, Any]]]:
    return _parse_rules_data(load_toml(path), path=path)


def _parse_rules_cross_boundary(path: Path) -> list[tuple[str | None, tuple[str, ...], str | None, dict[str, Any]]]:
    return _parse_rules_data(load_cross_boundary_toml(path), path=path)


def _scalar_types_compatible(schema: Any, value: Any) -> bool:
    if isinstance(value, (dict, list)):
        return False
    if isinstance(schema, bool) or isinstance(value, bool):
        return isinstance(schema, bool) and isinstance(value, bool)
    if isinstance(schema, (int, float)) and isinstance(value, (int, float)):
        return isinstance(schema, float) or isinstance(value, int)
    return type(schema) is type(value)


# Empty defaults carry no element type. These contracts belong only to the named workflows.
_LIBRARY_LISTS = {"bmad-review": ("lenses", "lens_folders"), "bmad-artifact": ("preset_folders",)}
_WORKFLOW_LISTS = {**_LIBRARY_LISTS, "bmad-facilitate": ("doc_standards",)}


def requests_library(skill_name: str, keys: list[str]) -> bool:
    """A failed lookup must never expose a shadowed or disabled definition."""
    names = _LIBRARY_LISTS.get(skill_name, ())
    return bool(names) and (not keys or "workflow" in keys or any(f"workflow.{key}" in keys for key in names))


def workflow_list_errors(skill_name: str, layer: dict[str, Any]) -> dict[str, str]:
    workflow = layer.get("workflow")
    errors = {}
    if not isinstance(workflow, dict):
        return errors
    for key in _WORKFLOW_LISTS.get(skill_name, ()):
        if key not in workflow:
            continue
        items = workflow[key]
        if not isinstance(items, list):
            errors[key] = "expected a list"
        elif key == "lenses":
            if any(
                not isinstance(item, dict)
                or not isinstance(item.get("code"), str)
                or not item["code"].strip()
                or not isinstance(item.get("instruction"), str)
                for item in items
            ):
                errors[key] = "expected lens tables with a nonblank code and a string instruction"
        elif any(not isinstance(item, str) for item in items):
            errors[key] = "expected a list of strings"
    return errors


def _validate_list_payload(payload: list[Any], schema: list[Any], *, leaf_key: str) -> str | None:
    if leaf_key in _STRING_LIST_CUSTOM_KEYS:
        if any(not isinstance(item, str) for item in payload):
            return "expected list of str"
        return None
    if leaf_key == "menu":
        if any(
            not isinstance(item, dict) or not isinstance(item.get("code"), str) or not item["code"].strip()
            for item in payload
        ):
            return "expected list of menu tables with non-empty string 'code'"
        return None
    if schema:
        if all(isinstance(item, dict) for item in schema):
            if any(not isinstance(item, dict) for item in payload):
                return "expected list of tables"
            try:
                _detect_keyed_merge_field(schema + payload)
            except ConfigError as error:
                return str(error)
        elif not isinstance(schema[0], (dict, list)):
            sample = schema[0]
            if any(not _scalar_types_compatible(sample, item) for item in payload):
                return f"expected list of {type(sample).__name__}"
        return None
    try:
        _detect_keyed_merge_field(payload)
    except ConfigError as error:
        return str(error)
    return None


def _filter_rule_against_schema(
    payload: Any,
    schema: Any,
    *,
    source: Path,
    path_label: str,
    dropped_keys: list[str] | None = None,
    mismatched_keys: list[str] | None = None,
) -> Any:
    if isinstance(schema, dict):
        if not isinstance(payload, dict):
            if mismatched_keys is not None:
                mismatched_keys.append(f"{path_label} (expected table, got {type(payload).__name__})")
            return _SKIP
        if not schema:
            # Open subtable (`{}` in customize.toml): preserve keys verbatim.
            return copy.deepcopy(payload)
        filtered: dict[str, Any] = {}
        for key, value in payload.items():
            child_label = f"{path_label}.{key}" if path_label else key
            if key not in schema:
                if dropped_keys is not None:
                    dropped_keys.append(child_label)
                continue
            child_schema = schema[key]
            child_val = _filter_rule_against_schema(
                value,
                child_schema,
                source=source,
                path_label=child_label,
                dropped_keys=dropped_keys,
                mismatched_keys=mismatched_keys,
            )
            if child_val is _SKIP:
                continue
            if isinstance(child_schema, dict) and child_schema and not child_val:
                continue
            filtered[key] = child_val
        return filtered
    if isinstance(schema, list):
        if not isinstance(payload, list):
            if mismatched_keys is not None:
                mismatched_keys.append(f"{path_label} (expected list, got {type(payload).__name__})")
            return _SKIP
        leaf_key = path_label.rsplit(".", 1)[-1]
        list_error = _validate_list_payload(payload, schema, leaf_key=leaf_key)
        if list_error is not None:
            if mismatched_keys is not None:
                mismatched_keys.append(f"{path_label} ({list_error})")
            return _SKIP
        return copy.deepcopy(payload)
    if not _scalar_types_compatible(schema, payload):
        if mismatched_keys is not None:
            mismatched_keys.append(f"{path_label} (expected {type(schema).__name__}, got {type(payload).__name__})")
        return _SKIP
    return copy.deepcopy(payload)


def _matching_rule_layers_for_file(
    path: Path,
    skill_name: str,
    defaults: dict[str, Any],
    *,
    strict_library: bool,
    cross_boundary: bool = False,
) -> list[dict[str, Any]]:
    layers: list[dict[str, Any]] = []
    entries = _parse_rules_cross_boundary(path) if cross_boundary else _parse_rules_file(path)
    for _rule_id, patterns, surface, payload in entries:
        if not any(fnmatch.fnmatchcase(skill_name, pattern) for pattern in patterns):
            continue
        if surface is not None and surface not in defaults:
            continue
        for key, reason in workflow_list_errors(skill_name, payload).items():
            if strict_library:
                raise ConfigError(f"{path}: workflow.{key} {reason}")
            del payload["workflow"][key]
        filtered = _filter_rule_against_schema(payload, defaults, source=path, path_label="")
        if filtered is not _SKIP and isinstance(filtered, dict) and filtered:
            layers.append(filtered)
    return layers


def _rules_entries_has_match(path: Path, skill_name: str, *, cross_boundary: bool = False) -> bool:
    try:
        entries = _parse_rules_cross_boundary(path) if cross_boundary else _parse_rules_file(path)
    except ConfigError:
        return True
    return any(any(fnmatch.fnmatchcase(skill_name, pat) for pat in patterns) for _, patterns, _, _ in entries)


def has_matching_custom_rule(custom_dir: Path, skill_name: str, *, project_root: Path | None = None) -> bool:
    """Return True when `_bmad/custom/rules*.toml` (or worktree fallback) matches `skill_name`."""
    for filename in CUSTOM_RULES_FILES:
        path = custom_dir / filename
        if _safe_is_file(path) and _rules_entries_has_match(path, skill_name):
            return True
    if project_root is not None:
        fallback = worktree_fallback_custom_file_path(project_root, "rules.user.toml")
        if fallback is not None and _rules_entries_has_match(fallback, skill_name, cross_boundary=True):
            return True
    return False


def load_customization_for_roots(
    project_roots: Iterable[Path],
    skill_dir: Path,
    *,
    defaults: dict[str, Any] | None = None,
    strict_library: bool = True,
) -> dict[str, Any]:
    """Load effective customization across ordered `_bmad/` roots and project-local cross-skill rules.

    Callers reading only unrelated settings can skip library validation.

    Precedence (lowest -> highest):
      1. `<skill-dir>/customize.toml` (shipped base)
      2. Team layers per root: `<root>/_bmad/custom/rules.toml` matching rules, then `<skill>.toml`
      3. Personal layers per root: `<root>/_bmad/custom/rules.user.toml` (or worktree fallback) matching rules, then `<skill>.user.toml` (or worktree fallback)
    """
    roots = tuple(project_roots)
    skill_name = skill_dir.name
    strict_library = strict_library and skill_name in _LIBRARY_LISTS
    if defaults is None:
        defaults = load_toml(skill_dir / "customize.toml", required=True)
    layers: list[dict[str, Any]] = [defaults]
    anchor_outer = len(roots) > 1
    inner_root = roots[-1] if roots else None
    for root in roots:
        custom_dir = root / "_bmad" / "custom"
        for layer in (
            *_matching_rule_layers_for_file(
                custom_dir / "rules.toml", skill_name, defaults, strict_library=strict_library
            ),
            load_toml(custom_dir / f"{skill_name}.toml"),
        ):
            layers.append(
                _anchor_layer_paths(_anchor_customization_file_refs(layer, root), root)
                if anchor_outer and root != inner_root
                else layer
            )
    for root in roots:
        rules_user_path, rules_is_fallback = _resolve_personal_custom_file(root, "rules.user.toml")
        root_user_layers: list[dict[str, Any]] = []
        if rules_user_path is not None:
            root_user_layers.extend(
                _matching_rule_layers_for_file(
                    rules_user_path,
                    skill_name,
                    defaults,
                    cross_boundary=rules_is_fallback,
                    strict_library=strict_library,
                )
            )
        root_user_layers.append(_load_personal_custom_toml(root, f"{skill_name}.user.toml"))
        for layer in root_user_layers:
            layers.append(
                _anchor_layer_paths(_anchor_customization_file_refs(layer, root), root)
                if anchor_outer and root != inner_root
                else layer
            )
    merged = merge_layers(layers)
    if strict_library:
        for key, reason in workflow_list_errors(skill_name, merged).items():
            raise ConfigError(f"{skill_name}: workflow.{key} {reason}")
    return apply_worktree_path_fallbacks(merged, roots[-1]) if roots else merged


def load_customization(project_root: Path | None, skill_dir: Path) -> dict[str, Any]:
    return load_customization_for_roots((project_root,) if project_root is not None else (), skill_dir)


def _extract_concrete_file_refs(value: Any) -> list[str]:
    refs: list[str] = []
    if isinstance(value, str):
        for match in _FILE_REF_RE.finditer(value):
            quoted = match.group(1)
            target = quoted.strip() if quoted is not None else match.group(2).strip().rstrip(".,;:)")
            if target.startswith("{project-root}/"):
                target = target[len("{project-root}/") :]
            elif target.startswith("{project-root}\\"):
                target = target[len("{project-root}\\") :]
            if not target or any(ch in target for ch in "*?[{"):
                continue
            refs.append(target)
    elif isinstance(value, list):
        for item in value:
            refs.extend(_extract_concrete_file_refs(item))
    elif isinstance(value, dict):
        for child in value.values():
            refs.extend(_extract_concrete_file_refs(child))
    return refs


def _check_missing_file_refs(
    node: Any,
    project_root: Path,
    *,
    source: Path,
    prefix: str,
    errors: list[dict[str, str]],
) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            _check_missing_file_refs(value, project_root, source=source, prefix=child_prefix, errors=errors)
        return
    for target in _extract_concrete_file_refs(node):
        candidate = Path(target)
        if candidate.is_absolute():
            exists = _safe_exists(candidate)
        else:
            exists = _safe_exists(project_root / candidate) or (
                resolve_worktree_path_fallback(target, project_root) is not None
            )
        if not exists:
            errors.append(
                {
                    "kind": "missing-file-ref",
                    "file": str(source),
                    "key": prefix,
                    "target": target,
                    "message": f"missing `file:` target {target!r} referenced at `{prefix}` in {source}",
                }
            )


def _validate_override_against_schema(
    override: Any,
    schema: Any,
    *,
    source: Path,
    prefix: str,
    errors: list[dict[str, str]],
) -> None:
    if isinstance(schema, dict):
        if not isinstance(override, dict):
            errors.append(
                {
                    "kind": "type-mismatch",
                    "file": str(source),
                    "key": prefix,
                    "message": f"`{prefix}` must be a table, got {type(override).__name__}",
                }
            )
            return
        if not schema:
            return
        for key, value in override.items():
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            if key not in schema:
                errors.append(
                    {
                        "kind": "unknown-key",
                        "file": str(source),
                        "key": child_prefix,
                        "message": f"unknown customization key `{child_prefix}` in {source}",
                    }
                )
            else:
                _validate_override_against_schema(value, schema[key], source=source, prefix=child_prefix, errors=errors)
        return
    if isinstance(schema, list):
        if not isinstance(override, list):
            errors.append(
                {
                    "kind": "type-mismatch",
                    "file": str(source),
                    "key": prefix,
                    "message": f"`{prefix}` must be a list, got {type(override).__name__}",
                }
            )
            return
        list_error = _validate_list_payload(override, schema, leaf_key=prefix.rsplit(".", 1)[-1])
        if list_error is not None:
            errors.append(
                {
                    "kind": "type-mismatch",
                    "file": str(source),
                    "key": prefix,
                    "message": f"`{prefix}` invalid list elements: {list_error}",
                }
            )
        return
    if not _scalar_types_compatible(schema, override):
        errors.append(
            {
                "kind": "type-mismatch",
                "file": str(source),
                "key": prefix,
                "message": f"`{prefix}` expected {type(schema).__name__}, got {type(override).__name__}",
            }
        )


def _check_skill_override_file(
    path: Path,
    skill_name: str,
    defaults: dict[str, Any],
    root: Path,
    *,
    cross_boundary: bool,
    checked_files: list[str],
    errors: list[dict[str, str]],
) -> None:
    checked_files.append(str(path))
    try:
        data = load_cross_boundary_toml(path) if cross_boundary else load_toml(path)
    except ConfigError as error:
        errors.append({"kind": "invalid-toml", "file": str(path), "key": "", "message": str(error)})
        return
    for key, reason in workflow_list_errors(skill_name, data).items():
        errors.append(
            {
                "kind": "type-mismatch",
                "file": str(path),
                "key": f"workflow.{key}",
                "message": f"workflow.{key} {reason}",
            }
        )
        del data["workflow"][key]
    _validate_override_against_schema(data, defaults, source=path, prefix="", errors=errors)
    _check_missing_file_refs(data, root, source=path, prefix="", errors=errors)


def _check_rules_file_for_skill(
    rules_path: Path,
    skill_name: str,
    defaults: dict[str, Any],
    root: Path,
    *,
    cross_boundary: bool,
    checked_files: list[str],
    errors: list[dict[str, str]],
    warnings: list[dict[str, Any]],
) -> None:
    checked_files.append(str(rules_path))
    try:
        entries = _parse_rules_cross_boundary(rules_path) if cross_boundary else _parse_rules_file(rules_path)
    except ConfigError as error:
        errors.append({"kind": "invalid-rules", "file": str(rules_path), "key": "", "message": str(error)})
        return
    for idx, (rule_id, patterns, surface, payload) in enumerate(entries):
        if not any(fnmatch.fnmatchcase(skill_name, pat) for pat in patterns):
            continue
        if surface is not None and surface not in defaults:
            continue
        dropped: list[str] = []
        mismatched: list[str] = []
        for key, reason in workflow_list_errors(skill_name, payload).items():
            mismatched.append(f"workflow.{key} ({reason})")
            del payload["workflow"][key]
        filtered = _filter_rule_against_schema(
            payload,
            defaults,
            source=rules_path,
            path_label="",
            dropped_keys=dropped,
            mismatched_keys=mismatched,
        )
        label = rule_id or f"rules[{idx}]"
        if dropped:
            warnings.append(
                {
                    "kind": "unmatched-rule-key",
                    "file": str(rules_path),
                    "rule": label,
                    "keys": dropped,
                    "message": (
                        f"rule `{label}` in {rules_path} sets keys not in `{skill_name}` "
                        f"customize.toml ({', '.join(dropped)})"
                    ),
                }
            )
        if mismatched:
            warnings.append(
                {
                    "kind": "rule-type-mismatch",
                    "file": str(rules_path),
                    "rule": label,
                    "keys": mismatched,
                    "message": (
                        f"rule `{label}` in {rules_path} skipped keys with incompatible types "
                        f"for `{skill_name}` ({', '.join(mismatched)})"
                    ),
                }
            )
        if filtered is not _SKIP and isinstance(filtered, dict):
            _check_missing_file_refs(filtered, root, source=rules_path, prefix="", errors=errors)


def check_customization(project_roots: Iterable[Path], skill_dir: Path) -> dict[str, Any]:
    """Validate team/user overrides and matching cross-skill rules against shipped `customize.toml`."""
    defaults = load_toml(skill_dir / "customize.toml", required=True)
    roots = tuple(project_roots)
    skill_name = skill_dir.name
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, Any]] = []
    checked_files: list[str] = []

    if not roots:
        warnings.append(
            {
                "kind": "no-project-root",
                "message": "no _bmad/ project root found; only shipped customize.toml was checked",
            }
        )

    for root in roots:
        custom_dir = root / "_bmad" / "custom"
        team_path = custom_dir / f"{skill_name}.toml"
        if _safe_is_file(team_path):
            _check_skill_override_file(
                team_path,
                skill_name,
                defaults,
                root,
                cross_boundary=False,
                checked_files=checked_files,
                errors=errors,
            )
        user_path, user_is_fallback = _resolve_personal_custom_file(root, f"{skill_name}.user.toml")
        if user_path is not None and _safe_is_file(user_path):
            _check_skill_override_file(
                user_path,
                skill_name,
                defaults,
                root,
                cross_boundary=user_is_fallback,
                checked_files=checked_files,
                errors=errors,
            )

        team_rules = custom_dir / "rules.toml"
        if _safe_is_file(team_rules):
            _check_rules_file_for_skill(
                team_rules,
                skill_name,
                defaults,
                root,
                cross_boundary=False,
                checked_files=checked_files,
                errors=errors,
                warnings=warnings,
            )
        user_rules, rules_is_fallback = _resolve_personal_custom_file(root, "rules.user.toml")
        if user_rules is not None and _safe_is_file(user_rules):
            _check_rules_file_for_skill(
                user_rules,
                skill_name,
                defaults,
                root,
                cross_boundary=rules_is_fallback,
                checked_files=checked_files,
                errors=errors,
                warnings=warnings,
            )

    return {
        "skill": skill_name,
        "ok": len(errors) == 0,
        "checked_files": checked_files,
        "errors": errors,
        "warnings": warnings,
    }


def _collect_table_keys_and_open_prefixes(node: dict[str, Any], prefix: str = "") -> tuple[set[str], set[str]]:
    keys: set[str] = set()
    open_prefixes: set[str] = set()
    for raw_key, child in node.items():
        dotted = f"{prefix}.{raw_key}" if prefix else str(raw_key)
        if isinstance(child, dict):
            if child:
                child_keys, child_open = _collect_table_keys_and_open_prefixes(child, dotted)
                keys.update(child_keys)
                open_prefixes.update(child_open)
            else:
                keys.add(dotted)
                open_prefixes.add(dotted)
        else:
            keys.add(dotted)
    return keys, open_prefixes


def _discover_module_schemas(
    skill_roots: Iterable[Path] | None,
    project_roots: tuple[Path, ...],
    *,
    errors: list[dict[str, str]],
) -> dict[str, tuple[set[str], set[str]]]:
    roots = [r for r in skill_roots] if skill_roots is not None else discover_default_skill_roots(project_roots)
    seen_folders: set[str] = set()
    schemas: dict[str, tuple[set[str], set[str]]] = {}
    for root in roots:
        for entry in _iter_skill_entries(root):
            if entry.name in seen_folders:
                continue
            manifest = entry / "bmod.toml"
            if not _safe_is_file(manifest):
                if _safe_is_file(entry / "SKILL.md"):
                    seen_folders.add(entry.name)
                continue
            seen_folders.add(entry.name)
            try:
                parsed = load_toml(manifest)
            except ConfigError:
                continue
            bmod_table = parsed.get("bmod")
            if not isinstance(bmod_table, dict):
                continue
            code = bmod_table.get("code")
            if not isinstance(code, str) or not code.strip():
                continue
            q_keys: set[str] = set()
            raw_questions = bmod_table.get("config_questions")
            if isinstance(raw_questions, list):
                for q in raw_questions:
                    if isinstance(q, dict) and isinstance(q.get("key"), str) and q["key"]:
                        q_keys.add(q["key"])
            d_keys: set[str] = set()
            d_open: set[str] = set()
            raw_defaults = bmod_table.get("config_defaults")
            if raw_defaults is not None:
                if not isinstance(raw_defaults, dict) or code in raw_defaults:
                    errors.append(
                        {
                            "kind": "invalid-module-defaults",
                            "file": str(manifest),
                            "key": f"modules.{code}",
                            "message": f"invalid [bmod.config_defaults] in {manifest}",
                        }
                    )
                else:
                    d_keys, d_open = _collect_table_keys_and_open_prefixes(raw_defaults)
            if code not in schemas:
                schemas[code] = (q_keys | d_keys, d_open)
    return schemas


def check_central_config(
    project_roots: Iterable[Path],
    *,
    skill_roots: Iterable[Path] | None = None,
) -> dict[str, Any]:
    """Validate `_bmad/custom/config*.toml` keys and structured `[core]` blocks against schemas and module manifests."""
    roots = tuple(project_roots)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, Any]] = []
    checked_files: list[str] = []

    if not roots:
        warnings.append(
            {
                "kind": "no-project-root",
                "message": "no _bmad/ project root found; central configuration was not checked",
            }
        )
        return {"ok": True, "checked_files": checked_files, "errors": errors, "warnings": warnings}

    module_schemas = _discover_module_schemas(skill_roots, roots, errors=errors)
    setup_core_keys: set[str] = set()
    setup_module_keys: dict[str, set[str]] = {}
    parse_error = False

    for root in roots:
        setup_cfg = root / "_bmad" / "config.toml"
        if not _safe_is_file(setup_cfg):
            continue
        try:
            setup_data = load_toml(setup_cfg)
        except ConfigError as error:
            parse_error = True
            errors.append({"kind": "invalid-toml", "file": str(setup_cfg), "key": "", "message": str(error)})
            continue
        setup_core = setup_data.get("core")
        if setup_core is not None and not isinstance(setup_core, dict):
            errors.append(
                {
                    "kind": "type-mismatch",
                    "file": str(setup_cfg),
                    "key": "core",
                    "message": f"`core` must be a table, got {type(setup_core).__name__}",
                }
            )
        elif isinstance(setup_core, dict):
            _check_core_preferences(setup_core, setup_cfg, errors, warnings)
            setup_core_keys.update(str(k) for k in setup_core)
            for key, value in setup_core.items():
                if key in ("project_name", "output_folder", "active_initiative") and not isinstance(value, str):
                    errors.append(
                        {
                            "kind": "type-mismatch",
                            "file": str(setup_cfg),
                            "key": f"core.{key}",
                            "message": f"`core.{key}` must be a string, got {type(value).__name__}",
                        }
                    )
                elif key in ("standalone", "projections") and not isinstance(value, bool):
                    errors.append(
                        {
                            "kind": "type-mismatch",
                            "file": str(setup_cfg),
                            "key": f"core.{key}",
                            "message": f"`core.{key}` must be a bool, got {type(value).__name__}",
                        }
                    )
        setup_mods = setup_data.get("modules")
        if isinstance(setup_mods, dict):
            for code, mod_table in setup_mods.items():
                if isinstance(mod_table, dict):
                    keys, _ = _collect_table_keys_and_open_prefixes(mod_table)
                    setup_module_keys.setdefault(str(code), set()).update(keys)

    for root in roots:
        targets: list[tuple[Path, bool]] = []
        team_cfg = project_team_config_path(root)
        if _safe_is_file(team_cfg):
            targets.append((team_cfg, False))
        user_cfg, user_is_fallback = _resolve_personal_custom_file(root, "config.user.toml")
        if user_cfg is not None and _safe_is_file(user_cfg):
            targets.append((user_cfg, user_is_fallback))

        for path, is_fallback in targets:
            checked_files.append(str(path))
            try:
                data = load_cross_boundary_toml(path) if is_fallback else load_toml(path)
            except ConfigError as error:
                parse_error = True
                errors.append({"kind": "invalid-toml", "file": str(path), "key": "", "message": str(error)})
                continue
            for top_key in sorted(set(data) - {"core", "modules"}):
                errors.append(
                    {
                        "kind": "unknown-top-level-key",
                        "file": str(path),
                        "key": top_key,
                        "message": f"unsupported top-level table `{top_key}` in {path}; expected `core` or `modules`",
                    }
                )
            if "core" in data:
                core_table = data["core"]
                if not isinstance(core_table, dict):
                    errors.append(
                        {
                            "kind": "type-mismatch",
                            "file": str(path),
                            "key": "core",
                            "message": f"`core` must be a table, got {type(core_table).__name__}",
                        }
                    )
                else:
                    _check_core_preferences(core_table, path, errors, warnings)
                    allowed_core = _CORE_CONFIG_KEYS | setup_core_keys
                    for key, value in core_table.items():
                        if key not in allowed_core:
                            errors.append(
                                {
                                    "kind": "unknown-core-key",
                                    "file": str(path),
                                    "key": f"core.{key}",
                                    "message": f"unknown central key `core.{key}` in {path}",
                                }
                            )
                        elif key in ("project_name", "output_folder", "active_initiative") and not isinstance(
                            value, str
                        ):
                            errors.append(
                                {
                                    "kind": "type-mismatch",
                                    "file": str(path),
                                    "key": f"core.{key}",
                                    "message": f"`core.{key}` must be a string, got {type(value).__name__}",
                                }
                            )
                        elif key in ("standalone", "projections") and not isinstance(value, bool):
                            errors.append(
                                {
                                    "kind": "type-mismatch",
                                    "file": str(path),
                                    "key": f"core.{key}",
                                    "message": f"`core.{key}` must be a bool, got {type(value).__name__}",
                                }
                            )
            if "modules" in data:
                mods_table = data["modules"]
                if not isinstance(mods_table, dict):
                    errors.append(
                        {
                            "kind": "type-mismatch",
                            "file": str(path),
                            "key": "modules",
                            "message": f"`modules` must be a table, got {type(mods_table).__name__}",
                        }
                    )
                else:
                    for code, mod_table in mods_table.items():
                        if not isinstance(mod_table, dict):
                            errors.append(
                                {
                                    "kind": "type-mismatch",
                                    "file": str(path),
                                    "key": f"modules.{code}",
                                    "message": f"`modules.{code}` must be a table, got {type(mod_table).__name__}",
                                }
                            )
                            continue
                        if code in module_schemas or code in setup_module_keys:
                            schema_keys, open_prefixes = module_schemas.get(code, (set(), set()))
                            allowed_mod = schema_keys | setup_module_keys.get(code, set())
                            override_keys, _ = _collect_table_keys_and_open_prefixes(mod_table)
                            for mod_key in sorted(override_keys):
                                if (
                                    mod_key in allowed_mod
                                    or any(mod_key == p or mod_key.startswith(f"{p}.") for p in open_prefixes)
                                    or any(ak.startswith(f"{mod_key}.") for ak in allowed_mod)
                                ):
                                    continue
                                errors.append(
                                    {
                                        "kind": "unknown-module-key",
                                        "file": str(path),
                                        "key": f"modules.{code}.{mod_key}",
                                        "message": f"unknown module setting `modules.{code}.{mod_key}` in {path}",
                                    }
                                )
                        elif module_schemas:
                            errors.append(
                                {
                                    "kind": "unknown-module",
                                    "file": str(path),
                                    "key": f"modules.{code}",
                                    "message": f"unknown module `{code}` in {path}; not found in installed module manifests",
                                }
                            )
                        else:
                            warnings.append(
                                {
                                    "kind": "unverified-module",
                                    "file": str(path),
                                    "key": f"modules.{code}",
                                    "message": (
                                        f"no installed module manifests found to verify `modules.{code}`; "
                                        "pass `--root <skills-dir>` when checking out-of-tree installs"
                                    ),
                                }
                            )

    if not parse_error:
        try:
            layers = central_config_layers_for_roots(roots, require_project=False, skill_roots=skill_roots)
            merged = merge_layers(layers)
        except ConfigError as error:
            errors.append({"kind": "invalid-central-config", "file": "", "key": "", "message": str(error)})
            merged = {}
            layers = ()
        core = merged.get("core") if isinstance(merged.get("core"), dict) else {}
        if "models" in core:
            try:
                resolve_models(layers)
            except ConfigError as error:
                errors.append({"kind": "invalid-core-block", "file": "", "key": "core.models", "message": str(error)})
            model_harnesses: set[str] = set()
            for layer in layers:
                layer_core = layer.get("core") if isinstance(layer, dict) else None
                layer_models = layer_core.get("models") if isinstance(layer_core, dict) else None
                if isinstance(layer_models, dict):
                    model_harnesses.update(str(k) for k in layer_models if k not in MODEL_TIERS and k != "seen_models")
            for harness_key in sorted(model_harnesses):
                try:
                    resolve_models(layers, harness=harness_key)
                except ConfigError as error:
                    errors.append(
                        {
                            "kind": "invalid-core-block",
                            "file": "",
                            "key": f"core.models.{harness_key}",
                            "message": str(error),
                        }
                    )
        if "capabilities" in core or "tooling" in core:
            try:
                resolve_capabilities(merged)
            except ConfigError as error:
                errors.append(
                    {"kind": "invalid-core-block", "file": "", "key": "core.capabilities", "message": str(error)}
                )
            raw_caps = core.get("capabilities")
            if isinstance(raw_caps, dict):
                for harness_key in sorted(str(k) for k in raw_caps if k not in _CAPABILITY_KEYS):
                    try:
                        resolve_capabilities(merged, harness=harness_key)
                    except ConfigError as error:
                        errors.append(
                            {
                                "kind": "invalid-core-block",
                                "file": "",
                                "key": f"core.capabilities.{harness_key}",
                                "message": str(error),
                            }
                        )
        if "knowledge_sources" in core:
            try:
                resolve_knowledge_sources(layers, project_root=roots[-1], include_disabled=True)
            except ConfigError as error:
                errors.append(
                    {
                        "kind": "invalid-core-block",
                        "file": "",
                        "key": "core.knowledge_sources",
                        "message": str(error),
                    }
                )
        if "artifact_destinations" in core:
            try:
                resolve_artifact_destinations(layers, project_root=roots[-1], include_disabled=True)
            except ConfigError as error:
                errors.append(
                    {
                        "kind": "invalid-core-block",
                        "file": "",
                        "key": "core.artifact_destinations",
                        "message": str(error),
                    }
                )

    link_diag = workspace_link_diagnostics(roots[-1])
    if link_diag is not None and link_diag.get("status") != "ok":
        warnings.append(
            {
                "kind": "broken-workspace-link",
                "file": str(link_diag.get("config", "")),
                "key": "bmad.workspace",
                "message": f"git config bmad.workspace target is unusable ({link_diag.get('status')}): {link_diag.get('raw', '')}",
            }
        )

    return {
        "ok": len(errors) == 0,
        "checked_files": checked_files,
        "errors": errors,
        "warnings": warnings,
    }


def _dedupe_strings(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def parse_literal_string_list(value: Any, *, label: str = "list") -> list[str]:
    """Normalize a list of literal strings (or single string) without splitting on `|`."""
    if value is None:
        return []
    if isinstance(value, str):
        cleaned = value.strip()
        return [cleaned] if cleaned else []
    if isinstance(value, list):
        items: list[str] = []
        for entry in value:
            if not isinstance(entry, str):
                raise ConfigError(f"{label} entries must be strings, got {type(entry).__name__}")
            cleaned = entry.strip()
            if cleaned:
                items.append(cleaned)
        return _dedupe_strings(items)
    raise ConfigError(f"{label} must be a string or list of strings, got {type(value).__name__}")


def parse_model_list(value: Any, *, label: str = "model tier") -> list[str]:
    """Normalize a string list (list of strings, single string, or pipe-delimited string) into an ordered list."""
    if value is None:
        return []
    raw_items: list[str] = []
    if isinstance(value, str):
        raw_items.extend(part.strip() for part in value.split("|"))
    elif isinstance(value, list):
        for entry in value:
            if not isinstance(entry, str):
                raise ConfigError(f"{label} entries must be strings, got {type(entry).__name__}")
            raw_items.extend(part.strip() for part in entry.split("|"))
    else:
        raise ConfigError(f"{label} must be a string or list of strings, got {type(value).__name__}")
    return _dedupe_strings(item for item in raw_items if item)


def _normalize_model_entry_dict(entry: dict[str, Any], *, label: str) -> dict[str, str]:
    allowed = {"model", "tool"}
    extra = set(entry) - allowed
    if extra:
        raise ConfigError(f"{label} entry has unsupported keys: {', '.join(sorted(extra))}")
    raw_model = entry.get("model", "")
    raw_tool = entry.get("tool", "")
    if not isinstance(raw_model, str):
        raise ConfigError(f"{label} entry `model` must be a string, got {type(raw_model).__name__}")
    if not isinstance(raw_tool, str):
        raise ConfigError(f"{label} entry `tool` must be a string, got {type(raw_tool).__name__}")
    model = raw_model.strip()
    tool = raw_tool.strip()
    if not model and not tool:
        raise ConfigError(f"{label} entry must specify a non-empty `model` or `tool`")
    out: dict[str, str] = {"model": model}
    if tool:
        out["tool"] = tool
    return out


def parse_model_entries(value: Any, *, label: str = "model tier") -> list[dict[str, str]]:
    """Normalize a tier value into ordered `{\"model\": ..., \"tool\"?: ...}` preference entries.

    Accepts:
      - `None` or `""` -> `[]`
      - A string (optionally `|`-delimited) -> native model entries
      - A dict `{\"model\"?: str, \"tool\"?: str}` -> single entry (with optional CLI/MCP `tool`)
      - A list mixing strings and dicts -> ordered preference entries, deduplicated by `(model, tool)`
    """
    if value is None:
        return []
    raw_entries: list[dict[str, str]] = []
    if isinstance(value, str):
        for part in value.split("|"):
            cleaned = part.strip()
            if cleaned:
                raw_entries.append({"model": cleaned})
    elif isinstance(value, dict):
        raw_entries.append(_normalize_model_entry_dict(value, label=label))
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                for part in item.split("|"):
                    cleaned = part.strip()
                    if cleaned:
                        raw_entries.append({"model": cleaned})
            elif isinstance(item, dict):
                raw_entries.append(_normalize_model_entry_dict(item, label=label))
            else:
                raise ConfigError(f"{label} entries must be strings or tables, got {type(item).__name__}")
    else:
        raise ConfigError(f"{label} must be a string, table, or list, got {type(value).__name__}")

    seen: set[tuple[str, str]] = set()
    deduped: list[dict[str, str]] = []
    for entry in raw_entries:
        key = (entry["model"], entry.get("tool", ""))
        if key not in seen:
            seen.add(key)
            deduped.append(entry)
    return deduped


def resolve_models(
    layers: Iterable[dict[str, Any]],
    *,
    harness: str | None = None,
) -> dict[str, Any]:
    """Resolve semantic model tiers with replace-per-tier precedence and fallback chaining.

    Precedence:
      - Across layers (project defaults -> team overrides -> project personal): a higher layer setting a tier
        replaces the lower layer's list (including an explicit empty list/string).
      - Within a harness: `[core.models.<harness>].<tier>` replaces `[core.models].<tier>` when set.
      - Fallback: `standard` empty -> `[]` (active session model); `quick`/`deep`/`router` empty -> `standard` -> `[]`.
    """
    slug = normalize_harness_slug(harness) if harness else None
    base_tiers: dict[str, list[dict[str, str]]] = {}
    harness_tiers: dict[str, list[dict[str, str]]] = {}
    seen_models: list[str] = []
    configured = False
    harness_configured = False

    for layer in layers:
        core = layer.get("core")
        if not isinstance(core, dict):
            continue
        models = core.get("models")
        if models is None:
            continue
        if not isinstance(models, dict):
            raise ConfigError(f"`core.models` must be a table, got {type(models).__name__}")
        for tier in MODEL_TIERS:
            if tier in models:
                base_tiers[tier] = parse_model_entries(models[tier], label=f"core.models.{tier}")
                configured = True
        if slug is not None and slug not in MODEL_TIERS and slug in models:
            harness_table = models[slug]
            if not isinstance(harness_table, dict):
                raise ConfigError(f"`core.models.{slug}` must be a table, got {type(harness_table).__name__}")
            configured = True
            harness_configured = True
            for tier in MODEL_TIERS:
                if tier in harness_table:
                    harness_tiers[tier] = parse_model_entries(
                        harness_table[tier],
                        label=f"core.models.{slug}.{tier}",
                    )
            if "seen_models" in harness_table:
                seen_models.extend(
                    parse_literal_string_list(
                        harness_table["seen_models"],
                        label=f"core.models.{slug}.seen_models",
                    )
                )

    explicit: dict[str, list[dict[str, str]]] = {}
    for tier in MODEL_TIERS:
        if tier in harness_tiers:
            explicit[tier] = [dict(item) for item in harness_tiers[tier]]
        elif tier in base_tiers:
            explicit[tier] = [dict(item) for item in base_tiers[tier]]
        else:
            explicit[tier] = []

    standard = [dict(item) for item in explicit["standard"]]
    effective = {
        "quick": [dict(item) for item in (explicit["quick"] or standard)],
        "standard": standard,
        "deep": [dict(item) for item in (explicit["deep"] or standard)],
        "router": [dict(item) for item in (explicit["router"] or standard)],
    }

    return {
        "harness": slug,
        "configured": configured,
        "harness_configured": harness_configured,
        "tiers": effective,
        "explicit": explicit,
        "seen_models": _dedupe_strings(seen_models),
    }


def _normalize_capability_toggle_partial(value: Any, *, field_name: str, label: str) -> dict[str, Any]:
    """Validate only the supplied fields of a capability toggle so partial harness overrides preserve inherited keys."""
    if isinstance(value, bool):
        return {"enabled": value}
    if isinstance(value, dict):
        result = dict(value)
        if "enabled" in value:
            if not isinstance(value["enabled"], bool):
                raise ConfigError(f"`{label}.enabled` must be a boolean, got {type(value['enabled']).__name__}")
            result["enabled"] = value["enabled"]
        if field_name in value:
            if not isinstance(value[field_name], str):
                raise ConfigError(f"`{label}.{field_name}` must be a string, got {type(value[field_name]).__name__}")
            result[field_name] = value[field_name]
        return result
    raise ConfigError(f"`{label}` must be a table or boolean, got {type(value).__name__}")


def _extract_capabilities_table(table: dict[str, Any], *, prefix: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in ("subagents", "inline_visuals"):
        if key in table:
            value = table[key]
            if not isinstance(value, bool):
                raise ConfigError(f"`{prefix}.{key}` must be a boolean, got {type(value).__name__}")
            out[key] = value
    if "computer_use" in table:
        out["computer_use"] = _normalize_capability_toggle_partial(
            table["computer_use"], field_name="tool", label=f"{prefix}.computer_use"
        )
    if "browser_interaction" in table:
        out["browser_interaction"] = _normalize_capability_toggle_partial(
            table["browser_interaction"], field_name="provider", label=f"{prefix}.browser_interaction"
        )
    return out


def _filter_tool_entries(entries: Any, *, ignore_lower: set[str], label: str) -> list[dict[str, Any]]:
    if entries is None:
        return []
    if not isinstance(entries, list):
        raise ConfigError(f"`{label}` must be an array of tables, got {type(entries).__name__}")
    filtered: list[dict[str, Any]] = []
    for item in entries:
        if not isinstance(item, dict):
            raise ConfigError(f"`{label}` items must be tables, got {type(item).__name__}")
        entry_id = item.get("id")
        if not isinstance(entry_id, str) or not entry_id.strip():
            raise ConfigError(f"`{label}` items must include a non-empty string `id`")
        if entry_id.strip().lower() in ignore_lower:
            continue
        filtered.append(copy.deepcopy(item))
    return filtered


def resolve_capabilities(
    merged: dict[str, Any],
    *,
    harness: str | None = None,
) -> dict[str, Any]:
    """Resolve interactive harness capabilities (with optional per-harness override) and filtered tooling."""
    slug = normalize_harness_slug(harness) if harness else None
    core = merged.get("core") if isinstance(merged.get("core"), dict) else {}

    raw_caps = core.get("capabilities")
    raw_tooling = core.get("tooling")

    combined_caps: dict[str, Any] = {}
    if raw_caps is not None:
        if not isinstance(raw_caps, dict):
            raise ConfigError(f"`core.capabilities` must be a table, got {type(raw_caps).__name__}")
        base_caps = _extract_capabilities_table(raw_caps, prefix="core.capabilities")
        combined_caps = structural_merge(combined_caps, base_caps)
        if slug is not None and slug in raw_caps and slug not in _CAPABILITY_KEYS:
            harness_caps_raw = raw_caps[slug]
            if not isinstance(harness_caps_raw, dict):
                raise ConfigError(f"`core.capabilities.{slug}` must be a table, got {type(harness_caps_raw).__name__}")
            harness_caps = _extract_capabilities_table(harness_caps_raw, prefix=f"core.capabilities.{slug}")
            combined_caps = structural_merge(combined_caps, harness_caps)

    configured = bool(combined_caps)
    default_caps: dict[str, Any] = {
        "subagents": None,
        "inline_visuals": None,
        "computer_use": {"enabled": False, "tool": ""},
        "browser_interaction": {"enabled": False, "provider": ""},
    }
    capabilities = structural_merge(default_caps, combined_caps)

    ignore: list[str] = []
    preferred: dict[str, str] = {}
    clis: dict[str, bool] = {}
    deep_research: list[dict[str, Any]] = []
    media: list[dict[str, Any]] = []
    external_services: list[dict[str, Any]] = []
    tooling_configured = False

    if raw_tooling is not None:
        if not isinstance(raw_tooling, dict):
            raise ConfigError(f"`core.tooling` must be a table, got {type(raw_tooling).__name__}")
        tooling_configured = bool(raw_tooling)
        if "ignore" in raw_tooling:
            ignore = parse_literal_string_list(raw_tooling["ignore"], label="core.tooling.ignore")
        ignore_lower = {item.lower() for item in ignore}

        raw_preferred = raw_tooling.get("preferred")
        if raw_preferred is not None:
            if not isinstance(raw_preferred, dict):
                raise ConfigError(f"`core.tooling.preferred` must be a table, got {type(raw_preferred).__name__}")
            for domain, tool_name in raw_preferred.items():
                if not isinstance(tool_name, str):
                    raise ConfigError(
                        f"`core.tooling.preferred.{domain}` must be a string, got {type(tool_name).__name__}"
                    )
                cleaned = tool_name.strip()
                if cleaned and cleaned.lower() not in ignore_lower:
                    preferred[str(domain)] = cleaned

        raw_clis = raw_tooling.get("clis")
        if raw_clis is not None:
            if not isinstance(raw_clis, dict):
                raise ConfigError(f"`core.tooling.clis` must be a table, got {type(raw_clis).__name__}")
            for cli_name, available in raw_clis.items():
                if not isinstance(available, bool):
                    raise ConfigError(
                        f"`core.tooling.clis.{cli_name}` must be a boolean, got {type(available).__name__}"
                    )
                if str(cli_name).lower() in ignore_lower:
                    continue
                if available:
                    clis[str(cli_name)] = True

        deep_research = _filter_tool_entries(
            raw_tooling.get("deep_research"), ignore_lower=ignore_lower, label="core.tooling.deep_research"
        )
        media = _filter_tool_entries(raw_tooling.get("media"), ignore_lower=ignore_lower, label="core.tooling.media")
        external_services = _filter_tool_entries(
            raw_tooling.get("external_services"), ignore_lower=ignore_lower, label="core.tooling.external_services"
        )

    return {
        "harness": slug,
        "configured": configured,
        "tooling_configured": tooling_configured,
        "capabilities": capabilities,
        "tooling": {
            "preferred": preferred,
            "clis": clis,
            "deep_research": deep_research,
            "media": media,
            "external_services": external_services,
            "ignore": ignore,
        },
    }


def validate_entry_id(entry_id: Any, *, label: str) -> str:
    """Validate a lowercase kebab/snake-case identifier for keyed central config entries."""
    if not isinstance(entry_id, str) or not _ENTRY_ID_RE.match(entry_id):
        raise ConfigError(
            f"`{label}` id {entry_id!r} must match `^[a-z0-9][a-z0-9_-]*$` (lowercase letters, digits, `-`, `_`)"
        )
    return entry_id


def _normalize_tag_list(value: Any, *, label: str) -> list[str]:
    return _dedupe_strings(tag.lower() for tag in parse_literal_string_list(value, label=label))


def expand_config_path(raw: str, *, project_root: Path | None = None) -> str:
    """Expand `{project-root}` and `~` in a path target, normalizing relative paths against `project_root`."""
    expanded = raw.strip()
    if project_root is not None:
        fallback = resolve_worktree_path_fallback(expanded, project_root)
        if fallback is not None:
            return fallback.as_posix()
    if "{project-root}" in expanded and project_root is not None:
        expanded = expanded.replace("{project-root}", project_root.as_posix())
    if expanded.startswith("~"):
        tilde_norm = expanded.replace("\\", "/") if expanded.startswith("~\\") else expanded
        try:
            expanded = str(Path(tilde_norm).expanduser())
        except (RuntimeError, OSError):
            return tilde_norm
        if expanded.startswith("~"):
            return expanded
    if "{project-root}" in expanded:
        return expanded
    candidate = Path(expanded)
    if not candidate.is_absolute() and project_root is not None:
        candidate = project_root / candidate
    if candidate.is_absolute() and ".." in candidate.parts:
        return candidate.resolve().as_posix()
    return Path(os.path.normpath(str(candidate))).as_posix()


def validate_knowledge_source_partial(entry_id: str, raw: Any, *, label: str) -> dict[str, Any]:
    """Validate supplied fields of a `[core.knowledge_sources.<id>]` table (allows sparse layer overrides)."""
    validate_entry_id(entry_id, label=label)
    if not isinstance(raw, dict):
        raise ConfigError(f"`{label}.{entry_id}` must be a table, got {type(raw).__name__}")
    if not raw:
        raise ConfigError(f"`{label}.{entry_id}` must not be an empty table")
    extra = set(raw) - _KNOWLEDGE_SOURCE_FIELDS
    if extra:
        raise ConfigError(f"`{label}.{entry_id}` has unsupported keys: {', '.join(sorted(extra))}")
    clean: dict[str, Any] = {}
    if "kind" in raw:
        kind = raw["kind"]
        if not isinstance(kind, str) or kind not in KNOWLEDGE_SOURCE_KINDS:
            raise ConfigError(
                f"`{label}.{entry_id}.kind` must be one of {', '.join(KNOWLEDGE_SOURCE_KINDS)}, got {kind!r}"
            )
        clean["kind"] = kind
    if "target" in raw:
        target = raw["target"]
        if not isinstance(target, str) or not target.strip():
            raise ConfigError(f"`{label}.{entry_id}.target` must be a non-empty string")
        clean["target"] = target.strip()
    if "tool" in raw:
        tool = raw["tool"]
        if not isinstance(tool, str):
            raise ConfigError(f"`{label}.{entry_id}.tool` must be a string, got {type(tool).__name__}")
        clean["tool"] = tool.strip()
    if "scope" in raw:
        clean["scope"] = _normalize_tag_list(raw["scope"], label=f"{label}.{entry_id}.scope")
    if "guidance" in raw:
        guidance = raw["guidance"]
        if not isinstance(guidance, str):
            raise ConfigError(f"`{label}.{entry_id}.guidance` must be a string, got {type(guidance).__name__}")
        clean["guidance"] = guidance.strip()
    if "mode" in raw:
        mode = raw["mode"]
        if not isinstance(mode, str) or mode not in KNOWLEDGE_SOURCE_MODES:
            raise ConfigError(
                f"`{label}.{entry_id}.mode` must be one of {', '.join(KNOWLEDGE_SOURCE_MODES)}, got {mode!r}"
            )
        clean["mode"] = mode
    return clean


def validate_artifact_destination_partial(entry_id: str, raw: Any, *, label: str) -> dict[str, Any]:
    """Validate supplied fields of a `[core.artifact_destinations.<id>]` table (allows sparse layer overrides)."""
    validate_entry_id(entry_id, label=label)
    if not isinstance(raw, dict):
        raise ConfigError(f"`{label}.{entry_id}` must be a table, got {type(raw).__name__}")
    if not raw:
        raise ConfigError(f"`{label}.{entry_id}` must not be an empty table")
    extra = set(raw) - _ARTIFACT_DESTINATION_FIELDS
    if extra:
        raise ConfigError(f"`{label}.{entry_id}` has unsupported keys: {', '.join(sorted(extra))}")
    clean: dict[str, Any] = {}
    if "kind" in raw:
        kind = raw["kind"]
        if not isinstance(kind, str) or kind not in ARTIFACT_DESTINATION_KINDS:
            raise ConfigError(
                f"`{label}.{entry_id}.kind` must be one of {', '.join(ARTIFACT_DESTINATION_KINDS)}, got {kind!r}"
            )
        clean["kind"] = kind
    if "target" in raw:
        target = raw["target"]
        if not isinstance(target, str) or not target.strip():
            raise ConfigError(f"`{label}.{entry_id}.target` must be a non-empty string")
        clean["target"] = target.strip()
    if "for" in raw:
        clean["for"] = _normalize_tag_list(raw["for"], label=f"{label}.{entry_id}.for")
    if "tool" in raw:
        tool = raw["tool"]
        if not isinstance(tool, str):
            raise ConfigError(f"`{label}.{entry_id}.tool` must be a string, got {type(tool).__name__}")
        clean["tool"] = tool.strip()
    if "format" in raw:
        fmt = raw["format"]
        if not isinstance(fmt, str) or fmt not in ARTIFACT_DESTINATION_FORMATS:
            raise ConfigError(
                f"`{label}.{entry_id}.format` must be one of {', '.join(ARTIFACT_DESTINATION_FORMATS)}, got {fmt!r}"
            )
        clean["format"] = fmt
    if "mode" in raw:
        mode = raw["mode"]
        if not isinstance(mode, str) or mode not in ARTIFACT_DESTINATION_MODES:
            raise ConfigError(
                f"`{label}.{entry_id}.mode` must be one of {', '.join(ARTIFACT_DESTINATION_MODES)}, got {mode!r}"
            )
        clean["mode"] = mode
    if "guidance" in raw:
        guidance = raw["guidance"]
        if not isinstance(guidance, str):
            raise ConfigError(f"`{label}.{entry_id}.guidance` must be a string, got {type(guidance).__name__}")
        clean["guidance"] = guidance.strip()
    return clean


def _tooling_index(merged: dict[str, Any]) -> tuple[set[str], dict[str, bool], dict[str, dict[str, Any]]]:
    """Extract Story 11 tooling ignore set, CLI states, and external_services by lowercase id."""
    core = merged.get("core")
    raw_tooling = core.get("tooling") if isinstance(core, dict) else None
    if raw_tooling is None:
        return set(), {}, {}
    if not isinstance(raw_tooling, dict):
        raise ConfigError(f"`core.tooling` must be a table, got {type(raw_tooling).__name__}")

    ignore_lower: set[str] = set()
    if "ignore" in raw_tooling:
        ignore_lower = {
            item.lower() for item in parse_literal_string_list(raw_tooling["ignore"], label="core.tooling.ignore")
        }

    clis: dict[str, bool] = {}
    raw_clis = raw_tooling.get("clis")
    if isinstance(raw_clis, dict):
        for name, enabled in raw_clis.items():
            if isinstance(enabled, bool):
                clis[str(name).lower()] = enabled

    services: dict[str, dict[str, Any]] = {}
    raw_services = raw_tooling.get("external_services")
    if isinstance(raw_services, list):
        for item in raw_services:
            if not isinstance(item, dict):
                continue
            entry_id = item.get("id")
            if isinstance(entry_id, str) and entry_id.strip():
                services[entry_id.strip().lower()] = copy.deepcopy(item)

    return ignore_lower, clis, services


def _service_matches_entry_kind(entry_kind: str, service_kind: str) -> bool:
    if entry_kind == "mcp":
        return service_kind == "mcp"
    if entry_kind == "cli":
        return service_kind == "cli"
    if entry_kind == "host":
        return service_kind in ("mcp", "cli")
    return False


def _enrich_with_tooling(
    entry: dict[str, Any],
    *,
    ignore_lower: set[str],
    clis: dict[str, bool],
    services: dict[str, dict[str, Any]],
) -> None:
    """Attach Story 11 availability metadata (`available`, `ignored`, optional `service`) for `entry['tool']`."""
    tool = entry.get("tool", "")
    entry_kind = entry.get("kind", "")
    if not tool:
        entry["available"] = None
        entry["ignored"] = False
        return
    tool_lower = tool.lower()
    if tool_lower in ignore_lower:
        entry["available"] = False
        entry["ignored"] = True
        return
    entry["ignored"] = False

    if tool_lower in services:
        service = services[tool_lower]
        service_kind = str(service.get("kind", "")).lower()
        if _service_matches_entry_kind(entry_kind, service_kind):
            invoke_lower = str(service.get("invoke", "")).strip().lower()
            if invoke_lower and invoke_lower in ignore_lower:
                entry["available"] = False
                entry["ignored"] = True
                return
            entry["service"] = copy.deepcopy(service)
            if service_kind == "cli" and invoke_lower and invoke_lower in clis:
                entry["available"] = clis[invoke_lower]
            else:
                entry["available"] = True
            return

    if entry_kind in ("cli", "host") and tool_lower in clis:
        entry["available"] = clis[tool_lower]
        return
    entry["available"] = None


def _normalize_filter_tags(value: Iterable[str] | str | None, *, label: str) -> list[str]:
    """Normalize an optional filter tag argument; rejects empty/whitespace-only filters instead of failing open."""
    if value is None:
        return []
    raw_list = [value] if isinstance(value, str) else list(value)
    if not raw_list:
        return []
    normalized = _normalize_tag_list(raw_list, label=label)
    if not normalized:
        raise ConfigError(f"`{label}` filter must contain at least one non-empty tag")
    return normalized


def merge_legacy_external_sources(
    resolved_sources: Iterable[dict[str, Any]],
    legacy_external_sources: Any,
) -> list[dict[str, Any]]:
    """Combine structured central `knowledge_sources` with legacy per-skill `workflow.external_sources` strings."""
    combined: list[dict[str, Any]] = []
    for source in resolved_sources:
        item = copy.deepcopy(source)
        item["origin"] = "central"
        combined.append(item)
    legacy_items = parse_literal_string_list(legacy_external_sources, label="workflow.external_sources")
    for directive in legacy_items:
        combined.append({"origin": "legacy", "directive": directive})
    return combined


def merge_legacy_external_handoffs(
    resolved_destinations: Iterable[dict[str, Any]],
    legacy_external_handoffs: Any,
) -> list[dict[str, Any]]:
    """Combine structured central `artifact_destinations` with legacy per-skill `workflow.external_handoffs` strings."""
    combined: list[dict[str, Any]] = []
    for dest in resolved_destinations:
        item = copy.deepcopy(dest)
        item["origin"] = "central"
        combined.append(item)
    legacy_items = parse_literal_string_list(legacy_external_handoffs, label="workflow.external_handoffs")
    for directive in legacy_items:
        combined.append({"origin": "legacy", "directive": directive, "requires_confirmation": True})
    return combined


def resolve_knowledge_sources(
    layers: Iterable[dict[str, Any]],
    *,
    scopes: Iterable[str] | None = None,
    project_root: Path | None = None,
    include_disabled: bool = False,
    include_general: bool = True,
    legacy_external_sources: Any = None,
) -> dict[str, Any]:
    """Resolve `[core.knowledge_sources.<id>]` across central config layers with replace-per-field semantics."""
    layer_list = list(layers)
    merged_entries: dict[str, dict[str, Any]] = {}
    configured = False

    for layer in layer_list:
        core = layer.get("core")
        if not isinstance(core, dict):
            continue
        raw_sources = core.get("knowledge_sources")
        if raw_sources is None:
            continue
        if not isinstance(raw_sources, dict):
            raise ConfigError(f"`core.knowledge_sources` must be a table, got {type(raw_sources).__name__}")
        for entry_id, raw_entry in raw_sources.items():
            partial = validate_knowledge_source_partial(entry_id, raw_entry, label="core.knowledge_sources")
            configured = True
            existing = merged_entries.setdefault(entry_id, {})
            for field, value in partial.items():
                existing[field] = copy.deepcopy(value)

    merged_all = merge_layers(layer_list)
    ignore_lower, clis, services = _tooling_index(merged_all)
    requested_scopes = _normalize_filter_tags(scopes, label="scopes")
    requested_scope_set = set(requested_scopes)

    sources: list[dict[str, Any]] = []
    disabled_ids: list[str] = []

    for entry_id, raw_final in merged_entries.items():
        mode = raw_final.get("mode", "active")
        if mode == "disabled":
            disabled_ids.append(entry_id)
            if not include_disabled:
                continue
        else:
            if "kind" not in raw_final:
                raise ConfigError(f"`core.knowledge_sources.{entry_id}` is missing required `kind`")
            if "target" not in raw_final:
                raise ConfigError(f"`core.knowledge_sources.{entry_id}` is missing required `target`")

        entry: dict[str, Any] = {
            "id": entry_id,
            "kind": raw_final.get("kind", ""),
            "target": raw_final.get("target", ""),
            "tool": raw_final.get("tool", ""),
            "scope": list(raw_final.get("scope", [])),
            "guidance": raw_final.get("guidance", ""),
            "mode": mode,
        }
        if entry["kind"] == "path" and entry["target"]:
            entry["resolved_target"] = expand_config_path(entry["target"], project_root=project_root)
        _enrich_with_tooling(entry, ignore_lower=ignore_lower, clis=clis, services=services)

        entry_scopes = set(entry["scope"])
        if not include_general and not entry_scopes:
            continue
        if requested_scope_set:
            matches = (
                "*" in entry_scopes
                or bool(entry_scopes & requested_scope_set)
                or (include_general and not entry_scopes)
            )
            if not matches:
                continue

        sources.append(entry)

    result: dict[str, Any] = {
        "configured": configured,
        "sources": sources,
        "disabled_ids": disabled_ids,
    }
    if requested_scopes:
        result["scopes"] = requested_scopes
    if legacy_external_sources is not None:
        result["combined"] = merge_legacy_external_sources(sources, legacy_external_sources)
    return result


def resolve_artifact_destinations(
    layers: Iterable[dict[str, Any]],
    *,
    categories: Iterable[str] | None = None,
    artifact_format: str | None = None,
    modes: Iterable[str] | None = None,
    project_root: Path | None = None,
    include_disabled: bool = False,
    legacy_external_handoffs: Any = None,
) -> dict[str, Any]:
    """Resolve `[core.artifact_destinations.<id>]` across layers with routing filters and safety metadata."""
    if artifact_format is not None and artifact_format not in ARTIFACT_DESTINATION_FORMATS:
        raise ConfigError(
            f"invalid artifact format {artifact_format!r}; expected one of {', '.join(ARTIFACT_DESTINATION_FORMATS)}"
        )
    requested_modes: list[str] = []
    if modes:
        for mode_item in modes:
            if mode_item not in ARTIFACT_DESTINATION_MODES:
                raise ConfigError(
                    f"invalid destination mode {mode_item!r}; expected one of {', '.join(ARTIFACT_DESTINATION_MODES)}"
                )
            if mode_item not in requested_modes:
                requested_modes.append(mode_item)
    requested_mode_set = set(requested_modes)

    layer_list = list(layers)
    merged_entries: dict[str, dict[str, Any]] = {}
    configured = False

    for layer in layer_list:
        core = layer.get("core")
        if not isinstance(core, dict):
            continue
        raw_dests = core.get("artifact_destinations")
        if raw_dests is None:
            continue
        if not isinstance(raw_dests, dict):
            raise ConfigError(f"`core.artifact_destinations` must be a table, got {type(raw_dests).__name__}")
        for entry_id, raw_entry in raw_dests.items():
            partial = validate_artifact_destination_partial(entry_id, raw_entry, label="core.artifact_destinations")
            configured = True
            existing = merged_entries.setdefault(entry_id, {})
            for field, value in partial.items():
                existing[field] = copy.deepcopy(value)

    merged_all = merge_layers(layer_list)
    ignore_lower, clis, services = _tooling_index(merged_all)
    requested_categories = _normalize_filter_tags(categories, label="for")
    requested_category_set = set(requested_categories)

    destinations: list[dict[str, Any]] = []
    disabled_ids: list[str] = []

    for entry_id, raw_final in merged_entries.items():
        mode = raw_final.get("mode", "ask")
        if mode == "disabled":
            disabled_ids.append(entry_id)
            if not include_disabled and "disabled" not in requested_mode_set:
                continue
        else:
            if "kind" not in raw_final:
                raise ConfigError(f"`core.artifact_destinations.{entry_id}` is missing required `kind`")
            if "target" not in raw_final:
                raise ConfigError(f"`core.artifact_destinations.{entry_id}` is missing required `target`")
            if not raw_final.get("for"):
                raise ConfigError(
                    f'`core.artifact_destinations.{entry_id}` requires a non-empty `for` list (or `["*"]`)'
                )

        kind = raw_final.get("kind", "")
        fmt = raw_final.get("format") or ("html" if kind == "host" else "markdown")
        entry: dict[str, Any] = {
            "id": entry_id,
            "kind": kind,
            "target": raw_final.get("target", ""),
            "for": list(raw_final.get("for", [])),
            "tool": raw_final.get("tool", ""),
            "format": fmt,
            "mode": mode,
            "requires_confirmation": mode != "auto",
            "guidance": raw_final.get("guidance", ""),
        }
        if kind == "path" and entry["target"]:
            entry["resolved_target"] = expand_config_path(entry["target"], project_root=project_root)
        _enrich_with_tooling(entry, ignore_lower=ignore_lower, clis=clis, services=services)
        if entry["ignored"]:
            entry["requires_confirmation"] = True

        if requested_mode_set and mode not in requested_mode_set:
            continue

        if requested_category_set:
            entry_cats = set(entry["for"])
            if "*" not in entry_cats and not (entry_cats & requested_category_set):
                continue

        if artifact_format is not None and artifact_format != "both":
            if entry["format"] not in (artifact_format, "both"):
                continue

        destinations.append(entry)

    result: dict[str, Any] = {
        "configured": configured,
        "policy": {
            "canonical_source": "local",
            "default_mode": "ask",
            "confirm_unless_auto": True,
            "never_auto_draft": True,
        },
        "destinations": destinations,
        "disabled_ids": disabled_ids,
    }
    if requested_categories:
        result["for"] = requested_categories
    if artifact_format is not None:
        result["format"] = artifact_format
    if requested_modes:
        result["modes"] = requested_modes
    if legacy_external_handoffs is not None:
        result["combined"] = merge_legacy_external_handoffs(destinations, legacy_external_handoffs)
    return result
