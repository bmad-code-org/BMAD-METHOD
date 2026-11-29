#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Resolve BMad's central TOML layers, semantic model tiers, and user capabilities to JSON."""

import argparse
import json
import sys
from pathlib import Path

# Installed scripts are consumer files, not a location for interpreter caches.
sys.dont_write_bytecode = True

try:
    from config_utils import (
        MODEL_TIERS,
        ConfigError,
        central_config_layers,
        merge_layers,
        resolve_capabilities,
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


def write_json_stdout(output) -> None:
    """Pin stdout to UTF-8 — a Windows cp1252 default cannot encode emoji icons."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.stdout.write(json.dumps(output, indent=2, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Resolve BMad central config across global (~/.bmad) and project (_bmad) TOML layers."
    )
    parser.add_argument(
        "--project-root",
        "-p",
        required=True,
        help="Absolute project root containing _bmad/",
    )
    parser.add_argument(
        "--key",
        "-k",
        action="append",
        default=[],
        help="Dotted field path to resolve from the raw merged config (repeatable; use --resolve-models --tier for effective model preferences). Omit for full dump.",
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
    args = parser.parse_args()

    if args.tier and not args.resolve_models:
        parser.error("--tier requires --resolve-models")

    try:
        layers = central_config_layers(Path(args.project_root).resolve(), require_project=True)
        merged = merge_layers(layers)
    except ConfigError as error:
        sys.stderr.write(f"error: {error}\n")
        return 1

    try:
        if args.resolve_models or args.resolve_capabilities:
            if args.key:
                result: dict = {}
                for key in args.key:
                    value = extract_key(merged, key)
                    if value is not _MISSING:
                        result[key] = value
                if args.resolve_models:
                    models = resolve_models(layers, harness=args.harness)
                    result["models"] = (
                        {"harness": models["harness"], "tier": args.tier, "models": models["tiers"][args.tier]}
                        if args.tier
                        else models
                    )
                if args.resolve_capabilities:
                    result["capabilities"] = resolve_capabilities(merged, harness=args.harness)
                write_json_stdout(result)
                return 0
            if args.resolve_models and args.resolve_capabilities:
                models = resolve_models(layers, harness=args.harness)
                write_json_stdout(
                    {
                        "models": (
                            {"harness": models["harness"], "tier": args.tier, "models": models["tiers"][args.tier]}
                            if args.tier
                            else models
                        ),
                        "capabilities": resolve_capabilities(merged, harness=args.harness),
                    }
                )
                return 0
            if args.resolve_models:
                models = resolve_models(layers, harness=args.harness)
                if args.tier:
                    write_json_stdout(
                        {"harness": models["harness"], "tier": args.tier, "models": models["tiers"][args.tier]}
                    )
                else:
                    write_json_stdout(models)
                return 0
            write_json_stdout(resolve_capabilities(merged, harness=args.harness))
            return 0
    except ConfigError as error:
        sys.stderr.write(f"error: {error}\n")
        return 1

    output = merged
    if args.key:
        output = {}
        for key in args.key:
            value = extract_key(merged, key)
            if value is not _MISSING:
                output[key] = value
    write_json_stdout(output)
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    raise SystemExit(main())
