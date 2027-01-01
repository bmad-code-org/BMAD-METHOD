#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Resolve BMad's central TOML layers, languages, model tiers, capabilities, knowledge sources, and artifact destinations to JSON."""

import argparse
import json
import os
import sys
from pathlib import Path

# Installed scripts are consumer files, not a location for interpreter caches.
sys.dont_write_bytecode = True

try:
    from config_utils import (
        ARTIFACT_DESTINATION_FORMATS,
        ARTIFACT_DESTINATION_MODES,
        MODEL_TIERS,
        ConfigError,
        apply_worktree_path_fallbacks,
        central_config_layers_for_roots,
        check_central_config,
        find_bmad_roots,
        find_project_root,
        language_report,
        merge_layers,
        resolve_artifact_destinations,
        resolve_capabilities,
        resolve_knowledge_sources,
        resolve_models,
    )
except ModuleNotFoundError as error:
    if error.name != "tomllib":
        raise
    sys.stderr.write("error: Python 3.11+ is required (stdlib `tomllib` not found).\n")
    raise SystemExit(3) from None


_MISSING = object()


def extract_key(data, dotted_key: str):
    current = data
    for part in dotted_key.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return _MISSING
    return current


def _read_json_arg(raw: str):
    if raw == "-":
        return json.loads(sys.stdin.read())
    stripped = raw.lstrip()
    if stripped.startswith(("[", "{", '"')):
        return json.loads(raw)
    candidate = Path(raw)
    try:
        is_file = candidate.is_file()
    except OSError:
        is_file = False
    if is_file:
        return json.loads(candidate.read_text(encoding="utf-8-sig"))
    return json.loads(raw)


