#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Strict TOML configuration loader and validator for `_bmad/custom/hooks.toml` (+ `hooks.user.toml`).

Supports four profiles (`off` | `light` | `standard` | `strict`), strict enum modes with zero
boolean toggles, linked-worktree read-only fallback for `hooks.user.toml`, and arbitrary
plugin sub-tables under `[hooks.<plugin>]` without coupling to any module.

Usage:
  uv run _bmad/scripts/hooks/config.py --project-root <path> [--check]
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import tomllib
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

PROFILES = ("off", "light", "standard", "strict")
HARNESS_NAMES = ("claude", "antigravity", "codex", "cursor")
PLAN_BEHAVIORS = ("skip", "advisory", "block")
SUBAGENT_BYPASS_MODES = ("auto", "always", "off")

_PROFILE_MAX_LOOPS = {
    "off": 0,
    "light": 1,
    "standard": 2,
    "strict": 3,
}
_PROFILE_WALL_BUDGET = {
    "off": 30,
    "light": 30,
    "standard": 30,
    "strict": 45,
}


def _profile_defaults(profile: str) -> dict[str, Any]:
    effective = profile if profile in PROFILES else "standard"
    return {
        "profile": effective,
        "harnesses": list(HARNESS_NAMES),
        "skip": [],
        "enable": [],
        "stop": {
            "max_loops": _PROFILE_MAX_LOOPS[effective],
            "wall_budget_secs": _PROFILE_WALL_BUDGET[effective],
            "plan_only_behavior": "skip",
            "bypass_when_subagent_active": "auto",
        },
    }


def _find_worktree_counterpart(project_root: Path) -> Path | None:
    """Resolve main-checkout counterpart when `project_root` is inside a linked git worktree."""
    try:
        resolved = project_root.resolve()
    except OSError:
        return None
    for candidate in (resolved, *resolved.parents):
        git_entry = candidate / ".git"
        if git_entry.is_dir():
            return None
        if not git_entry.is_file():
            continue
        try:
            first = git_entry.read_text(encoding="utf-8-sig").splitlines()[0].strip()
        except (OSError, IndexError):
            return None
        if not first.startswith("gitdir:"):
            return None
        raw_gitdir = first[len("gitdir:") :].strip()
        gitdir = Path(raw_gitdir) if Path(raw_gitdir).is_absolute() else (candidate / raw_gitdir)
        commondir_file = gitdir / "commondir"
        if not commondir_file.is_file():
            continue
        try:
            raw_common = commondir_file.read_text(encoding="utf-8-sig").splitlines()[0].strip()
        except (OSError, IndexError):
            return None
        common = Path(raw_common) if Path(raw_common).is_absolute() else (gitdir / raw_common)
        try:
            main_root = common.resolve().parent
            rel_sub = resolved.relative_to(candidate)
            counterpart = main_root / rel_sub if rel_sub.parts else main_root
            return None if counterpart == resolved else counterpart
        except (OSError, ValueError):
            return None
    return None


def hooks_config_paths(project_root: Path) -> tuple[Path, Path | None]:
    """Return `(team_path, user_path_or_fallback)` for `_bmad/custom/hooks.toml` and `hooks.user.toml`."""
    custom_dir = project_root / "_bmad" / "custom"
    team = custom_dir / "hooks.toml"
    local_user = custom_dir / "hooks.user.toml"
    if local_user.is_file():
        return team, local_user
    counterpart = _find_worktree_counterpart(project_root)
    if counterpart is not None:
        fallback_user = counterpart / "_bmad" / "custom" / "hooks.user.toml"
        if fallback_user.is_file():
            return team, fallback_user
    return team, local_user


def _reject_booleans(node: Any, prefix: str, errors: list[str]) -> None:
    """Enforce zero boolean toggles anywhere in hooks configuration."""
    if isinstance(node, bool):
        errors.append(
            f"{prefix}: boolean value {str(node).lower()!r} is forbidden; use explicit enum modes "
            '("block" | "advisory" | "off" or named string options)'
        )
        return
    if isinstance(node, dict):
        for k, v in node.items():
            child = f"{prefix}.{k}" if prefix else str(k)
            _reject_booleans(v, child, errors)
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _reject_booleans(item, f"{prefix}[{idx}]", errors)


