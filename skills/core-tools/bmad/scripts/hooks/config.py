#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Strict TOML configuration loader and validator for `_bmad/custom/hooks.toml` (+ `hooks.user.toml`).

Supports four profiles (`off` | `light` | `standard` | `strict`), strict enum modes
(`"block"` | `"advisory"` | `"off"` with zero boolean toggles), keyed `[[hooks.checks]]`
merging by `id`, linked-worktree read-only fallback for `hooks.user.toml`, and arbitrary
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
MODES_3 = ("block", "advisory", "off")
MODES_ADVISORY = ("advisory", "off")
MODES_BLOCK_OFF = ("block", "off")
PLAN_BEHAVIORS = ("skip", "advisory", "block")
SUBAGENT_BYPASS_MODES = ("auto", "always", "off")
SCOPES = ("hunk", "changed", "module", "full")
BASE_REFS = ("HEAD", "merge-base")
SUPPRESSION_JUSTIFICATIONS = ("required", "forbid_all", "off")
FRAGMENTATION_SCOPES = ("all_non_public_single_caller", "private_only")
CHECK_KINDS = ("lint", "sast", "typecheck", "complexity", "architecture", "duplication", "dead_code", "test", "custom")
CHECK_FILTERS = ("diff_hunks", "fn_delta", "clone_overlap", "none")

_DEFAULT_DUPLICATION_IGNORE = [
    "**/_bmad-output/**",
    "**/*.md",
    "**/node_modules/**",
    "**/.git/**",
    "**/tests/**",
]


