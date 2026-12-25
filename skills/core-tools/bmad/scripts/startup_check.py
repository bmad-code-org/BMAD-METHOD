#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Fast deterministic startup check, 24h ephemeral update cache, per-version snooze, and onboarding state.

Runs in parallel with Turn-1 reads for the BMad Agent:
- Checks high-signal local blockers offline (`missing_bmad`, stale/missing `_bmad/` scripts).
- Checks installed modules' remote update sources concurrently with a 24h ephemeral OS cache.
- Stores durable personal state (`first_run_offered`, `[dismissed_versions]`) in
  `_bmad/custom/bmad-state.user.toml` only when `_bmad/` exists and `.gitignore` protects `*.user.toml`
  (falling back to the OS cache dir so `git status` stays clean).
- Stores one-time star and language offers in `cache_dir() / "user-state.toml"`, falling back to
  per-project state when the OS cache directory is unwritable.
- Returns language guidance and optional notices separately from required actions.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import stat
import sys
import time
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from config_utils import (  # noqa: E402
    LANGUAGE_KEYS,
    ConfigError,
    find_git_repo_root,
    find_linked_workspace_root,
    find_local_bmad_root,
    find_project_root,
    find_worktree_boundary,
    find_worktree_root,
    project_language_report,
)

STATE_FILENAME = "bmad-state.user.toml"
USER_STATE_FILENAME = "user-state.toml"
PERSONAL_OFFERS = ("star_prompted", "language_offered")
GITIGNORE_COVERS_STATE = frozenset({"*.user.toml", STATE_FILENAME, "*.toml", "*"})
DEFAULT_CACHE_TTL = 24 * 60 * 60
DEFAULT_TIMEOUT = 2.5


