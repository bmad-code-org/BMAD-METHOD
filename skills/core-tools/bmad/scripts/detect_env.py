#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Deterministic environment scan, non-guessing model classification, and project config writer.

Separates deterministic offline inspection from live agent-turn introspection:
- `scan`: detects local CLIs via `shutil.which`, installed tool skills in active roots,
  harness hints from env/roots, and existing user config status without executing untrusted
  binaries or reading secrets.
- `classify-models`: applies strict 3-layer classification (Layer 1 harness metadata ->
  Layer 2 exact/prefix matches in `assets/model-catalog.toml` -> Layer 3 `unclassified`
  with zero heuristic guessing) and computes `seen_models` deltas.
- `write`: validates and atomically merges confirmed `[core.models]`, `[core.capabilities]`,
  `[core.tooling]`, `[core.knowledge_sources]`, and `[core.artifact_destinations]` updates
  into project team `_bmad/custom/config.toml` (`--scope team`) or project personal
  `_bmad/custom/config.user.toml` (`--scope project`).
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import datetime
import hashlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import tomllib
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

sys.dont_write_bytecode = True

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from config_utils import (  # noqa: E402
    MODEL_TIERS,
    ConfigError,
    central_config_layers,
    find_project_root,
    load_toml,
    merge_layers,
    normalize_harness_slug,
    parse_literal_string_list,
    parse_model_entries,
    project_team_config_path,
    project_user_config_path,
    resolve_artifact_destinations,
    resolve_capabilities,
    resolve_knowledge_sources,
    resolve_models,
    validate_artifact_destination_partial,
    validate_knowledge_source_partial,
    worktree_fallback_user_config_candidate,
)

CLI_GROUPS: dict[str, tuple[str, ...]] = {
    "vcs": ("git", "gh", "glab"),
    "runtimes": ("uv", "node", "pnpm", "bun", "docker"),
    "orchestration": ("orca", "tmux", "psmux"),
    "agents": ("claude", "codex", "gemini", "opencode"),
    "media": ("ffmpeg", "mmdc", "marp"),
    "browser": ("playwright",),
    "docs": ("gdocs", "gdrive", "gmail", "gcal"),
}

KNOWN_TOOL_SKILLS: dict[str, dict[str, str]] = {
    "orca-cli": {"category": "browser", "note": "Orca worktrees, terminals, and embedded browser"},
    "orca-computer-use": {"category": "computer_use", "note": "Background GUI automation via orca computer"},
    "chrome-devtools": {"category": "browser", "note": "Chrome DevTools MCP browser automation"},
    "hyperframes": {"category": "video", "note": "Video rendering via Hyperframes"},
    "remotion": {"category": "video", "note": "Video rendering via Remotion"},
    "gdocs": {"category": "docs", "note": "Google Docs CLI skill"},
    "gdrive": {"category": "docs", "note": "Google Drive CLI skill"},
    "gmail": {"category": "docs", "note": "Gmail CLI skill"},
    "gcalendar": {"category": "docs", "note": "Google Calendar CLI skill"},
}

HARNESS_ENV_HINTS: tuple[tuple[str, str], ...] = (
    ("ANTIGRAVITY_CLI", "antigravity"),
    ("ANTIGRAVITY_VERSION", "antigravity"),
    ("CLAUDECODE", "claude-code"),
    ("CLAUDE_CODE_ENTRYPOINT", "claude-code"),
    ("CODEX_HOME", "codex"),
    ("CODEX_SANDBOX", "codex"),
    ("CURSOR_TRACE_ID", "cursor"),
    ("CURSOR_AGENT", "cursor"),
    ("OPENCODE", "opencode"),
    ("OPENCODE_CONFIG", "opencode"),
)

HARNESS_ROOT_HINTS: tuple[tuple[str, str], ...] = (
    (".gemini", "antigravity"),
    (".claude", "claude-code"),
    (".codex", "codex"),
    (".cursor", "cursor"),
    (".opencode", "opencode"),
)

HARNESS_PRIMARY_PROVIDER: dict[str, str] = {
    "antigravity": "google",
    "claude-code": "anthropic",
    "codex": "openai",
}

KNOWN_PUBLIC_NAMESPACES = frozenset(
    {
        "anthropic",
        "openai",
        "google",
        "gemini",
        "xai",
        "x-ai",
        "deepseek",
        "qwen",
        "alibaba",
        "moonshot",
        "moonshotai",
        "kimi",
        "zhipu",
        "z-ai",
        "zai",
        "minimax",
        "typesafe",
        "openrouter",
        "vertex",
        "bedrock",
        "azure",
    }
)

VALID_MEDIA_TYPES = frozenset({"image", "video", "audio", "diagram", "design"})
VALID_MEDIA_KINDS = frozenset({"subagent", "mcp", "cli", "skill"})
VALID_RESEARCH_KINDS = frozenset({"mcp", "cli", "subscription", "builtin"})
VALID_EXTERNAL_KINDS = frozenset({"mcp", "cli"})
_BARE_TOML_KEY = re.compile(r"^[A-Za-z0-9_-]+\Z")
_MODEL_TOKEN_RE = re.compile(r"[a-z]+|[0-9]+")


def _write_json(value: Any) -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.stdout.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def _is_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    if hasattr(os.path, "isjunction"):
        try:
            return os.path.isjunction(path)
        except OSError:
            return False
    return False


def detect_harness_hint(
    *,
    explicit: str | None = None,
    env: Mapping[str, str] | None = None,
    roots: tuple[Path, ...] = (),
) -> str | None:
    """Return a normalized harness slug hint from explicit input, env vars, or active skill roots."""
    if explicit:
        return normalize_harness_slug(explicit)
    environ = os.environ if env is None else env
    for var, slug in HARNESS_ENV_HINTS:
        if environ.get(var, "").strip():
            return slug
    for root in roots:
        parts = {part.lower() for part in root.parts}
        for marker, slug in HARNESS_ROOT_HINTS:
            if marker in parts:
                return slug
    return None