def _profile_defaults(profile: str) -> dict[str, Any]:
    if profile == "off":
        return {
            "profile": "off",
            "harnesses": list(HARNESS_NAMES),
            "skip": [],
            "enable": [],
            "stop": {
                "max_loops": 0,
                "wall_budget_secs": 30,
                "plan_only_behavior": "skip",
                "bypass_when_subagent_active": "auto",
                "scope": "hunk",
                "base_ref": "HEAD",
                "affected_test_cmd": "",
                "full_test_cmd": "",
                "test_mode": "off",
                "test_timeout_secs": 20,
            },
            "quality": {
                "suppression_guard": "off",
                "suppression_justification": "off",
                "stub_skip_scan": "off",
                "sast_lint_mode": "off",
                "architecture_mode": "off",
                "typecheck_mode": "off",
                "complexity_mode": "off",
                "complexity_new_warn": 15,
                "complexity_legacy_delta_warn": 3,
                "complexity_legacy_delta_tol": 2,
                "duplication_mode": "off",
                "duplication_min_lines": 10,
                "duplication_min_tokens": 50,
                "duplication_ignore": list(_DEFAULT_DUPLICATION_IGNORE),
                "dead_code_mode": "off",
                "god_file_mode": "off",
                "god_file_loc_threshold": 500,
                "god_file_growth_delta": 100,
                "fragmentation_mode": "off",
                "fragmentation_scope": "all_non_public_single_caller",
                "fragmentation_min_helpers": 4,
                "fragmentation_max_median_nloc": 5,
            },
            "safety": {
                "no_verify": "off",
                "bmad_runtime": "off",
                "linter_configs": "off",
                "protected_branches": ["main"],
                "protected_branches_mode": "off",
                "extra_protected_paths": [],
            },
            "checks": [],
        }

    if profile == "light":
        return {
            "profile": "light",
            "harnesses": list(HARNESS_NAMES),
            "skip": [],
            "enable": [],
            "stop": {
                "max_loops": 1,
                "wall_budget_secs": 30,
                "plan_only_behavior": "skip",
                "bypass_when_subagent_active": "auto",
                "scope": "hunk",
                "base_ref": "HEAD",
                "affected_test_cmd": "",
                "full_test_cmd": "",
                "test_mode": "off",
                "test_timeout_secs": 20,
            },
            "quality": {
                "suppression_guard": "advisory",
                "suppression_justification": "required",
                "stub_skip_scan": "advisory",
                "sast_lint_mode": "block",
                "architecture_mode": "off",
                "typecheck_mode": "off",
                "complexity_mode": "off",
                "complexity_new_warn": 15,
                "complexity_legacy_delta_warn": 3,
                "complexity_legacy_delta_tol": 2,
                "duplication_mode": "off",
                "duplication_min_lines": 10,
                "duplication_min_tokens": 50,
                "duplication_ignore": list(_DEFAULT_DUPLICATION_IGNORE),
                "dead_code_mode": "off",
                "god_file_mode": "off",
                "god_file_loc_threshold": 500,
                "god_file_growth_delta": 100,
                "fragmentation_mode": "off",
                "fragmentation_scope": "all_non_public_single_caller",
                "fragmentation_min_helpers": 4,
                "fragmentation_max_median_nloc": 5,
            },
            "safety": {
                "no_verify": "block",
                "bmad_runtime": "block",
                "linter_configs": "off",
                "protected_branches": ["main"],
                "protected_branches_mode": "advisory",
                "extra_protected_paths": [],
            },
            "checks": [],
        }

    if profile == "strict":
        return {
            "profile": "strict",
            "harnesses": list(HARNESS_NAMES),
            "skip": [],
            "enable": [],
            "stop": {
                "max_loops": 3,
                "wall_budget_secs": 45,
                "plan_only_behavior": "skip",
                "bypass_when_subagent_active": "auto",
                "scope": "hunk",
                "base_ref": "HEAD",
                "affected_test_cmd": "",
                "full_test_cmd": "",
                "test_mode": "block",
                "test_timeout_secs": 25,
            },
            "quality": {
                "suppression_guard": "block",
                "suppression_justification": "required",
                "stub_skip_scan": "block",
                "sast_lint_mode": "block",
                "architecture_mode": "block",
                "typecheck_mode": "block",
                "complexity_mode": "advisory",
                "complexity_new_warn": 15,
                "complexity_legacy_delta_warn": 3,
                "complexity_legacy_delta_tol": 2,
                "duplication_mode": "advisory",
                "duplication_min_lines": 8,
                "duplication_min_tokens": 40,
                "duplication_ignore": list(_DEFAULT_DUPLICATION_IGNORE),
                "dead_code_mode": "advisory",
                "god_file_mode": "advisory",
                "god_file_loc_threshold": 500,
                "god_file_growth_delta": 100,
                "fragmentation_mode": "advisory",
                "fragmentation_scope": "all_non_public_single_caller",
                "fragmentation_min_helpers": 4,
                "fragmentation_max_median_nloc": 5,
            },
            "safety": {
                "no_verify": "block",
                "bmad_runtime": "block",
                "linter_configs": "block",
                "protected_branches": ["main"],
                "protected_branches_mode": "block",
                "extra_protected_paths": [],
            },
            "checks": [],
        }

    # Default: "standard"
    return {
        "profile": "standard",
        "harnesses": list(HARNESS_NAMES),
        "skip": [],
        "enable": [],
        "stop": {
            "max_loops": 2,
            "wall_budget_secs": 30,
            "plan_only_behavior": "skip",
            "bypass_when_subagent_active": "auto",
            "scope": "hunk",
            "base_ref": "HEAD",
            "affected_test_cmd": "",
            "full_test_cmd": "",
            "test_mode": "block",
            "test_timeout_secs": 20,
        },
        "quality": {
            "suppression_guard": "block",
            "suppression_justification": "required",
            "stub_skip_scan": "block",
            "sast_lint_mode": "block",
            "architecture_mode": "block",
            "typecheck_mode": "advisory",
            "complexity_mode": "advisory",
            "complexity_new_warn": 15,
            "complexity_legacy_delta_warn": 3,
            "complexity_legacy_delta_tol": 2,
            "duplication_mode": "advisory",
            "duplication_min_lines": 10,
            "duplication_min_tokens": 50,
            "duplication_ignore": list(_DEFAULT_DUPLICATION_IGNORE),
            "dead_code_mode": "advisory",
            "god_file_mode": "advisory",
            "god_file_loc_threshold": 500,
            "god_file_growth_delta": 100,
            "fragmentation_mode": "advisory",
            "fragmentation_scope": "all_non_public_single_caller",
            "fragmentation_min_helpers": 4,
            "fragmentation_max_median_nloc": 5,
        },
        "safety": {
            "no_verify": "block",
            "bmad_runtime": "block",
            "linter_configs": "block",
            "protected_branches": ["main"],
            "protected_branches_mode": "block",
            "extra_protected_paths": [],
        },
        "checks": [],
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


def _merge_checks(base: list[dict[str, Any]], override: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged = [copy.deepcopy(item) for item in base]
    index_by_id = {str(item["id"]): idx for idx, item in enumerate(merged) if isinstance(item, dict) and item.get("id")}
    for entry in override:
        if not isinstance(entry, dict):
            continue
        cid = entry.get("id")
        if isinstance(cid, str) and cid in index_by_id:
            target = merged[index_by_id[cid]]
            target.update(copy.deepcopy(entry))
        else:
            if isinstance(cid, str) and cid:
                index_by_id[cid] = len(merged)
            merged.append(copy.deepcopy(entry))
    return merged


def _merge_hooks_tables(base: dict[str, Any], layer: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, val in layer.items():
        if key == "checks" and isinstance(val, list):
            existing = out.get("checks") if isinstance(out.get("checks"), list) else []
            out["checks"] = _merge_checks(existing, val)
        elif key in ("skip", "enable") and isinstance(val, list):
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
        _check_int(stop, "test_timeout_secs", "hooks.stop", errors, min_value=1)
        _check_enum(stop, "plan_only_behavior", PLAN_BEHAVIORS, "hooks.stop", errors)
        _check_enum(stop, "bypass_when_subagent_active", SUBAGENT_BYPASS_MODES, "hooks.stop", errors)
        _check_enum(stop, "scope", SCOPES, "hooks.stop", errors)
        _check_enum(stop, "base_ref", BASE_REFS, "hooks.stop", errors)
        _check_enum(stop, "test_mode", MODES_3, "hooks.stop", errors)
        for cmd_key in ("affected_test_cmd", "full_test_cmd"):
            if cmd_key in stop and not isinstance(stop[cmd_key], (str, list)):
                errors.append(f"hooks.stop.{cmd_key}: expected command string or argv list")
    elif stop is not None:
        errors.append("hooks.stop: must be a table")

    quality = hooks.get("quality")
    if isinstance(quality, dict):
        for k in (
            "suppression_guard",
            "stub_skip_scan",
            "sast_lint_mode",
            "architecture_mode",
            "typecheck_mode",
            "complexity_mode",
            "duplication_mode",
        ):
            _check_enum(quality, k, MODES_3, "hooks.quality", errors)
        for k in ("dead_code_mode", "god_file_mode", "fragmentation_mode"):
            _check_enum(quality, k, MODES_ADVISORY, "hooks.quality", errors)
        _check_enum(quality, "suppression_justification", SUPPRESSION_JUSTIFICATIONS, "hooks.quality", errors)
        _check_enum(quality, "fragmentation_scope", FRAGMENTATION_SCOPES, "hooks.quality", errors)
        for k in (
            "complexity_new_warn",
            "complexity_legacy_delta_warn",
            "complexity_legacy_delta_tol",
            "duplication_min_lines",
            "duplication_min_tokens",
            "god_file_loc_threshold",
            "god_file_growth_delta",
            "fragmentation_min_helpers",
            "fragmentation_max_median_nloc",
        ):
            _check_int(quality, k, "hooks.quality", errors, min_value=0)
        _check_str_list(quality, "duplication_ignore", "hooks.quality", errors)
    elif quality is not None:
        errors.append("hooks.quality: must be a table")

    safety = hooks.get("safety")
    if isinstance(safety, dict):
        for k in ("no_verify", "linter_configs", "protected_branches_mode"):
            _check_enum(safety, k, MODES_3, "hooks.safety", errors)
        _check_enum(safety, "bmad_runtime", MODES_BLOCK_OFF, "hooks.safety", errors)
        _check_str_list(safety, "protected_branches", "hooks.safety", errors)
        _check_str_list(safety, "extra_protected_paths", "hooks.safety", errors)
    elif safety is not None:
        errors.append("hooks.safety: must be a table")

    checks = hooks.get("checks")
    if checks is not None:
        if not isinstance(checks, list):
            errors.append("hooks.checks: must be an array of tables (`[[hooks.checks]]`)")
        else:
            seen_ids: set[str] = set()
            for idx, entry in enumerate(checks):
                sec = f"hooks.checks[{idx}]"
                if not isinstance(entry, dict):
                    errors.append(f"{sec}: must be a table")
                    continue
                cid = entry.get("id")
                if not isinstance(cid, str) or not cid.strip():
                    errors.append(f"{sec}.id: non-empty string required")
                elif cid in seen_ids:
                    warnings.append(f"{sec}.id: duplicate check id {cid!r}")
                else:
                    seen_ids.add(cid)
                _check_enum(entry, "kind", CHECK_KINDS, sec, errors)
                _check_enum(entry, "scope", SCOPES, sec, errors)
                _check_enum(entry, "mode", MODES_3, sec, errors)
                _check_enum(entry, "filter", CHECK_FILTERS, sec, errors)
                _check_str_list(entry, "extensions", sec, errors)
                _check_int(entry, "timeout_secs", sec, errors, min_value=1)
                cmd = entry.get("cmd")
                if cmd is None:
                    errors.append(f"{sec}.cmd: command string or argv list required")
                elif isinstance(cmd, str):
                    if not cmd.strip():
                        errors.append(f"{sec}.cmd: must not be empty")
                elif isinstance(cmd, list):
                    if not cmd or not all(isinstance(tok, str) and tok for tok in cmd):
                        errors.append(f"{sec}.cmd: must be a non-empty list of strings")
                else:
                    errors.append(f"{sec}.cmd: expected string or list of strings")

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

    # Determine effective profile from highest layer (or env override) before applying defaults.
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