def _load_setup():
    spec = importlib.util.spec_from_file_location("bmad_setup", Path(__file__).resolve().with_name("setup.py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_setup = _load_setup()


def project_hash(project_root: Path) -> str:
    try:
        resolved = project_root.resolve()
    except OSError:
        resolved = project_root
    return hashlib.sha256(str(resolved).encode("utf-8")).hexdigest()[:16]


def cache_dir() -> Path | None:
    xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
    if xdg:
        return Path(xdg) / "bmad"
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return Path(local_app_data) / "bmad" / "cache"
    try:
        home = Path.home()
    except (RuntimeError, OSError):
        return None
    if sys.platform == "darwin":
        return home / "Library" / "Caches" / "bmad"
    return home / ".cache" / "bmad"


def _is_safe_cache_dir(directory: Path) -> bool:
    """Reject missing, symlinked, or foreign-owned cache directories."""
    try:
        if _setup.is_link(directory):
            return False
        st = os.lstat(directory)
    except OSError:
        return False
    if not stat.S_ISDIR(st.st_mode):
        return False
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        return False
    return True


def _ensure_private_cache_dir(directory: Path) -> bool:
    """Create a private per-user cache directory and verify it is a plain directory owned by the current user."""
    try:
        if _setup.is_link(directory):
            return False
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False
    if not _is_safe_cache_dir(directory):
        return False
    if hasattr(os, "getuid"):
        try:
            os.chmod(directory, 0o700)
        except OSError:
            return False
    return True


def _atomic_write_file(target: Path, content: str, *, mode: int = 0o600) -> None:
    """Atomically replace `target` via a temp file in the same directory, refusing symlink targets."""
    if _setup.is_link(target):
        raise OSError(f"refusing to write symlinked file: {target}")
    tmp = target.with_name(f".{target.name}.{os.urandom(6).hex()}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(tmp, flags, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        if _setup.is_link(target):
            raise OSError(f"refusing to replace symlinked file: {target}")
        os.replace(tmp, target)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _safe_write_cache_file(target: Path, content: str) -> None:
    """Atomically write `content` inside a private cache directory, refusing symlink targets."""
    if not _ensure_private_cache_dir(target.parent):
        raise OSError(f"unsafe cache directory: {target.parent}")
    _atomic_write_file(target, content, mode=0o600)


def updates_cache_path(project_root: Path) -> Path | None:
    base = cache_dir()
    return base / f"updates-{project_hash(project_root)}.json" if base is not None else None


def fallback_state_path(project_root: Path) -> Path | None:
    base = cache_dir()
    return base / f"state-{project_hash(project_root)}.toml" if base is not None else None


def project_state_path(project_root: Path) -> Path:
    return project_root / "_bmad" / "custom" / STATE_FILENAME


def user_state_path() -> Path | None:
    base = cache_dir()
    return base / USER_STATE_FILENAME if base is not None else None


def gitignore_covers_state(project_root: Path) -> bool:
    """True only when `_bmad/custom/.gitignore` specifically ignores `STATE_FILENAME` without a later negation."""
    gitignore = project_root / "_bmad" / "custom" / ".gitignore"
    try:
        if _setup.is_link(gitignore) or not gitignore.is_file():
            return False
        raw_lines = gitignore.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return False
    covered = False
    for raw in raw_lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("!"):
            if line[1:].strip() in GITIGNORE_COVERS_STATE:
                covered = False
        elif line in GITIGNORE_COVERS_STATE:
            covered = True
    return covered


def can_write_project_state(project_root: Path) -> bool:
    """True only when `_bmad/custom/` is a plain directory whose `.gitignore` protects `STATE_FILENAME`."""
    bmad = project_root / "_bmad"
    custom = bmad / "custom"
    state_file = custom / STATE_FILENAME
    try:
        if not bmad.is_dir() or _setup.is_link(bmad):
            return False
        if not custom.is_dir() or _setup.is_link(custom):
            return False
        if _setup.is_link(state_file) or (state_file.exists() and not state_file.is_file()):
            return False
    except OSError:
        return False
    return gitignore_covers_state(project_root)


def _read_state_file(path: Path, *, require_private_dir: bool = False) -> dict[str, object]:
    if require_private_dir and not _is_safe_cache_dir(path.parent):
        return {}
    try:
        if not path.is_file() or _setup.is_link(path):
            return {}
    except OSError:
        return {}
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _merge_dismissed_version(existing: str | None, candidate: str) -> str:
    if existing is None:
        return candidate
    cmp = _setup.compare_semver(candidate, existing)
    if cmp is not None:
        return candidate if cmp > 0 else existing
    return candidate


def load_user_state() -> dict[str, object]:
    """Read machine-level personal state from `cache_dir() / USER_STATE_FILENAME`."""
    target = user_state_path()
    data = _read_state_file(target, require_private_dir=True) if target is not None else {}
    return {key: data.get(key) is True for key in PERSONAL_OFFERS}


def save_user_state(state: dict[str, object]) -> tuple[Path | None, str]:
    """Persist machine-level personal state to `cache_dir() / USER_STATE_FILENAME`."""
    payload = {key: True for key in PERSONAL_OFFERS if state.get(key)}
    rendered = _setup.render_toml(payload) if payload else ""
    target = user_state_path()
    if target is None:
        return None, "unwritable"
    try:
        _safe_write_cache_file(target, rendered)
        return target, "user-cache"
    except OSError:
        return None, "unwritable"


def load_state(project_root: Path) -> dict[str, object]:
    """Read personal onboarding and dismissed-version state from cache fallback + project state."""
    merged_dismissed: dict[str, str] = {}
    first_run_offered = False
    offers = dict.fromkeys(PERSONAL_OFFERS, False)
    fallback_path = fallback_state_path(project_root)
    project = (project_state_path(project_root), False)
    if fallback_path is None:
        ordered: tuple[tuple[Path, bool], ...] = (project,)
    else:
        fallback = (fallback_path, True)
        ordered = (fallback, project) if can_write_project_state(project_root) else (project, fallback)
    for path, require_private_dir in ordered:
        data = _read_state_file(path, require_private_dir=require_private_dir)
        if not data:
            continue
        if isinstance(data.get("first_run_offered"), bool) and data["first_run_offered"]:
            first_run_offered = True
        for key in PERSONAL_OFFERS:
            if data.get(key) is True:
                offers[key] = True
        dismissed = data.get("dismissed_versions")
        if isinstance(dismissed, dict):
            for key, value in dismissed.items():
                if isinstance(key, str) and isinstance(value, str) and key and value:
                    merged_dismissed[key] = _merge_dismissed_version(merged_dismissed.get(key), value)
    return {
        "first_run_offered": first_run_offered,
        **offers,
        "dismissed_versions": merged_dismissed,
    }


def save_state(project_root: Path, state: dict[str, object]) -> tuple[Path | None, str]:
    """Persist personal state to `_bmad/custom/bmad-state.user.toml` when gitignored, else private OS cache."""
    payload: dict[str, object] = {}
    if state.get("first_run_offered"):
        payload["first_run_offered"] = True
    payload.update({key: True for key in PERSONAL_OFFERS if state.get(key)})
    dismissed = state.get("dismissed_versions")
    if isinstance(dismissed, dict) and dismissed:
        payload["dismissed_versions"] = dict(sorted(dismissed.items()))
    rendered = _setup.render_toml(payload) if payload else ""
    if can_write_project_state(project_root):
        target = project_state_path(project_root)
        try:
            _atomic_write_file(target, rendered, mode=0o600)
            return target, "project"
        except OSError:
            pass
    fallback = fallback_state_path(project_root)
    if fallback is None:
        return None, "unwritable"
    try:
        _safe_write_cache_file(fallback, rendered)
        return fallback, "cache"
    except OSError:
        return None, "unwritable"


def _read_updates_cache(project_root: Path) -> dict[str, object] | None:
    path = updates_cache_path(project_root)
    if path is None or not _is_safe_cache_dir(path.parent):
        return None
    try:
        if not path.is_file() or _setup.is_link(path):
            return None
    except OSError:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("checked_at"), (int, float)):
        return None
    if not isinstance(data.get("modules"), dict):
        return None
    return data


def _write_updates_cache(
    project_root: Path,
    modules: tuple,
    reports: dict[str, dict[str, object]],
    *,
    now: float,
) -> None:
    path = updates_cache_path(project_root)
    if path is None:
        return
    payload = {
        "checked_at": now,
        "modules": {
            installed.module: {
                "installed_version": installed.parsed.version,
                "update_source": installed.parsed.update_source,
                "pinned_ref": _setup.pinned_ref(project_root, installed),
                "report": reports[installed.module],
            }
            for installed in modules
            if installed.module in reports
        },
    }
    try:
        _safe_write_cache_file(path, json.dumps(payload, ensure_ascii=False))
    except OSError:
        pass


def is_prerelease_next(version: str) -> bool:
    if "-next" in version.casefold():
        return True
    parsed = _setup.parse_orderable_semver(version)
    if parsed is not None and parsed[1] is not None:
        return any(part.casefold() == "next" for part in parsed[1])
    return False


def is_dismissed(source_version: str, dismissed_version: str | None) -> bool:
    if not dismissed_version:
        return False
    comparison = _setup.compare_semver(source_version, dismissed_version)
    if comparison is not None:
        return comparison <= 0
    return source_version == dismissed_version


def should_offer_update(report: dict[str, object], dismissed_version: str | None) -> bool:
    state = report.get("state")
    if state not in ("newer-available", "pinned"):
        return False
    source_version = report.get("source_version")
    if not isinstance(source_version, str) or not source_version.strip():
        return False
    if is_prerelease_next(source_version):
        return False
    if is_dismissed(source_version, dismissed_version):
        return False
    return True


def fetch_or_cached_updates(
    project_root: Path,
    modules: tuple,
    *,
    cache_ttl: int = DEFAULT_CACHE_TTL,
    timeout: float = DEFAULT_TIMEOUT,
    no_network: bool = False,
    now: float | None = None,
) -> tuple[dict[str, dict[str, object]], bool]:
    """Return `(reports_by_module, cache_hit)` using the 24h ephemeral OS cache when fresh."""
    if not modules:
        return {}, False
    current_time = time.time() if now is None else now
    cached = _read_updates_cache(project_root)
    if cached is not None and (current_time - float(cached["checked_at"])) < cache_ttl:
        cached_mods = cached["modules"]
        assert isinstance(cached_mods, dict)
        usable: dict[str, dict[str, object]] = {}
        for installed in modules:
            entry = cached_mods.get(installed.module)
            if (
                isinstance(entry, dict)
                and "pinned_ref" in entry
                and entry.get("installed_version") == installed.parsed.version
                and entry.get("update_source") == installed.parsed.update_source
                and entry.get("pinned_ref") == _setup.pinned_ref(project_root, installed)
                and isinstance(entry.get("report"), dict)
            ):
                usable[installed.module] = entry["report"]
        if len(usable) == len(modules):
            return usable, True
    if no_network:
        return {}, False
    reports = _setup.parallel_update_reports(project_root, modules, timeout=timeout)
    _write_updates_cache(project_root, modules, reports, now=current_time)
    return reports, False


def local_blockers(project_root: Path, skill_root: Path, installation) -> list[dict[str, object]]:
    """Only high-signal local blockers offline: missing `_bmad/` or missing/stale `_bmad/` scripts."""
    bmad = project_root / "_bmad"
    issues: list[dict[str, object]] = []
    try:
        has_bmad = bmad.is_dir()
    except OSError:
        has_bmad = False
    if not has_bmad:
        if installation.modules or installation.files:
            issues.append(
                {
                    "kind": "missing_bmad",
                    "message": "BMad skills are installed, but _bmad/ is not set up in this project. Offer bmad setup.",
                }
            )
        return issues
    try:
        scripts_src, _config_src = _setup.payload(skill_root)
        shared_state = _setup.tree_state(bmad / "scripts", _setup.shared_scripts_tree(scripts_src))
        if shared_state in ("missing", "stale"):
            issues.append(
                {
                    "kind": "stale_shared_scripts",
                    "state": shared_state,
                    "message": f"_bmad/scripts is {shared_state}; run bmad setup to refresh.",
                }
            )
    except Exception:
        pass
    for installed in installation.modules:
        try:
            state = _setup.tree_state(
                bmad / installed.module / "scripts",
                _setup.declared_scripts_tree(_setup.read_module_scripts(installed)),
            )
            if state in ("missing", "stale"):
                issues.append(
                    {
                        "kind": "stale_module_scripts",
                        "module": installed.module,
                        "state": state,
                        "message": f"_bmad/{installed.module}/scripts is {state}; run bmad setup to refresh.",
                    }
                )
        except Exception:
            continue
    return issues


def offered_updates(
    project_root: Path,
    modules: tuple,
    reports: dict[str, dict[str, object]],
    dismissed: dict[str, str],
    *,
    extra_project_roots: tuple[Path, ...] = (),
) -> list[dict[str, object]]:
    offers: list[dict[str, object]] = []
    for installed in modules:
        report = reports.get(installed.module)
        if not isinstance(report, dict):
            continue
        if not should_offer_update(report, dismissed.get(installed.module)):
            continue
        item: dict[str, object] = {
            "module": installed.module,
            "installed": installed.parsed.version,
            "available": report["source_version"],
            "state": report["state"],
            "scope": (
                "global"
                if _setup.is_global(installed.source, project_root, extra_project_roots=extra_project_roots)
                else "project"
            ),
        }
        if isinstance(report.get("changelog_url"), str):
            item["changelog_url"] = report["changelog_url"]
        if isinstance(report.get("instruction"), str):
            item["instruction"] = report["instruction"]
        if isinstance(report.get("install"), str):
            item["install"] = report["install"]
        offers.append(item)
    return offers


def run_check(
    project_root: Path,
    skill_root: Path,
    *,
    roots: tuple[Path, ...] = (),
    cache_ttl: int = DEFAULT_CACHE_TTL,
    timeout: float = DEFAULT_TIMEOUT,
    no_network: bool = False,
    now: float | None = None,
    extra_project_roots: tuple[Path, ...] = (),
) -> dict[str, object]:
    installation = _setup.discover_installation(skill_root, roots)
    state = load_state(project_root)
    user_state = load_user_state()
    dismissed = state["dismissed_versions"]
    assert isinstance(dismissed, dict)
    issues = local_blockers(project_root, skill_root, installation)
    reports, cache_hit = fetch_or_cached_updates(
        project_root,
        installation.modules,
        cache_ttl=cache_ttl,
        timeout=timeout,
        no_network=no_network,
        now=now,
    )
    updates = offered_updates(
        project_root,
        installation.modules,
        reports,
        dismissed,
        extra_project_roots=extra_project_roots,
    )
    try:
        bmad_exists = (project_root / "_bmad").is_dir()
    except OSError:
        bmad_exists = False
    first_run = bmad_exists and not bool(state.get("first_run_offered", False))
    already_star_prompted = bool(user_state.get("star_prompted", False)) or bool(state.get("star_prompted", False))
    star_prompt = first_run and not already_star_prompted
    if not updates and not issues and not first_run:
        return {"action_needed": False}
    return {
        "action_needed": True,
        "first_run": first_run,
        "star_prompt": star_prompt,
        "updates": updates,
        "local_issues": issues,
        "cache_hit": cache_hit,
    }


def parse_dismiss_pairs(items: list[str]) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for entry in items:
        if "=" not in entry:
            raise ValueError(f"expected MODULE=VERSION, got {entry!r}")
        module, version = entry.split("=", 1)
        module, version = module.strip(), version.strip()
        if not module or not version:
            raise ValueError(f"expected non-empty MODULE=VERSION, got {entry!r}")
        parsed[module] = version
    return parsed


def dismiss_versions(project_root: Path, pairs: dict[str, str]) -> dict[str, object]:
    state = load_state(project_root)
    dismissed = dict(state["dismissed_versions"])  # type: ignore[arg-type]
    for key, value in pairs.items():
        dismissed[key] = _merge_dismissed_version(dismissed.get(key), value)
    state["dismissed_versions"] = dismissed
    _path, storage = save_state(project_root, state)
    return {"mode": "dismiss", "dismissed": pairs, "storage": storage}


def _mark_onboarded_failed(result: object) -> bool:
    return isinstance(result, dict) and (result.get("storage") == "unwritable" or result.get("reason") == "fs_error")


def mark_onboarded(project_root: Path) -> dict[str, object]:
    try:
        has_bmad = (project_root / "_bmad").is_dir()
    except OSError as error:
        return {"mode": "mark-onboarded", "persisted": False, "reason": "fs_error", "error": str(error)}
    if not has_bmad:
        return {"mode": "mark-onboarded", "persisted": False, "reason": "missing_bmad"}
    state = load_state(project_root)
    state["first_run_offered"] = True
    _path, storage = save_state(project_root, state)
    return {"mode": "mark-onboarded", "persisted": storage != "unwritable", "storage": storage}


def mark_star_prompted(project_root: Path) -> dict[str, object]:
    return _mark_personal_offer(project_root, "star_prompted")


def _mark_personal_offer(project_root: Path, key: str) -> dict[str, object]:
    mode = "mark-" + key.replace("_", "-")
    if not (project_root / "_bmad").is_dir():
        return {"mode": mode, "persisted": False, "reason": "missing_bmad"}
    user_state = load_user_state()
    user_state[key] = True
    _path, storage = save_user_state(user_state)
    if storage != "unwritable":
        return {"mode": mode, "persisted": True, "storage": storage}
    state = load_state(project_root)
    state[key] = True
    _fallback_path, fallback_storage = save_state(project_root, state)
    return {
        "mode": mode,
        "persisted": fallback_storage != "unwritable",
        "storage": fallback_storage,
    }


def _resolve_cli_project_root(raw: Path | None, *, mutating: bool = False) -> Path:
    if raw is not None:
        return raw.resolve()
    if mutating:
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
                f"found _bmad/ at {discovered} {via}; pass --project-root {discovered} to update its state explicitly"
            )
    else:
        discovered = find_project_root()
        if discovered is not None:
            return discovered
    try:
        return Path.cwd().resolve()
    except OSError:
        return Path(".")


def _default_extra_roots(project_root: Path, *, explicit_project_root: bool) -> tuple[Path, ...]:
    if explicit_project_root:
        return ()
    wt_root = find_worktree_root()
    if wt_root is not None and wt_root != project_root:
        return (wt_root,)
    return ()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fast startup check, 24h update cache, per-version snooze, and onboarding state for the BMad Agent."
    )
    parser.add_argument("--project-root", type=Path, default=None)
    parser.add_argument("--skill", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--root", type=Path, action="append", default=[])
    parser.add_argument(
        "--dismiss",
        nargs="+",
        metavar="MODULE=VERSION",
        help="record declined module version(s) so they are not re-offered until a newer version ships",
    )
    parser.add_argument(
        "--dismiss-all",
        action="store_true",
        help="dismiss every currently offered module update",
    )
    parser.add_argument(
        "--mark-onboarded",
        action="store_true",
        help="record that the first-run tutorial has been offered for this project",
    )
    parser.add_argument(
        "--mark-star-prompted",
        action="store_true",
        help="record that the one-time GitHub star ask has been shown on this machine",
    )
    parser.add_argument(
        "--mark-language-offered",
        action="store_true",
        help="record that the optional language settings were introduced on this machine",
    )
    parser.add_argument("--no-network", action="store_true", help="skip remote update checks")
    parser.add_argument("--cache-ttl", type=int, default=DEFAULT_CACHE_TTL)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    args = parser.parse_args(argv)

    if args.dismiss and args.dismiss_all:
        parser.error("--dismiss and --dismiss-all cannot be combined")

    mutating = bool(args.mark_onboarded or args.mark_star_prompted or args.dismiss or args.dismiss_all)
    if args.mark_language_offered:
        if mutating:
            parser.error("--mark-language-offered must be recorded separately")
        result = _mark_personal_offer(_resolve_cli_project_root(args.project_root, mutating=True), "language_offered")
        _setup.print_json(result)
        return 0 if result["persisted"] else 1
    project_root = _resolve_cli_project_root(args.project_root, mutating=mutating)
    extra_project_roots = _default_extra_roots(project_root, explicit_project_root=(args.project_root is not None))
    skill_root = args.skill.resolve()
    roots = tuple(root.resolve() for root in args.root)

    if (args.mark_onboarded or args.mark_star_prompted) and not args.dismiss and not args.dismiss_all:
        if args.mark_onboarded and args.mark_star_prompted:
            onboarded = mark_onboarded(project_root)
            starred = mark_star_prompted(project_root)
            result = {"mode": "mark-onboarded", **onboarded, "star_prompted": starred}
            _setup.print_json(result)
            failed = _mark_onboarded_failed(onboarded) or not starred.get("persisted")
            return 1 if failed else 0
        if args.mark_onboarded:
            result = mark_onboarded(project_root)
            _setup.print_json(result)
            return 1 if _mark_onboarded_failed(result) else 0
        result = mark_star_prompted(project_root)
        _setup.print_json(result)
        return 0 if result.get("persisted") else 1

    if args.dismiss:
        result = dismiss_versions(project_root, parse_dismiss_pairs(args.dismiss))
        if args.mark_onboarded:
            result["onboarded"] = mark_onboarded(project_root)
        if args.mark_star_prompted:
            result["star_prompted"] = mark_star_prompted(project_root)
        _setup.print_json(result)
        starred = result.get("star_prompted")
        failed = (
            result.get("storage") == "unwritable"
            or _mark_onboarded_failed(result.get("onboarded"))
            or (isinstance(starred, dict) and not starred.get("persisted"))
        )
        return 1 if failed else 0

    if args.dismiss_all:
        check = run_check(
            project_root,
            skill_root,
            roots=roots,
            cache_ttl=args.cache_ttl,
            timeout=args.timeout,
            no_network=args.no_network,
            extra_project_roots=extra_project_roots,
        )
        pairs = {str(item["module"]): str(item["available"]) for item in check.get("updates", [])}  # type: ignore[union-attr]
        result = (
            dismiss_versions(project_root, pairs) if pairs else {"mode": "dismiss", "dismissed": {}, "storage": "none"}
        )
        if args.mark_onboarded:
            result["onboarded"] = mark_onboarded(project_root)
        if args.mark_star_prompted:
            result["star_prompted"] = mark_star_prompted(project_root)
        _setup.print_json(result)
        starred = result.get("star_prompted")
        failed = (
            result.get("storage") == "unwritable"
            or _mark_onboarded_failed(result.get("onboarded"))
            or (isinstance(starred, dict) and not starred.get("persisted"))
        )
        return 1 if failed else 0

    report = run_check(
        project_root,
        skill_root,
        roots=roots,
        cache_ttl=args.cache_ttl,
        timeout=args.timeout,
        no_network=args.no_network,
        extra_project_roots=extra_project_roots,
    )
    if (project_root / "_bmad" / "config.toml").is_file():
        try:
            languages = project_language_report(project_root)
            report["language_guidance"] = languages["guidance"]
            if (
                any("fallback" in languages[key] for key in LANGUAGE_KEYS)
                and not load_user_state()["language_offered"]
                and not load_state(project_root)["language_offered"]
            ):
                report["language_offer"] = True
        except ConfigError as error:
            report["language_error"] = str(error)
    _setup.print_json(report)
    return 0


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