def _merge_hooks_tables(base: dict[str, Any], layer: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, val in layer.items():
        if key in ("skip", "enable") and isinstance(val, list):
            existing_list = out.get(key) if isinstance(out.get(key), list) else []
            out[key] = list(dict.fromkeys([*existing_list, *val]))
        elif isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _merge_hooks_tables(out[key], val)
        else:
            out[key] = copy.deepcopy(val)
    return out


def _check_enum(table: dict[str, Any], key: str, allowed: tuple[str, ...], section: str, errors: list[str]) -> None:
    if key not in table:
        return
    val = table[key]
    if not isinstance(val, str) or val not in allowed:
        errors.append(f"{section}.{key}: invalid value {val!r}; expected one of {', '.join(allowed)}")


def _check_int(
    table: dict[str, Any],
    key: str,
    section: str,
    errors: list[str],
    *,
    min_value: int = 0,
) -> None:
    if key not in table:
        return
    val = table[key]
    if isinstance(val, bool) or not isinstance(val, int) or val < min_value:
        errors.append(f"{section}.{key}: expected integer >= {min_value}, got {val!r}")


def _check_str_list(table: dict[str, Any], key: str, section: str, errors: list[str]) -> None:
    if key not in table:
        return
    val = table[key]
    if not isinstance(val, list) or not all(isinstance(item, str) for item in val):
        errors.append(f"{section}.{key}: expected list of strings")


def validate_hooks_config(hooks: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Validate merged `[hooks]` config dict, returning `(errors, warnings)`."""
    errors: list[str] = []
    warnings: list[str] = []

    _reject_booleans(hooks, "hooks", errors)
    _check_enum(hooks, "profile", PROFILES, "hooks", errors)

    harnesses = hooks.get("harnesses")
    if harnesses is not None:
        if isinstance(harnesses, str):
            if harnesses != "auto":
                errors.append(f"hooks.harnesses: expected 'auto' or list of harnesses, got {harnesses!r}")
        elif isinstance(harnesses, list) and all(isinstance(h, str) for h in harnesses):
            unknown = [h for h in harnesses if h not in HARNESS_NAMES]
            if unknown:
                errors.append(
                    f"hooks.harnesses: unknown harness(es) {', '.join(unknown)}; expected subset of {', '.join(HARNESS_NAMES)}"
                )
        else:
            errors.append("hooks.harnesses: expected 'auto' or list of strings")

    _check_str_list(hooks, "skip", "hooks", errors)
    _check_str_list(hooks, "enable", "hooks", errors)

    stop = hooks.get("stop")
    if isinstance(stop, dict):
        _check_int(stop, "max_loops", "hooks.stop", errors, min_value=0)
        _check_int(stop, "wall_budget_secs", "hooks.stop", errors, min_value=1)
        _check_enum(stop, "plan_only_behavior", PLAN_BEHAVIORS, "hooks.stop", errors)
        _check_enum(stop, "bypass_when_subagent_active", SUBAGENT_BYPASS_MODES, "hooks.stop", errors)
    elif stop is not None:
        errors.append("hooks.stop: must be a table")

    return errors, warnings


def load_hooks_config(project_root: Path) -> dict[str, Any]:
    """Load, merge, and validate `_bmad/custom/hooks.toml` + `hooks.user.toml` + env overrides.

    Returns a dictionary: `{"ok": bool, "config": dict, "errors": list[str], "warnings": list[str], "sources": list[str]}`.
    """
    team_path, user_path = hooks_config_paths(project_root)
    raw_layers: list[tuple[Path, dict[str, Any]]] = []
    errors: list[str] = []
    sources: list[str] = []

    for candidate in (team_path, user_path):
        if candidate is None or not candidate.is_file():
            continue
        try:
            parsed = tomllib.loads(candidate.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"{candidate}: failed to parse TOML: {exc}")
            continue
        sources.append(str(candidate))
        hooks_table = parsed.get("hooks")
        if hooks_table is None:
            continue
        if not isinstance(hooks_table, dict):
            errors.append(f"{candidate}: top-level [hooks] must be a table")
            continue
        _reject_booleans(hooks_table, f"{candidate.name}:hooks", errors)
        raw_layers.append((candidate, hooks_table))

    profile = "standard"
    for _path, layer in raw_layers:
        p = layer.get("profile")
        if isinstance(p, str):
            profile = p
    env_profile = os.environ.get("BMAD_HOOKS_PROFILE", "").strip().lower()
    if env_profile:
        profile = env_profile

    base = _profile_defaults(profile if profile in PROFILES else "standard")
    base["profile"] = profile
    merged = base
    for _path, layer in raw_layers:
        merged = _merge_hooks_tables(merged, layer)

    if env_profile:
        merged["profile"] = env_profile

    env_skip = [part.strip() for part in os.environ.get("BMAD_HOOKS_SKIP", "").split(",") if part.strip()]
    if env_skip:
        merged["skip"] = list(dict.fromkeys([*merged.get("skip", []), *env_skip]))

    env_max_loops = os.environ.get("BMAD_HOOKS_MAX_LOOPS", "").strip()
    if env_max_loops:
        try:
            merged.setdefault("stop", {})["max_loops"] = max(0, int(env_max_loops))
        except ValueError:
            errors.append(f"BMAD_HOOKS_MAX_LOOPS: invalid integer {env_max_loops!r}")

    val_errors, warnings = validate_hooks_config(merged)
    all_errors = list(dict.fromkeys([*errors, *val_errors]))
    return {
        "ok": len(all_errors) == 0,
        "config": merged,
        "errors": all_errors,
        "warnings": warnings,
        "sources": sources,
    }


def _reconfigure_stdio() -> None:
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict")


def main(argv: list[str] | None = None) -> int:
    _reconfigure_stdio()
    parser = argparse.ArgumentParser(description="Validate and inspect resolved `_bmad/custom/hooks.toml` settings.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd(), help="Project root holding `_bmad/`")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if validation errors exist")
    args = parser.parse_args(argv)

    result = load_hooks_config(args.project_root.expanduser().resolve())
    sys.stdout.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    if args.check and not result["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
