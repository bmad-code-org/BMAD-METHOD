#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Resolve a skill's default, team, and user TOML customization layers."""

import argparse
import json
import sys
from pathlib import Path

# Installed scripts are consumer files, not a location for interpreter caches.
sys.dont_write_bytecode = True

try:
    from config_utils import (
        ConfigError,
        activation_config,
        activation_guidance,
        check_customization,
        find_bmad_roots,
        find_project_root,
        has_matching_custom_rule,
        load_customization_for_roots,
        load_toml,
        requests_library,
        worktree_fallback_custom_file_path,
    )
except ModuleNotFoundError as error:
    if error.name != "tomllib":
        raise
    sys.stderr.write("error: Python 3.11+ is required (stdlib `tomllib` not found).\n")
    raise SystemExit(3) from None


_MISSING = object()


def script_project_root() -> Path | None:
    """Project root implied by this script's own install path.

    Skills invoke `{project-root}/_bmad/scripts/resolve_customization.py`, so when
    this file sits at that path its grandparent is a project root the caller already
    resolved.
    """
    try:
        parents = Path(__file__).resolve().parents
    except OSError:
        return None
    if len(parents) >= 3 and parents[0].name == "scripts" and parents[1].name == "_bmad":
        return parents[2]
    return None


def candidate_project_roots(skill_dir: Path, *, include_workspace: bool = True) -> list[Path]:
    """Plausible project roots, most trustworthy first.

    The working directory leads because the project is where the user is working,
    not where the skill happens to be installed — a home-installed skill walks up to
    `~`, and any `~/_bmad` there would otherwise mask the real project's overrides.
    """
    ordered: list[Path] = []
    candidates = (
        (
            find_project_root(fallback_to_git=True),
            script_project_root(),
            find_project_root(skill_dir, fallback_to_git=True),
        )
        if include_workspace
        else (find_project_root(fallback_to_git=False, include_workspace=False),)
    )
    for root in candidates:
        if root is not None and root not in ordered:
            ordered.append(root)
    return ordered


def has_override(root: Path, skill_name: str) -> bool:
    custom_dir = root / "_bmad" / "custom"
    try:
        if any((custom_dir / name).is_file() for name in (f"{skill_name}.toml", f"{skill_name}.user.toml")):
            return True
    except OSError:
        return False
    if worktree_fallback_custom_file_path(root, f"{skill_name}.user.toml") is not None:
        return True
    return has_matching_custom_rule(custom_dir, skill_name, project_root=root)


def warn_on_masked_override(chosen: Path, rejected: list[Path], skill_name: str) -> None:
    """Break the silence when a real override exists under a root we did not pick."""
    if has_override(chosen, skill_name):
        return
    for root in rejected:
        if has_override(root, skill_name):
            sys.stderr.write(
                f"note: resolved project root {chosen} has no customization for "
                f"`{skill_name}`, but {root} does. Using {chosen}; pass "
                f"--project-root to select the other explicitly.\n"
            )
            return


def extract_key(data, dotted_key: str):
    current = data
    for part in dotted_key.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return _MISSING
    return current


def write_json_stdout(output) -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.stdout.write(json.dumps(output, indent=2, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve skill customization using three-layer TOML merge.")
    parser.add_argument("--skill", "-s", required=True, help="Absolute path to the skill directory")
    parser.add_argument(
        "--project-root",
        "-p",
        help="Explicit project root containing _bmad/ (recommended)",
    )
    parser.add_argument(
        "--key",
        "-k",
        action="append",
        default=[],
        help="Dotted field path to resolve (repeatable). Omit for full dump.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        action="append",
        default=[],
        help="A skills root the host has active, in precedence order, project roots first (repeatable). "
        "Without it, the setup preflight makes no claim about other skills or the module record.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate overrides and matching cross-skill rules against shipped customize.toml schema and local file: refs.",
    )
    parser.add_argument(
        "--no-workspace",
        action="store_true",
        help="Read only the resolved repo's own _bmad/ root without inheriting an outer workspace root.",
    )
    parser.add_argument(
        "--with-guidance", action="store_true", help="include languages, selected work and conversational guidance"
    )
    parser.add_argument("--config-key", action="append", default=[], help="additional central setting for activation")
    parser.add_argument("--known-guidance", help="ID of module text still present in this conversation")
    args = parser.parse_args()

    if args.config_key and not args.with_guidance:
        parser.error("--config-key requires --with-guidance")
    if args.known_guidance and not args.with_guidance:
        parser.error("--known-guidance requires --with-guidance")
    if args.check and args.with_guidance:
        parser.error("--check cannot be combined with --with-guidance")
    if args.check and args.key:
        parser.error("--check cannot be combined with --key")

    try:
        skill_dir = Path(args.skill).resolve()
        include_workspace = not args.no_workspace
        if args.project_root:
            project_root = Path(args.project_root).resolve()
        else:
            candidates = candidate_project_roots(skill_dir, include_workspace=include_workspace)
            project_root = candidates[0] if candidates else None
            if project_root is not None:
                warn_on_masked_override(project_root, candidates[1:], skill_dir.name)
        start = project_root if args.project_root else Path.cwd()
        if project_root is None:
            roots: tuple[Path, ...] = ()
        else:
            roots = find_bmad_roots(start, include_workspace=include_workspace) or (project_root,)
        if args.check:
            report = check_customization(roots, skill_dir)
            write_json_stdout(report)
            return 0 if report["ok"] else 1
        defaults = skill_dir / "customize.toml"
        if args.with_guidance and not defaults.exists():
            merged = {}
        else:
            strict_library = requests_library(skill_dir.name, args.key)
            try:
                merged = load_customization_for_roots(roots, skill_dir, strict_library=strict_library)
            except ConfigError:
                if strict_library or not args.with_guidance:
                    raise
                merged = load_toml(defaults, required=True)
                sys.stderr.write(
                    f"Using shipped defaults for {skill_dir.name}. Skipped its overrides. Run --check for details.\n"
                )
        if args.with_guidance:
            guidance = activation_guidance(Path(args.skill).absolute(), roots, tuple(args.root), args.known_guidance)
            settings = activation_config(roots, tuple(args.root), args.config_key, start=start)
    except (ConfigError, OSError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1

    output = merged
    if args.key:
        output = {}
        for key in args.key:
            value = extract_key(merged, key)
            if value is not _MISSING:
                output[key] = value
    if args.with_guidance:
        output["config"] = settings
        if guidance:
            output["activation"] = guidance
    write_json_stdout(output)
    report_owed_setup(skill_dir, project_root, tuple(args.root))
    return 0


def report_owed_setup(skill_dir: Path, project_root: Path | None, roots: tuple[Path, ...] = ()) -> None:
    # The resolver is the first thing every skill runs, so it is where a skill
    # learns that setup owes it something. It must never fail the resolve.
    try:
        import setup_check
    except Exception:
        return
    setup_check.report(skill_dir, project_root, roots)


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