def scan_clis(which_fn=shutil.which) -> dict[str, Any]:
    """Scan PATH for known local CLIs without executing any binary."""
    by_group: dict[str, list[str]] = {}
    available: dict[str, bool] = {}
    for group, names in CLI_GROUPS.items():
        found: list[str] = []
        for name in names:
            if which_fn(name) is not None:
                found.append(name)
                available[name] = True
        by_group[group] = found
    return {"by_group": by_group, "available": available}


def scan_tool_skills(roots: tuple[Path, ...]) -> list[dict[str, str]]:
    """Inspect active skill roots by folder name only for known tool skills."""
    found: dict[str, dict[str, str]] = {}
    for root in roots:
        try:
            if not root.is_dir():
                continue
            entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for entry in entries:
            name = entry.name
            try:
                if not entry.is_dir():
                    continue
            except OSError:
                continue
            if name in KNOWN_TOOL_SKILLS and name not in found:
                info = KNOWN_TOOL_SKILLS[name]
                found[name] = {
                    "skill": name,
                    "category": info["category"],
                    "note": info["note"],
                }
    return list(found.values())


def _model_tokens(text: str) -> frozenset[str]:
    return frozenset(_MODEL_TOKEN_RE.findall(text.lower()))


def load_model_catalog(catalog_path: Path) -> list[dict[str, Any]]:
    """Load and validate the bundled version-agnostic public model family catalog."""
    data = load_toml(catalog_path, required=True)
    raw_models = data.get("models")
    if raw_models is None:
        return []
    if not isinstance(raw_models, list):
        raise ConfigError(f"`models` in {catalog_path} must be an array of tables")
    entries: list[dict[str, Any]] = []
    for item in raw_models:
        if not isinstance(item, dict):
            raise ConfigError(f"catalog entry in {catalog_path} must be a table")
        model_id = item.get("id")
        name = item.get("name")
        tier = item.get("tier")
        if not isinstance(model_id, str) or not model_id.strip():
            raise ConfigError(f"catalog entry in {catalog_path} missing non-empty string `id`")
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(f"catalog entry `{model_id}` missing non-empty string `name`")
        if tier not in MODEL_TIERS:
            raise ConfigError(f"catalog entry `{model_id}` has invalid tier `{tier}`")
        tokens = _model_tokens(model_id)
        if not tokens:
            raise ConfigError(f"catalog entry `{model_id}` must contain alphanumeric tokens")
        entries.append(
            {
                "id": model_id.strip(),
                "name": name.strip(),
                "tier": tier,
                "provider": str(item.get("provider", "")).strip().lower(),
                "tokens": tokens,
            }
        )
    return entries


