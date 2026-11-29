# /// script
# requires-python = ">=3.11"
# ///
"""Shared strict TOML loading, global layer resolution, and core config helpers."""

from __future__ import annotations

import copy
import os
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
KNOWLEDGE_SOURCE_KINDS = ("mcp", "cli", "path", "url")
KNOWLEDGE_SOURCE_MODES = ("active", "disabled")
ARTIFACT_DESTINATION_KINDS = ("mcp", "cli", "path", "host")
ARTIFACT_DESTINATION_MODES = ("ask", "manual", "auto", "disabled")
ARTIFACT_DESTINATION_FORMATS = ("markdown", "html", "both")
_KNOWLEDGE_SOURCE_FIELDS = frozenset({"kind", "target", "tool", "scope", "guidance", "mode"})
_ARTIFACT_DESTINATION_FIELDS = frozenset({"kind", "target", "for", "tool", "format", "mode", "guidance"})
_ENTRY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*\Z")
_UNSET = object()
_HARNESS_SLUG_RE = re.compile(r"[^a-z0-9]+")


def global_bmad_dir() -> Path | None:
    """Return the user's global `~/.bmad` directory, or None when home cannot be resolved."""
    try:
        return Path.home() / ".bmad"
    except (RuntimeError, OSError):
        return None


def project_team_config_path(project_root: Path) -> Path:
    """Return the project-local committed team override central config path."""
    return project_root / "_bmad" / "custom" / "config.toml"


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
