# /// script
# requires-python = ">=3.11"
# ///
"""Shared strict TOML loading, global layer resolution, and model/capability helpers."""

from __future__ import annotations

import copy
import re
import tomllib
from collections.abc import Iterable
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a present configuration layer cannot be used safely."""


_KEYED_MERGE_FIELDS = ("code", "id")
RESERVED_CUSTOM_FILES = frozenset({"config.toml", "config.user.toml", "bmad-state.user.toml"})
MODEL_TIERS = ("quick", "standard", "deep", "router")
_CAPABILITY_KEYS = frozenset({"subagents", "inline_visuals", "computer_use", "browser_interaction"})
_UNSET = object()
_HARNESS_SLUG_RE = re.compile(r"[^a-z0-9]+")


def global_bmad_dir() -> Path | None:
    """Return the user's global `~/.bmad` directory, or None when home cannot be resolved."""
    try:
        return Path.home() / ".bmad"
    except (RuntimeError, OSError):
        return None


def project_user_config_path(project_root: Path) -> Path:
    """Return the project-local personal central config path."""
    return project_root / "_bmad" / "custom" / "config.user.toml"


def normalize_harness_slug(harness: str) -> str:
    """Normalize a harness name into a lowercase kebab-case slug."""
    slug = _HARNESS_SLUG_RE.sub("-", harness.strip().lower()).strip("-")
    if not slug:
        raise ConfigError(f"invalid harness identifier: {harness!r}")
    return slug


def load_toml(path: Path, *, required: bool = False, ignore_os_error: bool = False) -> dict[str, Any]:
    """Load a TOML table, allowing absence (and optionally OSError/PermissionError) for optional layers."""
    try:
        exists = path.exists()
    except OSError as error:
        if ignore_os_error and not required:
            return {}
        raise ConfigError(f"failed to stat {path}: {error}") from error
    if not exists:
        if required:
            raise ConfigError(f"required TOML file not found: {path}")
        return {}
    try:
        is_file = path.is_file()
    except OSError as error:
        if ignore_os_error and not required:
            return {}
        raise ConfigError(f"failed to stat {path}: {error}") from error
    if not is_file:
        raise ConfigError(f"TOML layer is not a file: {path}")
    try:
        # utf-8-sig: Windows editors can save a byte-order mark, which tomllib rejects.
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        if ignore_os_error and not required:
            return {}
        raise ConfigError(f"failed to read {path}: {error}") from error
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


def _resolve_global_dir(global_dir: Any) -> Path | None:
    if global_dir is _UNSET:
        return global_bmad_dir()
    return global_dir


def central_config_layers(
    project_root: Path | None,
    *,
    global_dir: Path | None = _UNSET,  # type: ignore[assignment]
    require_project: bool = True,
) -> tuple[dict[str, Any], ...]:
    """Load central config layers in ascending precedence (lowest -> highest).

    Precedence:
      1. ~/.bmad/config.toml                   (global personal, optional, sandbox-safe)
      2. <project-root>/_bmad/config.toml      (project team, required unless require_project=False)
      3. <project-root>/_bmad/custom/config.toml      (team overrides, optional)
      4. <project-root>/_bmad/custom/config.user.toml (project personal, optional)
    """
    layers: list[dict[str, Any]] = []
    resolved_global = _resolve_global_dir(global_dir)
    if resolved_global is not None:
        layers.append(load_toml(resolved_global / "config.toml", ignore_os_error=True))
    if project_root is not None:
        bmad_dir = project_root / "_bmad"
        layers.append(load_toml(bmad_dir / "config.toml", required=require_project))
        layers.append(load_toml(bmad_dir / "custom" / "config.toml"))
        layers.append(load_toml(bmad_dir / "custom" / "config.user.toml"))
    return tuple(layers)


def load_central_config(
    project_root: Path,
    *,
    global_dir: Path | None = _UNSET,  # type: ignore[assignment]
) -> dict[str, Any]:
    return merge_layers(central_config_layers(project_root, global_dir=global_dir, require_project=True))


def load_customization(project_root: Path | None, skill_dir: Path) -> dict[str, Any]:
    skill_name = skill_dir.name
    custom_dir = project_root / "_bmad" / "custom" if project_root else None
    return merge_layers(
        (
            load_toml(skill_dir / "customize.toml", required=True),
            load_toml(custom_dir / f"{skill_name}.toml") if custom_dir else {},
            load_toml(custom_dir / f"{skill_name}.user.toml") if custom_dir else {},
        )
    )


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
      - Across layers (global -> project team -> project user): a higher layer setting a tier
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