def write_json_stdout(output) -> None:
    """Pin stdout to UTF-8 — a Windows cp1252 default cannot encode emoji icons."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.stdout.write(json.dumps(output, indent=2, ensure_ascii=False) + "\n")


def _resolve_project_root(raw: str | None, *, include_workspace: bool = True) -> Path | None:
    if raw:
        return Path(raw).resolve()
    found = find_project_root(include_workspace=include_workspace)
    if found is not None:
        return found
    if not include_workspace:
        return None
    scripts = Path(os.path.abspath(__file__)).parent
    if scripts.name == "scripts" and scripts.parent.name == "_bmad":
        return scripts.parent.parent
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve BMad central config across project (_bmad) TOML layers.")
    parser.add_argument(
        "--project-root",
        "-p",
        default=None,
        help="Project root containing _bmad/ (auto-discovered from cwd or linked worktree when omitted)",
    )
    parser.add_argument(
        "--root",
        type=Path,
        action="append",
        default=[],
        help="Active skills root holding installed module defaults (`[bmod.config_defaults]`), repeatable, first wins.",
    )
    parser.add_argument(
        "--key",
        "-k",
        action="append",
        default=[],
        help="Dotted field path to resolve from the raw merged config (repeatable; use --resolve-* flags for semantic resolution). Omit for full dump.",
    )
    parser.add_argument(
        "--harness",
        help="Active harness slug (e.g. antigravity, claude-code, codex, cursor, opencode) for model/capability resolution.",
    )
    parser.add_argument(
        "--resolve-models",
        action="store_true",
        help="Resolve semantic model tiers (quick, standard, deep, router) with per-tier replace and fallback rules.",
    )
    parser.add_argument(
        "--tier",
        choices=MODEL_TIERS,
        help="When paired with --resolve-models, return only the resolved preference list for this tier.",
    )
    parser.add_argument(
        "--resolve-capabilities",
        action="store_true",
        help="Resolve interactive harness capabilities (with optional harness override) and ignore-filtered user tooling.",
    )
    parser.add_argument(
        "--resolve-sources",
        action="store_true",
        help="Resolve read-in knowledge sources ([core.knowledge_sources.<id>]) across project config layers.",
    )
    parser.add_argument(
        "--scope",
        action="append",
        default=[],
        help="Filter --resolve-sources by scope tag (repeatable; untagged general sources still match unless --no-general).",
    )
    parser.add_argument(
        "--no-general",
        action="store_true",
        help="When paired with --resolve-sources --scope, exclude untagged general sources.",
    )
    parser.add_argument(
        "--legacy-external-sources",
        help="Optional JSON list (inline, file path, or `-`) of legacy workflow.external_sources entries to merge with --resolve-sources.",
    )
    parser.add_argument(
        "--resolve-destinations",
        action="store_true",
        help="Resolve write-out artifact destinations ([core.artifact_destinations.<id>]) with routing and confirmation policy.",
    )
    parser.add_argument(
        "--for",
        dest="for_categories",
        action="append",
        default=[],
        help="Filter --resolve-destinations by artifact category tag (repeatable; `*` destinations always match).",
    )
    parser.add_argument(
        "--format",
        dest="artifact_format",
        choices=ARTIFACT_DESTINATION_FORMATS,
        help="Filter --resolve-destinations by artifact format (markdown, html, or both).",
    )
    parser.add_argument(
        "--mode",
        dest="modes",
        action="append",
        choices=ARTIFACT_DESTINATION_MODES,
        default=[],
        help="Filter --resolve-destinations by confirmation mode (repeatable: ask, manual, auto, disabled).",
    )
    parser.add_argument(
        "--legacy-external-handoffs",
        help="Optional JSON list (inline, file path, or `-`) of legacy workflow.external_handoffs entries to merge with --resolve-destinations.",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help='Include entries with mode = "disabled" when using --resolve-sources or --resolve-destinations.',
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate _bmad/custom/config*.toml keys and structured blocks against core schema and installed module manifests.",
    )
    parser.add_argument(
        "--no-workspace",
        action="store_true",
        help="Read only the resolved repo's own _bmad/ root without inheriting an outer workspace root.",
    )
    parser.add_argument(
        "--resolve-languages",
        action="store_true",
        help="Show stored chat and document preferences, their sources and runtime fallback instructions.",
    )
    args = parser.parse_args()

    if args.check and (
        args.resolve_languages
        or args.key
        or args.resolve_models
        or args.resolve_capabilities
        or args.resolve_sources
        or args.resolve_destinations
    ):
        parser.error("--check cannot be combined with query or resolver flags")

    if args.tier and not args.resolve_models:
        parser.error("--tier requires --resolve-models")
    if (args.scope or args.no_general or args.legacy_external_sources is not None) and not args.resolve_sources:
        parser.error("--scope, --no-general, and --legacy-external-sources require --resolve-sources")
    if args.no_general and not args.scope:
        parser.error("--no-general requires --scope")
    if (
        args.for_categories or args.artifact_format or args.modes or args.legacy_external_handoffs is not None
    ) and not args.resolve_destinations:
        parser.error("--for, --format, --mode, and --legacy-external-handoffs require --resolve-destinations")
    if args.include_disabled and not (args.resolve_sources or args.resolve_destinations):
        parser.error("--include-disabled requires --resolve-sources or --resolve-destinations")
    if args.legacy_external_sources == "-" and args.legacy_external_handoffs == "-":
        parser.error("--legacy-external-sources and --legacy-external-handoffs cannot both read from stdin (`-`)")

    try:
        include_workspace = not args.no_workspace
        project_root = _resolve_project_root(args.project_root, include_workspace=include_workspace)
        if project_root is None:
            sys.stderr.write(
                "error: project root not found; pass --project-root pointing to the folder containing _bmad/\n"
            )
            return 1
        skill_roots = tuple(root.resolve() for root in args.root) or None
        start = project_root if args.project_root else Path.cwd()
        roots = find_bmad_roots(start, include_workspace=include_workspace) or (project_root,)
        effective_root = roots[-1]
        if args.check:
            report = check_central_config(roots, skill_roots=skill_roots)
            write_json_stdout(report)
            return 0 if report["ok"] else 1
        language_sources = {}
        layers = central_config_layers_for_roots(
            roots, require_project=True, skill_roots=skill_roots, language_sources=language_sources, start=start
        )
        merged = merge_layers(layers)
        resolved_merged = apply_worktree_path_fallbacks(merged, effective_root)
    except (ConfigError, OSError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1

    try:
        resolved_blocks: dict = {}
        if args.resolve_languages:
            resolved_blocks["languages"] = language_report(merged, language_sources)
        if args.resolve_models:
            models = resolve_models(layers, harness=args.harness)
            resolved_blocks["models"] = (
                {"harness": models["harness"], "tier": args.tier, "models": models["tiers"][args.tier]}
                if args.tier
                else models
            )
        if args.resolve_capabilities:
            resolved_blocks["capabilities"] = resolve_capabilities(merged, harness=args.harness)
        if args.resolve_sources:
            legacy_sources = (
                _read_json_arg(args.legacy_external_sources) if args.legacy_external_sources is not None else None
            )
            resolved_blocks["knowledge_sources"] = resolve_knowledge_sources(
                layers,
                scopes=args.scope or None,
                project_root=effective_root,
                include_disabled=args.include_disabled,
                include_general=not args.no_general,
                legacy_external_sources=legacy_sources,
            )
        if args.resolve_destinations:
            legacy_handoffs = (
                _read_json_arg(args.legacy_external_handoffs) if args.legacy_external_handoffs is not None else None
            )
            resolved_blocks["artifact_destinations"] = resolve_artifact_destinations(
                layers,
                categories=args.for_categories or None,
                artifact_format=args.artifact_format,
                modes=args.modes or None,
                project_root=effective_root,
                include_disabled=args.include_disabled,
                legacy_external_handoffs=legacy_handoffs,
            )

        if resolved_blocks:
            if not args.key and len(resolved_blocks) == 1:
                write_json_stdout(next(iter(resolved_blocks.values())))
                return 0
            combined: dict = {}
            for key in args.key:
                value = extract_key(resolved_merged, key)
                if value is not _MISSING:
                    combined[key] = value
            combined.update(resolved_blocks)
            write_json_stdout(combined)
            return 0
    except (ConfigError, json.JSONDecodeError, OSError, UnicodeError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1

    output = resolved_merged
    if args.key:
        output = {}
        for key in args.key:
            value = extract_key(resolved_merged, key)
            if value is not _MISSING:
                output[key] = value
    write_json_stdout(output)
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