def _catalog_match_order(catalog: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort catalog entries by token count descending while preserving file order on ties."""
    return sorted(catalog, key=lambda entry: len(entry["tokens"]), reverse=True)


def catalog_suggestions_for_harness(
    harness: str | None,
    catalog_path: Path,
) -> dict[str, Any]:
    """Return optional starting catalog suggestions for a harness's primary provider (plus System-1 routers)."""
    if not catalog_path.is_file():
        return {"provider": None, "tiers": {tier: [] for tier in MODEL_TIERS}, "router_options": []}
    catalog = load_model_catalog(catalog_path)
    provider = HARNESS_PRIMARY_PROVIDER.get(harness) if harness else None
    tiers: dict[str, list[str]] = {tier: [] for tier in MODEL_TIERS}
    if provider is not None:
        for entry in catalog:
            if entry["provider"] == provider and not tiers[entry["tier"]]:
                tiers[entry["tier"]].append(entry["name"])
    router_options = [entry["name"] for entry in catalog if entry["tier"] == "router"]
    return {
        "provider": provider,
        "tiers": tiers,
        "router_options": router_options,
    }


def _lookup_catalog_entry(model_id: str, catalog: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Match a detected model against explicit version-agnostic public families by whole-token subset.

    Rejects models under unrecognized/private namespaces (e.g. `local/...`, `custom/...`)
    and never guesses unknown, codename, or private models outside the explicit family list.
    """
    cleaned = model_id.strip()
    if not cleaned:
        return None
    target = cleaned
    if "/" in cleaned:
        namespace, remainder = cleaned.split("/", 1)
        if namespace.strip().lower() not in KNOWN_PUBLIC_NAMESPACES:
            return None
        target = remainder
    tokens = _model_tokens(target)
    if not tokens:
        return None
    for entry in _catalog_match_order(catalog):
        if entry["tokens"].issubset(tokens):
            return entry
    return None


def _normalize_detected_models(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise ConfigError("detected models JSON must be a list")
    normalized: list[dict[str, Any]] = []
    index_by_id: dict[str, int] = {}
    for item in raw:
        if isinstance(item, str):
            model_id = item.strip()
            if not model_id or model_id in index_by_id:
                continue
            index_by_id[model_id] = len(normalized)
            normalized.append({"id": model_id, "label": model_id, "metadata_tier": None})
        elif isinstance(item, dict):
            raw_id = item.get("id")
            if not isinstance(raw_id, str) or not raw_id.strip():
                raise ConfigError("detected model object must contain non-empty string `id`")
            model_id = raw_id.strip()
            label = item.get("label")
            label_str = label.strip() if isinstance(label, str) and label.strip() else model_id
            meta_tier = item.get("tier")
            if meta_tier is not None and meta_tier != "":
                if meta_tier not in MODEL_TIERS:
                    raise ConfigError(f"invalid harness metadata tier `{meta_tier}` for `{model_id}`")
                resolved_meta: str | None = str(meta_tier)
            else:
                resolved_meta = None
            if model_id in index_by_id:
                existing = normalized[index_by_id[model_id]]
                if resolved_meta is not None and existing["metadata_tier"] is None:
                    existing["metadata_tier"] = resolved_meta
                if label_str != model_id and existing["label"] == model_id:
                    existing["label"] = label_str
                continue
            index_by_id[model_id] = len(normalized)
            normalized.append({"id": model_id, "label": label_str, "metadata_tier": resolved_meta})
        else:
            raise ConfigError(f"detected model entry must be a string or object, got {type(item).__name__}")
    return normalized


def classify_models(
    detected_raw: Any,
    *,
    harness: str,
    catalog_path: Path,
    project_root: Path | None = None,
) -> dict[str, Any]:
    """Classify detected models using strict 3-layer logic and compute `seen_models` deltas."""
    slug = normalize_harness_slug(harness)
    catalog = load_model_catalog(catalog_path)
    detected = _normalize_detected_models(detected_raw)

    layers = central_config_layers(project_root, require_project=False)
    current = resolve_models(layers, harness=slug)
    seen_set = set(current["seen_models"])

    classified: list[dict[str, Any]] = []
    new_models: list[str] = []
    has_unclassified = False
    recommended_tiers: dict[str, list[str]] = {tier: [] for tier in MODEL_TIERS}

    for index, entry in enumerate(detected, start=1):
        model_id = entry["id"]
        catalog_name: str | None = None
        if entry["metadata_tier"] is not None:
            source = "harness-metadata"
            suggested_tier: str | None = entry["metadata_tier"]
        else:
            catalog_match = _lookup_catalog_entry(model_id, catalog)
            if catalog_match is not None:
                source = "catalog"
                suggested_tier = catalog_match["tier"]
                catalog_name = catalog_match["name"]
            else:
                source = "unclassified"
                suggested_tier = None
                has_unclassified = True
        # Recommend tiers from verified metadata/catalog only; never include unclassified models.
        if suggested_tier in MODEL_TIERS:
            recommended_tiers[suggested_tier].append(model_id)
        is_seen = model_id in seen_set
        if not is_seen:
            new_models.append(model_id)
        item_out: dict[str, Any] = {
            "index": index,
            "id": model_id,
            "label": entry["label"],
            "source": source,
            "suggested_tier": suggested_tier,
            "seen": is_seen,
        }
        if catalog_name is not None:
            item_out["catalog_name"] = catalog_name
        classified.append(item_out)

    return {
        "harness": slug,
        "classified": classified,
        "recommended_tiers": recommended_tiers,
        "new_models": new_models,
        "seen_models": current["seen_models"],
        "has_unclassified": has_unclassified,
        "harness_configured": current["harness_configured"],
        "current_tiers": current["tiers"],
    }


def scan_environment(
    *,
    project_root: Path | None = None,
    harness: str | None = None,
    roots: tuple[Path, ...] = (),
    catalog_path: Path | None = None,
    env: Mapping[str, str] | None = None,
    which_fn=shutil.which,
) -> dict[str, Any]:
    """Run deterministic offline environment detection and report existing user config state."""
    harness_hint = detect_harness_hint(explicit=harness, env=env, roots=roots)
    layers = central_config_layers(project_root, require_project=False)
    merged = merge_layers(layers)
    models = resolve_models(layers, harness=harness_hint)
    caps = resolve_capabilities(merged, harness=harness_hint)
    sources = resolve_knowledge_sources(layers, project_root=project_root)
    destinations = resolve_artifact_destinations(layers, project_root=project_root)
    default_catalog = (
        catalog_path
        if catalog_path is not None
        else (Path(__file__).resolve().parent.parent / "assets" / "model-catalog.toml")
    )

    project_team_path = project_team_config_path(project_root) if project_root is not None else None
    project_user_path = project_user_config_path(project_root) if project_root is not None else None

    return {
        "harness_hint": harness_hint,
        "catalog_suggestions": catalog_suggestions_for_harness(harness_hint, default_catalog),
        "clis": scan_clis(which_fn=which_fn),
        "installed_tool_skills": scan_tool_skills(roots),
        "existing": {
            "models_configured": models["configured"],
            "harness_configured": models["harness_configured"],
            "seen_models": models["seen_models"],
            "tiers": models["tiers"],
            "capabilities_configured": caps["configured"],
            "capabilities": caps["capabilities"],
            "preferred_tools": caps["tooling"]["preferred"],
            "external_services": caps["tooling"]["external_services"],
            "knowledge_sources_configured": sources["configured"],
            "knowledge_sources": sources["sources"],
            "artifact_destinations_configured": destinations["configured"],
            "artifact_destinations": destinations["destinations"],
        },
        "target_paths": {
            "project_team_config": str(project_team_path) if project_team_path is not None else None,
            "project_user_config": str(project_user_path) if project_user_path is not None else None,
        },
    }


def _compact_tier_entries(entries: list[dict[str, str]]) -> list[Any]:
    """Store native models as plain strings and tool-backed models as inline `{ model, tool }` tables."""
    compact: list[Any] = []
    for entry in entries:
        if entry.get("tool"):
            item: dict[str, str] = {}
            if entry.get("model"):
                item["model"] = entry["model"]
            item["tool"] = entry["tool"]
            compact.append(item)
        else:
            compact.append(entry["model"])
    return compact


def _validate_write_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ConfigError("write payload must be a JSON object")
    allowed_top = {"models", "capabilities", "tooling", "knowledge_sources", "artifact_destinations"}
    extra_top = set(payload) - allowed_top
    if extra_top:
        raise ConfigError(f"unsupported top-level keys in write payload: {', '.join(sorted(extra_top))}")

    validated: dict[str, Any] = {}

    if "models" in payload:
        raw_models = payload["models"]
        if not isinstance(raw_models, dict):
            raise ConfigError("`models` must be an object")
        clean_models: dict[str, Any] = {}
        for key, value in raw_models.items():
            if key in MODEL_TIERS:
                clean_models[key] = _compact_tier_entries(parse_model_entries(value, label=f"models.{key}"))
            else:
                slug = normalize_harness_slug(str(key))
                if slug in MODEL_TIERS:
                    raise ConfigError(f"harness name `{key}` conflicts with reserved model tier `{slug}`")
                if not isinstance(value, dict):
                    raise ConfigError(f"`models.{slug}` must be an object")
                clean_harness: dict[str, Any] = {}
                for h_key, h_val in value.items():
                    if h_key in MODEL_TIERS:
                        clean_harness[h_key] = _compact_tier_entries(
                            parse_model_entries(h_val, label=f"models.{slug}.{h_key}")
                        )
                    elif h_key == "seen_models":
                        clean_harness["seen_models"] = parse_literal_string_list(
                            h_val, label=f"models.{slug}.seen_models"
                        )
                    else:
                        raise ConfigError(f"unsupported key `models.{slug}.{h_key}`")
                clean_models[slug] = clean_harness
        validated["models"] = clean_models

    if "capabilities" in payload:
        raw_caps = payload["capabilities"]
        if not isinstance(raw_caps, dict):
            raise ConfigError("`capabilities` must be an object")
        validated["capabilities"] = _validate_capabilities_block(raw_caps, allow_harness_tables=True)

    if "tooling" in payload:
        raw_tooling = payload["tooling"]
        if not isinstance(raw_tooling, dict):
            raise ConfigError("`tooling` must be an object")
        validated["tooling"] = _validate_tooling_block(raw_tooling)

    if "knowledge_sources" in payload:
        raw_sources = payload["knowledge_sources"]
        if not isinstance(raw_sources, dict):
            raise ConfigError("`knowledge_sources` must be an object")
        validated["knowledge_sources"] = {
            entry_id: validate_knowledge_source_partial(entry_id, raw_entry, label="knowledge_sources")
            for entry_id, raw_entry in raw_sources.items()
        }

    if "artifact_destinations" in payload:
        raw_dests = payload["artifact_destinations"]
        if not isinstance(raw_dests, dict):
            raise ConfigError("`artifact_destinations` must be an object")
        validated["artifact_destinations"] = {
            entry_id: validate_artifact_destination_partial(entry_id, raw_entry, label="artifact_destinations")
            for entry_id, raw_entry in raw_dests.items()
        }

    return validated


def _validate_capabilities_block(raw: dict[str, Any], *, allow_harness_tables: bool) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for key, value in raw.items():
        if key in ("subagents", "inline_visuals"):
            if not isinstance(value, bool):
                raise ConfigError(f"`capabilities.{key}` must be a boolean")
            clean[key] = value
        elif key == "computer_use":
            clean[key] = _validate_toggle_obj(value, field_name="tool", label="capabilities.computer_use")
        elif key == "browser_interaction":
            clean[key] = _validate_toggle_obj(value, field_name="provider", label="capabilities.browser_interaction")
        elif allow_harness_tables and isinstance(value, dict):
            slug = normalize_harness_slug(str(key))
            clean[slug] = _validate_capabilities_block(value, allow_harness_tables=False)
        else:
            raise ConfigError(f"unsupported capability key `capabilities.{key}`")
    return clean


def _validate_toggle_obj(value: Any, *, field_name: str, label: str) -> dict[str, Any]:
    """Validate only supplied keys so partial capability updates preserve omitted existing fields."""
    if isinstance(value, bool):
        return {"enabled": value}
    if not isinstance(value, dict):
        raise ConfigError(f"`{label}` must be an object or boolean")
    allowed = {"enabled", field_name}
    extra = set(value) - allowed
    if extra:
        raise ConfigError(f"`{label}` has unsupported keys: {', '.join(sorted(extra))}")
    out: dict[str, Any] = {}
    if "enabled" in value:
        if not isinstance(value["enabled"], bool):
            raise ConfigError(f"`{label}.enabled` must be a boolean")
        out["enabled"] = value["enabled"]
    if field_name in value:
        if not isinstance(value[field_name], str):
            raise ConfigError(f"`{label}.{field_name}` must be a string")
        out[field_name] = value[field_name].strip()
    return out


def _validate_tooling_block(raw: dict[str, Any]) -> dict[str, Any]:
    allowed = {"ignore", "preferred", "clis", "deep_research", "media", "external_services"}
    extra = set(raw) - allowed
    if extra:
        raise ConfigError(f"unsupported tooling keys: {', '.join(sorted(extra))}")
    clean: dict[str, Any] = {}
    if "ignore" in raw:
        clean["ignore"] = parse_literal_string_list(raw["ignore"], label="tooling.ignore")
    if "preferred" in raw:
        pref = raw["preferred"]
        if not isinstance(pref, dict):
            raise ConfigError("`tooling.preferred` must be an object")
        clean_pref: dict[str, str] = {}
        for k, v in pref.items():
            if not isinstance(v, str):
                raise ConfigError(f"`tooling.preferred.{k}` must be a string")
            clean_pref[str(k)] = v.strip()
        clean["preferred"] = clean_pref
    if "clis" in raw:
        clis = raw["clis"]
        if not isinstance(clis, dict):
            raise ConfigError("`tooling.clis` must be an object")
        clean_clis: dict[str, bool] = {}
        for k, v in clis.items():
            if not isinstance(v, bool):
                raise ConfigError(f"`tooling.clis.{k}` must be a boolean")
            clean_clis[str(k)] = v
        clean["clis"] = clean_clis
    if "deep_research" in raw:
        clean["deep_research"] = _validate_entries(
            raw["deep_research"],
            label="tooling.deep_research",
            valid_kinds=VALID_RESEARCH_KINDS,
        )
    if "media" in raw:
        clean["media"] = _validate_entries(
            raw["media"],
            label="tooling.media",
            valid_kinds=VALID_MEDIA_KINDS,
            require_media_type=True,
        )
    if "external_services" in raw:
        clean["external_services"] = _validate_entries(
            raw["external_services"],
            label="tooling.external_services",
            valid_kinds=VALID_EXTERNAL_KINDS,
            allow_categories=True,
        )
    return clean


def _validate_entries(
    raw: Any,
    *,
    label: str,
    valid_kinds: frozenset[str],
    require_media_type: bool = False,
    allow_categories: bool = False,
) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise ConfigError(f"`{label}` must be a list")
    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise ConfigError(f"`{label}` entries must be objects")
        entry_id = item.get("id")
        if not isinstance(entry_id, str) or not entry_id.strip():
            raise ConfigError(f"`{label}` entry requires non-empty string `id`")
        entry_id = entry_id.strip()
        if entry_id in seen_ids:
            raise ConfigError(f"duplicate id `{entry_id}` in `{label}`")
        seen_ids.add(entry_id)
        kind = item.get("kind")
        if not isinstance(kind, str) or kind not in valid_kinds:
            raise ConfigError(f"`{label}` entry `{entry_id}` has invalid `kind`: {kind!r}")
        invoke = item.get("invoke", "")
        if not isinstance(invoke, str):
            raise ConfigError(f"`{label}` entry `{entry_id}` `invoke` must be a string")
        clean_item: dict[str, Any] = {"id": entry_id, "kind": kind, "invoke": invoke.strip()}
        if require_media_type:
            media_type = item.get("media_type")
            if not isinstance(media_type, str) or media_type not in VALID_MEDIA_TYPES:
                raise ConfigError(f"`{label}` entry `{entry_id}` has invalid `media_type`: {media_type!r}")
            clean_item["media_type"] = media_type
        if allow_categories and "categories" in item:
            cats = item["categories"]
            if not isinstance(cats, list) or not all(isinstance(c, str) and c.strip() for c in cats):
                raise ConfigError(f"`{label}` entry `{entry_id}` `categories` must be a list of strings")
            clean_item["categories"] = [c.strip() for c in cats]
        if "notes" in item:
            if not isinstance(item["notes"], str):
                raise ConfigError(f"`{label}` entry `{entry_id}` `notes` must be a string")
            if item["notes"].strip():
                clean_item["notes"] = item["notes"].strip()
        entries.append(clean_item)
    return entries


def _merge_profile_into_config(existing: dict[str, Any], update: dict[str, Any]) -> dict[str, Any]:
    """Merge validated profile updates into existing TOML dict while preserving unrelated keys."""
    merged = copy.deepcopy(existing)
    core = merged.get("core")
    if core is None:
        core = {}
        merged["core"] = core
    elif not isinstance(core, dict):
        raise ConfigError("existing `core` section is not a table")

    if "models" in update:
        models_dst = core.get("models")
        if models_dst is None:
            models_dst = {}
            core["models"] = models_dst
        elif not isinstance(models_dst, dict):
            raise ConfigError("existing `core.models` is not a table")
        for key, value in update["models"].items():
            if key in MODEL_TIERS:
                models_dst[key] = list(value)
            else:
                harness_dst = models_dst.get(key)
                if harness_dst is None:
                    harness_dst = {}
                    models_dst[key] = harness_dst
                elif not isinstance(harness_dst, dict):
                    raise ConfigError(f"existing `core.models.{key}` is not a table")
                for h_key, h_val in value.items():
                    if h_key == "seen_models":
                        prior = parse_literal_string_list(
                            harness_dst.get("seen_models"), label=f"core.models.{key}.seen_models"
                        )
                        combined: list[str] = []
                        seen: set[str] = set()
                        for item in (*prior, *h_val):
                            if item not in seen:
                                seen.add(item)
                                combined.append(item)
                        harness_dst["seen_models"] = combined
                    else:
                        harness_dst[h_key] = list(h_val)

    if "capabilities" in update:
        caps_dst = core.get("capabilities")
        if caps_dst is None:
            caps_dst = {}
            core["capabilities"] = caps_dst
        elif not isinstance(caps_dst, dict):
            raise ConfigError("existing `core.capabilities` is not a table")
        _merge_capabilities_dict(caps_dst, update["capabilities"])

    if "tooling" in update:
        tooling_dst = core.get("tooling")
        if tooling_dst is None:
            tooling_dst = {}
            core["tooling"] = tooling_dst
        elif not isinstance(tooling_dst, dict):
            raise ConfigError("existing `core.tooling` is not a table")
        for key, value in update["tooling"].items():
            if key == "preferred":
                sub = tooling_dst.get(key)
                if sub is None:
                    sub = {}
                    tooling_dst[key] = sub
                elif not isinstance(sub, dict):
                    raise ConfigError(f"existing `core.tooling.{key}` is not a table")
                sub.update(value)
            else:
                # clis, ignore, deep_research, media, external_services replace with the confirmed snapshot
                tooling_dst[key] = copy.deepcopy(value)

    for section in ("knowledge_sources", "artifact_destinations"):
        if section not in update:
            continue
        section_dst = core.get(section)
        if section_dst is None:
            section_dst = {}
            core[section] = section_dst
        elif not isinstance(section_dst, dict):
            raise ConfigError(f"existing `core.{section}` is not a table")
        for entry_id, partial in update[section].items():
            entry_dst = section_dst.get(entry_id)
            if entry_dst is None:
                entry_dst = {}
                section_dst[entry_id] = entry_dst
            elif not isinstance(entry_dst, dict):
                raise ConfigError(f"existing `core.{section}.{entry_id}` is not a table")
            for field, field_val in partial.items():
                entry_dst[field] = copy.deepcopy(field_val)

    return merged


def _merge_capabilities_dict(dst: dict[str, Any], src: dict[str, Any]) -> None:
    """Merge capability fields into dst, preserving omitted toggle fields on partial updates."""
    for key, value in src.items():
        if key in ("computer_use", "browser_interaction") and isinstance(value, dict):
            existing = dst.get(key)
            if isinstance(existing, bool):
                merged_toggle: dict[str, Any] = {"enabled": existing}
            elif isinstance(existing, dict):
                merged_toggle = dict(existing)
            else:
                merged_toggle = {}
            merged_toggle.update(copy.deepcopy(value))
            dst[key] = merged_toggle
        elif isinstance(value, dict):
            sub = dst.get(key)
            if sub is None:
                sub = {}
                dst[key] = sub
            elif not isinstance(sub, dict):
                raise ConfigError(f"existing `core.capabilities.{key}` is not a table")
            _merge_capabilities_dict(sub, value)
        else:
            dst[key] = copy.deepcopy(value)


def _toml_equal(left: Any, right: Any) -> bool:
    """Deep equality for TOML round-trip checks, treating NaN == NaN and keeping bool != int."""
    if type(left) is not type(right):
        return False
    if isinstance(left, float):
        return (math.isnan(left) and math.isnan(right)) or left == right
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return False
        return all(_toml_equal(left[k], right[k]) for k in left)
    if isinstance(left, list):
        if len(left) != len(right):
            return False
        return all(_toml_equal(a, b) for a, b in zip(left, right, strict=True))
    return bool(left == right)


def _toml_key(key: str) -> str:
    if _BARE_TOML_KEY.match(key):
        return key
    return json.dumps(key, ensure_ascii=False)


def _toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        inner = ", ".join(f"{_toml_key(k)} = {_toml_value(v)}" for k, v in value.items())
        return "{ " + inner + " }" if inner else "{}"
    raise ConfigError(f"unsupported TOML value type: {type(value).__name__}")


def _is_table_array(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(item, dict) for item in value)


def _is_inline_toggle(path: tuple[str, ...], key: str, value: Any) -> bool:
    return (
        path[:2] == ("core", "capabilities")
        and key in ("computer_use", "browser_interaction")
        and isinstance(value, dict)
        and not any(isinstance(v, dict) for v in value.values())
    )


def render_toml_document(data: dict[str, Any]) -> str:
    """Serialize a nested dict into clean, valid TOML and round-trip verify with `tomllib`."""
    blocks: list[str] = []

    def emit_table(path: tuple[str, ...], table: dict[str, Any]) -> None:
        scalars: list[str] = []
        subtables: list[tuple[str, dict[str, Any]]] = []
        table_arrays: list[tuple[str, list[dict[str, Any]]]] = []

        for key, value in table.items():
            if _is_inline_toggle(path, key, value):
                scalars.append(f"{_toml_key(key)} = {_toml_value(value)}")
            elif isinstance(value, dict):
                subtables.append((key, value))
            elif key not in MODEL_TIERS and _is_table_array(value):
                table_arrays.append((key, value))
            else:
                scalars.append(f"{_toml_key(key)} = {_toml_value(value)}")

        if path and (scalars or (not subtables and not table_arrays)):
            header = ".".join(_toml_key(part) for part in path)
            lines = [f"[{header}]", *scalars]
            blocks.append("\n".join(lines))
        elif not path and scalars:
            blocks.append("\n".join(scalars))

        for key, items in table_arrays:
            array_header = ".".join(_toml_key(part) for part in (*path, key))
            for item in items:
                lines = [f"[[{array_header}]]"]
                for item_key, item_val in item.items():
                    lines.append(f"{_toml_key(item_key)} = {_toml_value(item_val)}")
                blocks.append("\n".join(lines))

        for key, subtable in subtables:
            emit_table((*path, key), subtable)

    emit_table((), data)
    rendered = "\n\n".join(blocks) + ("\n" if blocks else "")
    if not _toml_equal(tomllib.loads(rendered), data):
        raise ConfigError("internal TOML serialization mismatch")
    return rendered


def _direct_items(table: dict[str, Any], path: tuple[str, ...]) -> dict[str, Any]:
    """The keys `render_toml_document` writes under a table's own header, not as subtables."""
    return {
        key: value
        for key, value in table.items()
        if _is_inline_toggle(path, key, value)
        or not (isinstance(value, dict) or (key not in MODEL_TIERS and _is_table_array(value)))
    }


def _table_paths(table: dict[str, Any], path: tuple[str, ...] = ()) -> Iterator[tuple[str, ...]]:
    yield path
    for key, value in table.items():
        if isinstance(value, dict) and not _is_inline_toggle(path, key, value):
            yield from _table_paths(value, (*path, key))


def _table_at(data: Any, path: tuple[str, ...]) -> dict[str, Any] | None:
    for part in path:
        data = data.get(part) if isinstance(data, dict) else None
    return data if isinstance(data, dict) else None


def _header_path(line: str) -> tuple[str, ...] | None:
    """The path a `[table]` header line opens, or None for an array table or anything else."""
    if not line.lstrip().startswith("[") or line.lstrip().startswith("[["):
        return None
    try:
        node: Any = tomllib.loads(line)
    except tomllib.TOMLDecodeError:
        return None
    path: list[str] = []
    while isinstance(node, dict) and len(node) == 1:
        key, node = next(iter(node.items()))
        path.append(key)
    return tuple(path) if node == {} else None


def _keep_indent_and_comment(line: str, item: dict[str, Any], replacement: str) -> str:
    """`replacement` with the old line's indent and trailing `# comment`; a `#` inside a value is not one."""
    indent = line[: len(line) - len(line.lstrip())]
    for index, char in enumerate(line):
        if char != "#":
            continue
        try:
            if tomllib.loads(line[:index]) == item:
                code = line[:index].rstrip()
                return f"{indent}{replacement}{line[len(code) : index]}{line[index:]}"
        except tomllib.TOMLDecodeError:
            continue
    return f"{indent}{replacement}"


def edit_toml_text(raw: str, existing: dict[str, Any], merged: dict[str, Any]) -> str | None:
    """`raw` with only the keys that changed rewritten, comments and every other line kept; None when the file is
    not laid out so that holds (multi-line values, dotted keys, removed keys), so the caller renders it whole."""
    lines = raw.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    starts: dict[tuple[str, ...], int] = {(): -1}
    for index, line in enumerate(lines):
        if line.lstrip().startswith("["):
            path = _header_path(line)
            if path is not None and path not in starts:
                starts[path] = index
    appended: list[str] = []
    edits: dict[int, str] = {}
    inserts: dict[int, list[str]] = {}
    for path in _table_paths(merged):
        new = _direct_items(_table_at(merged, path) or {}, path)
        old_table = _table_at(existing, path)
        old = _direct_items(old_table, path) if old_table is not None else {}
        if set(old) - set(new):
            return None
        changed = {key: value for key, value in new.items() if key not in old or not _toml_equal(old[key], value)}
        if not changed:
            continue
        rendered = {key: f"{_toml_key(key)} = {_toml_value(value)}" for key, value in changed.items()}
        if path not in starts:
            if old_table is not None:
                return None  # defined by dotted keys or inline, not by its own header
            header = ".".join(_toml_key(part) for part in path)
            appended.append("\n".join([f"[{header}]", *rendered.values()]))
            continue
        start = starts[path]
        end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
        last = start
        for index in range(start + 1, end):
            stripped = lines[index].strip()
            if not stripped or stripped.startswith("#"):
                continue
            last = index
            try:
                item = tomllib.loads(lines[index])
            except tomllib.TOMLDecodeError:
                return None
            for key in list(rendered):
                if key in item and len(item) == 1:
                    edits[index] = _keep_indent_and_comment(lines[index], item, rendered.pop(key))
        if rendered:
            inserts.setdefault(last, []).extend(rendered.values())
    out: list[str] = []
    for index in range(-1, len(lines)):
        if index >= 0:
            out.append(edits.get(index, lines[index]))
        out.extend(inserts.get(index, []))
    text = "\n".join(out).rstrip("\n")
    for block in appended:
        text = f"{text}\n\n{block}" if text else block
    text += "\n"
    try:
        if not _toml_equal(tomllib.loads(text), merged):
            return None
    except tomllib.TOMLDecodeError:
        return None
    return text


def _encode_like(text: str, old: bytes | None) -> bytes:
    """Text as the file held it: CRLF when most of its old lines ended so, its byte-order mark kept, LF if new."""
    data = text.replace("\r\n", "\n").encode("utf-8")
    crlf = old.count(b"\r\n") if old else 0
    if crlf and crlf > old.count(b"\n") - crlf:
        data = data.replace(b"\n", b"\r\n")
    if old and old.startswith(b"\xef\xbb\xbf"):
        data = b"\xef\xbb\xbf" + data
    return data


@contextlib.contextmanager
def _target_lock(target: Path) -> Iterator[None]:
    """Hold an advisory lock in the system temp dir keyed by target path across read-merge-replace."""
    digest = hashlib.sha256(os.path.abspath(target).encode("utf-8")).hexdigest()[:16]
    lock_path = Path(tempfile.gettempdir()) / f"bmad-config-{digest}.lock"
    if _is_link(lock_path):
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


def _public_file_mode(target: Path) -> int:
    """Return existing regular file mode if present, else standard umask-respecting mode (0o666 & ~umask)."""
    try:
        if target.exists() and not _is_link(target) and target.is_file():
            return target.stat().st_mode & 0o777
    except OSError:
        pass
    mask = os.umask(0o022)
    os.umask(mask)
    return 0o666 & ~mask


def _atomic_write_text(target: Path, content: str, *, private: bool = True, like: bytes | None = None) -> None:
    """Write `content` in place of `target`, in `like`'s line ending and byte-order mark (the file's old bytes)."""
    if _is_link(target) or _is_link(target.parent):
        raise OSError(f"refusing to write through symlink or junction: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if _is_link(target.parent):
        raise OSError(f"refusing to write into symlinked directory: {target.parent}")
    tmp = target.with_name(f".{target.name}.{os.urandom(6).hex()}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(tmp, flags, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(_encode_like(content, like))
        if not private and sys.platform != "win32":
            os.chmod(tmp, _public_file_mode(target))
        if _is_link(target):
            raise OSError(f"refusing to replace symlinked file: {target}")
        os.replace(tmp, target)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _lower_layers_for_scope(
    scope: str,
    *,
    project_root: Path | None,
) -> tuple[dict[str, Any], ...]:
    """Return existing central config layers strictly below `scope` for sparse-override validation.

    Committed team config (`scope == "team"`) validates solely against `_bmad/config.toml`
    so a personal `_bmad/custom/config.user.toml` entry never lets an incomplete team entry pass.
    """
    layers: list[dict[str, Any]] = []
    if scope in ("team", "project") and project_root is not None:
        layers.append(load_toml(project_root / "_bmad" / "config.toml"))
    if scope == "project" and project_root is not None:
        layers.append(load_toml(project_team_config_path(project_root)))
    return tuple(layers)


def _write_single_target(
    target: Path,
    update: dict[str, Any],
    *,
    lower_layers: tuple[dict[str, Any], ...] = (),
    private: bool = True,
    seed_fallback: Path | None = None,
) -> None:
    with _target_lock(target):
        exists = target.exists()
        old: bytes | None = None
        raw = ""
        if exists:
            if _is_link(target):
                raise OSError(f"refusing to write through symlink or junction: {target}")
            if not target.is_file():
                raise ConfigError(f"TOML layer is not a file: {target}")
            try:
                old = target.read_bytes()
                raw = old.decode("utf-8-sig")
            except UnicodeError as error:
                raise ConfigError(f"failed to read {target}: {error}") from error
            try:
                existing = tomllib.loads(raw)
            except tomllib.TOMLDecodeError as error:
                raise ConfigError(f"failed to parse {target}: {error}") from error
            if not isinstance(existing, dict):
                raise ConfigError(f"TOML layer did not parse to a table: {target}")
        else:
            existing = load_toml(seed_fallback) if seed_fallback is not None else {}
        merged = _merge_profile_into_config(existing, update)
        if "knowledge_sources" in update:
            resolve_knowledge_sources((*lower_layers, merged))
        if "artifact_destinations" in update:
            resolve_artifact_destinations((*lower_layers, merged))
        # An existing file is edited in place, so its comments and untouched lines stay; a whole render is the fallback.
        edited = edit_toml_text(raw.replace("\r\n", "\n"), existing, merged) if old is not None else None
        _atomic_write_text(target, edited or render_toml_document(merged), private=private, like=old)


def write_profile(
    payload: Any,
    *,
    scope: str,
    project_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Validate and atomically write core profile, knowledge source, or destination settings."""
    update = _validate_write_payload(payload)
    needs_lower = "knowledge_sources" in update or "artifact_destinations" in update

    def _reject_linked_bmad(root: Path) -> None:
        bmad_dir = root / "_bmad"
        if _is_link(bmad_dir):
            raise OSError(f"refusing to write through symlink or junction: {bmad_dir}")

    def _write_with_scope(target: Path, target_update: dict[str, Any], target_scope: str) -> None:
        if project_root is not None and target_scope in ("team", "project"):
            _reject_linked_bmad(project_root)
        kwargs: dict[str, Any] = {}
        if needs_lower:
            kwargs["lower_layers"] = _lower_layers_for_scope(target_scope, project_root=project_root)
        if target_scope == "team":
            kwargs["private"] = False
        elif target_scope == "project" and project_root is not None:
            kwargs["seed_fallback"] = worktree_fallback_user_config_candidate(project_root)
        _write_single_target(target, target_update, **kwargs)

    if scope == "team":
        if project_root is None:
            raise ConfigError("--project-root is required when --scope team is used")
        personal_only = sorted(set(update) & {"models", "capabilities", "tooling"})
        if personal_only:
            raise ConfigError(
                f"personal-only keys ({', '.join(personal_only)}) cannot be written with `--scope team`; "
                "write them with `--scope project`"
            )
        team_target = project_team_config_path(project_root)
        _write_with_scope(team_target, update, "team")
        return 0, {
            "status": "written",
            "scope": "team",
            "path": str(team_target),
        }

    if scope == "project":
        if project_root is None:
            raise ConfigError("--project-root is required when --scope project is used")
        project_target = project_user_config_path(project_root)
        _write_with_scope(project_target, update, "project")
        return 0, {
            "status": "written",
            "scope": "project",
            "path": str(project_target),
        }

    raise ConfigError(f"invalid scope: {scope!r}")


def _read_json_arg(raw: str) -> Any:
    if raw == "-":
        return json.loads(sys.stdin.read())
    stripped = raw.lstrip()
    if stripped.startswith(("[", "{")):
        return json.loads(raw)
    candidate = Path(raw)
    try:
        is_file = candidate.is_file()
    except OSError:
        is_file = False
    if is_file:
        return json.loads(candidate.read_text(encoding="utf-8-sig"))
    return json.loads(raw)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic environment scan, non-guessing model classification, and user config writer."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_p = subparsers.add_parser("scan", help="Scan local CLIs, installed tool skills, and existing user config.")
    scan_p.add_argument("--project-root", type=Path)
    scan_p.add_argument("--harness", help="Optional active harness slug.")
    scan_p.add_argument(
        "--root", type=Path, action="append", default=[], help="Active skills root folder (repeatable)."
    )

    classify_p = subparsers.add_parser(
        "classify-models",
        help="Classify detected harness models (metadata -> verified catalog -> unclassified) and compute seen_models delta.",
    )
    classify_p.add_argument("--skill", type=Path, required=True, help="Path to the bmad skill directory.")
    classify_p.add_argument("--harness", required=True, help="Active harness slug.")
    classify_p.add_argument(
        "--models-json",
        required=True,
        help="JSON array (inline, file path, or `-` for stdin) of model IDs or {id, label?, tier?} objects.",
    )
    classify_p.add_argument("--project-root", type=Path)

    write_p = subparsers.add_parser(
        "write",
        help="Validate and atomically merge confirmed models, capabilities, tooling, knowledge sources, and artifact destinations into config.",
    )
    write_p.add_argument("--input", required=True, help="JSON payload (file path, inline JSON, or `-` for stdin).")
    write_p.add_argument("--scope", choices=("project", "team"), default="project")
    write_p.add_argument("--project-root", type=Path, required=True)

    args = parser.parse_args(argv)

    try:
        if args.command == "scan":
            resolved_root = args.project_root.resolve() if args.project_root else find_project_root()
            report = scan_environment(
                project_root=resolved_root,
                harness=args.harness,
                roots=tuple(r.resolve() for r in args.root),
            )
            _write_json(report)
            return 0

        if args.command == "classify-models":
            detected = _read_json_arg(args.models_json)
            catalog_path = args.skill.resolve() / "assets" / "model-catalog.toml"
            resolved_root = args.project_root.resolve() if args.project_root else find_project_root()
            report = classify_models(
                detected,
                harness=args.harness,
                catalog_path=catalog_path,
                project_root=resolved_root,
            )
            _write_json(report)
            return 0

        if args.command == "write":
            try:
                payload = _read_json_arg(args.input)
            except PermissionError as error:
                sys.stderr.write(f"error: permission denied reading {args.input}: {error}\n")
                return 1
            code, report = write_profile(
                payload,
                scope=args.scope,
                project_root=args.project_root.resolve(),
            )
            _write_json(report)
            return code
    except PermissionError as error:
        if args.command == "write":
            target_hint = f" to {args.project_root}" if args.project_root is not None else ""
            sys.stderr.write(
                f"error: permission denied writing{target_hint}: {error}; "
                "pass --project-root pointing to a writable project directory\n"
            )
        else:
            target_hint = f" from {args.project_root}" if args.project_root is not None else ""
            sys.stderr.write(f"error: permission denied reading{target_hint}: {error}\n")
        return 1
    except (ConfigError, json.JSONDecodeError, OSError, UnicodeError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    raise SystemExit(main())
