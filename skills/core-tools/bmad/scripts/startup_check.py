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
- Emits minimal `{"action_needed": false}` when nothing needs attention.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import time
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

STATE_FILENAME = "bmad-state.user.toml"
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
    return hashlib.sha256(str(project_root.resolve()).encode("utf-8")).hexdigest()[:16]


def cache_dir() -> Path:
    xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
    if xdg:
        return Path(xdg) / "bmad"
    return Path(tempfile.gettempdir()) / "bmad-cache"


def updates_cache_path(project_root: Path) -> Path:
    return cache_dir() / f"updates-{project_hash(project_root)}.json"


def fallback_state_path(project_root: Path) -> Path:
    return cache_dir() / f"state-{project_hash(project_root)}.toml"


def project_state_path(project_root: Path) -> Path:
    return project_root / "_bmad" / "custom" / STATE_FILENAME


def can_write_project_state(project_root: Path) -> bool:
    """True only when `_bmad/custom/` is a plain directory whose `.gitignore` protects `*.user.toml`."""
    bmad = project_root / "_bmad"
    custom = bmad / "custom"
    state_file = custom / STATE_FILENAME
    if not bmad.is_dir() or _setup.is_link(bmad):
        return False
    if not custom.is_dir() or _setup.is_link(custom):
        return False
    if _setup.is_link(state_file) or (state_file.exists() and not state_file.is_file()):
        return False
    return _setup.custom_gitignore_state(project_root) == "current"


def _read_state_file(path: Path) -> dict[str, object]:
    if not path.is_file() or _setup.is_link(path):
        return {}
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def load_state(project_root: Path) -> dict[str, object]:
    """Read personal onboarding and dismissed-version state from cache fallback + project state."""
    merged_dismissed: dict[str, str] = {}
    first_run_offered = False
    for path in (fallback_state_path(project_root), project_state_path(project_root)):
        data = _read_state_file(path)
        if not data:
            continue
        if isinstance(data.get("first_run_offered"), bool) and data["first_run_offered"]:
            first_run_offered = True
        dismissed = data.get("dismissed_versions")
        if isinstance(dismissed, dict):
            for key, value in dismissed.items():
                if isinstance(key, str) and isinstance(value, str) and key and value:
                    merged_dismissed[key] = value
    return {"first_run_offered": first_run_offered, "dismissed_versions": merged_dismissed}


def save_state(project_root: Path, state: dict[str, object]) -> tuple[Path | None, str]:
    """Persist personal state to `_bmad/custom/bmad-state.user.toml` when gitignored, else OS cache."""
    payload: dict[str, object] = {}
    if state.get("first_run_offered"):
        payload["first_run_offered"] = True
    dismissed = state.get("dismissed_versions")
    if isinstance(dismissed, dict) and dismissed:
        payload["dismissed_versions"] = dict(sorted(dismissed.items()))
    rendered = _setup.render_toml(payload) if payload else ""
    if can_write_project_state(project_root):
        target = project_state_path(project_root)
        try:
            _setup.write_force(target, rendered)
            return target, "project"
        except OSError:
            pass
    fallback = fallback_state_path(project_root)
    try:
        fallback.parent.mkdir(parents=True, exist_ok=True)
        fallback.write_text(rendered, encoding="utf-8")
        return fallback, "cache"
    except OSError:
        return None, "unwritable"


def _read_updates_cache(project_root: Path) -> dict[str, object] | None:
    path = updates_cache_path(project_root)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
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
    payload = {
        "checked_at": now,
        "modules": {
            installed.module: {
                "installed_version": installed.parsed.version,
                "update_source": installed.parsed.update_source,
                "report": reports[installed.module],
            }
            for installed in modules
            if installed.module in reports
        },
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{os.urandom(4).hex()}.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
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
                and entry.get("installed_version") == installed.parsed.version
                and entry.get("update_source") == installed.parsed.update_source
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
    if not bmad.is_dir():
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
            "scope": "global" if _setup.is_global(installed.source, project_root) else "project",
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
) -> dict[str, object]:
    installation = _setup.discover_installation(skill_root, roots)
    state = load_state(project_root)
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
    updates = offered_updates(project_root, installation.modules, reports, dismissed)
    bmad_exists = (project_root / "_bmad").is_dir()
    first_run = bmad_exists and not bool(state.get("first_run_offered", False))
    if not updates and not issues and not first_run:
        return {"action_needed": False}
    return {
        "action_needed": True,
        "first_run": first_run,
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
    dismissed.update(pairs)
    state["dismissed_versions"] = dismissed
    _path, storage = save_state(project_root, state)
    return {"mode": "dismiss", "dismissed": pairs, "storage": storage}


def mark_onboarded(project_root: Path) -> dict[str, object]:
    if not (project_root / "_bmad").is_dir():
        return {"mode": "mark-onboarded", "persisted": False, "reason": "missing_bmad"}
    state = load_state(project_root)
    state["first_run_offered"] = True
    _path, storage = save_state(project_root, state)
    return {"mode": "mark-onboarded", "persisted": storage != "unwritable", "storage": storage}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fast startup check, 24h update cache, per-version snooze, and onboarding state for the BMad Agent."
    )
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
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
    parser.add_argument("--no-network", action="store_true", help="skip remote update checks")
    parser.add_argument("--cache-ttl", type=int, default=DEFAULT_CACHE_TTL)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    args = parser.parse_args(argv)

    project_root = args.project_root.resolve()
    skill_root = args.skill.resolve()
    roots = tuple(root.resolve() for root in args.root)

    if args.dismiss and args.dismiss_all:
        parser.error("--dismiss and --dismiss-all cannot be combined")

    if args.mark_onboarded and not args.dismiss and not args.dismiss_all:
        _setup.print_json(mark_onboarded(project_root))
        return 0

    if args.dismiss:
        result = dismiss_versions(project_root, parse_dismiss_pairs(args.dismiss))
        if args.mark_onboarded:
            result["onboarded"] = mark_onboarded(project_root)
        _setup.print_json(result)
        return 0

    if args.dismiss_all:
        check = run_check(
            project_root,
            skill_root,
            roots=roots,
            cache_ttl=args.cache_ttl,
            timeout=args.timeout,
            no_network=args.no_network,
        )
        pairs = {str(item["module"]): str(item["available"]) for item in check.get("updates", [])}  # type: ignore[union-attr]
        result = (
            dismiss_versions(project_root, pairs) if pairs else {"mode": "dismiss", "dismissed": {}, "storage": "none"}
        )
        if args.mark_onboarded:
            result["onboarded"] = mark_onboarded(project_root)
        _setup.print_json(result)
        return 0

    _setup.print_json(
        run_check(
            project_root,
            skill_root,
            roots=roots,
            cache_ttl=args.cache_ttl,
            timeout=args.timeout,
            no_network=args.no_network,
        )
    )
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
