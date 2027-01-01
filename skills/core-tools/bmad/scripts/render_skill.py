#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["jinja2>=3.1"]
# ///
"""Render a skill's Markdown sources in memory or into an immutable project snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tomllib
from collections.abc import Callable, Iterable
from datetime import date, time
from pathlib import Path
from typing import Any, NamedTuple

import jinja2

# Installed scripts are consumer files, not a location for interpreter caches.
sys.dont_write_bytecode = True

from config_utils import (  # noqa: E402
    ConfigError,
    activation_guidance,
    apply_worktree_path_fallbacks,
    central_config_layers_for_roots,
    discover_default_skill_roots,
    find_bmad_roots,
    find_project_root,
    is_path_field,
    language_guidance,
    load_customization_for_roots,
    load_toml,
    merge_layers,
    resolve_worktree_path_fallback,
    structural_merge,
)


class RenderError(ValueError):
    """Raised when rendering cannot safely publish a snapshot."""


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise RenderError(message)


_PARAMETER = r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*"
# Bump when a skill comes to depend on new renderer behavior, and raise the
# `--require-version` its SKILL.md passes, so a stale project copy halts.
RENDERER_VERSION = 6
_WINDOWS = os.name == "nt"
# MAX_PATH (260) less the 12 characters Windows keeps free when it creates a folder.
_WINDOWS_PATH_LIMIT = 248


def _hash_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=_json_scalar).encode(
        "utf-8"
    )


def _json_scalar(value: Any) -> str:
    if isinstance(value, (date, time)):
        return value.isoformat()
    raise TypeError(f"unsupported JSON value: {type(value).__name__}")


def _toml_literal(text: str, label: str) -> Any:
    try:
        parsed = tomllib.loads(f"value = {text}")
    except tomllib.TOMLDecodeError as error:
        raise RenderError(f"invalid TOML value for {label}: {error}") from error
    if set(parsed) != {"value"}:
        raise RenderError(f"{label} must contain a single TOML value")
    return parsed["value"]


def _invocation_customization(
    defaults: dict[str, Any], overrides: Path | None, assignments: list[str]
) -> tuple[dict[str, Any], dict[str, Any]]:
    file_layer = load_toml(overrides, required=True) if overrides is not None else {}
    command_layer: dict[str, Any] = {}
    assigned: list[str] = []
    for assignment in assignments:
        path, separator, raw = assignment.partition("=")
        if not separator or re.fullmatch(_PARAMETER, path) is None:
            raise RenderError(f"invalid --set assignment {assignment!r}; expected bare dotted key=value")
        # A repeated or overlapping path is a caller mistake, not a precedence rule.
        for earlier in assigned:
            if path == earlier or path.startswith(f"{earlier}.") or earlier.startswith(f"{path}."):
                raise RenderError(f"--set `{path}` conflicts with earlier --set `{earlier}`")
        assigned.append(path)
        default = _lookup(defaults, path, "customization parameter")
        value = (
            raw if isinstance(default, str) and not raw.lstrip().startswith(('"', "'")) else _toml_literal(raw, path)
        )
        target = command_layer
        parts = path.split(".")
        for part in parts[:-1]:
            target = target.setdefault(part, {})
        target[parts[-1]] = value
    return file_layer, command_layer


def _leaf_paths(table: dict[str, Any], prefix: str = "") -> set[str]:
    leaves: set[str] = set()
    for key, value in table.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            leaves |= _leaf_paths(value, f"{path}.")
        else:
            leaves.add(path)
    return leaves


def _declares(defaults: dict[str, Any], path: str) -> bool:
    node: Any = defaults
    parts = path.split(".")
    for index, part in enumerate(parts):
        if not isinstance(node, dict):
            return False
        if index > 0 and len(node) == 0:
            # Open subtable in customize.toml (an empty `{}` table): allow user-defined keys below it.
            return True
        if part not in node:
            return False
        node = node[part]
    return True


def _check_persistent_layers(
    project_roots: Iterable[Path] | Path, skill_dir: Path, defaults: dict[str, Any] | None
) -> None:
    """A persistent override may only set keys the skill declares; a stale or misspelled key halts."""
    roots = (project_roots,) if isinstance(project_roots, Path) else tuple(project_roots)
    for root in roots:
        custom_dir = root / "_bmad" / "custom"
        for layer in (custom_dir / f"{skill_dir.name}.toml", custom_dir / f"{skill_dir.name}.user.toml"):
            undeclared = sorted(path for path in _leaf_paths(load_toml(layer)) if not _declares(defaults or {}, path))
            if undeclared:
                raise RenderError(f"{layer} sets keys {skill_dir.name} does not declare: {', '.join(undeclared)}")


def _lookup(data: dict[str, Any], dotted_path: str, label: str) -> Any:
    current: Any = data
    for part in dotted_path.split("."):
        if not isinstance(current, dict) or part not in current:
            raise RenderError(f"missing {label} `{dotted_path}`")
        current = current[part]
    return current


def _require_string(value: Any, label: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise RenderError(f"{label} must be a string, got {type(value).__name__}")
    if not allow_empty and not value.strip():
        raise RenderError(f"{label} must not be empty")
    return value


def _require_string_list(value: Any, label: str) -> list[str]:
    if not isinstance(value, list):
        raise RenderError(f"{label} must be a list, got {type(value).__name__}")
    result = []
    for index, item in enumerate(value):
        result.append(_require_string(item, f"{label}[{index}]"))
    return result


def _require_review_layers(value: Any, label: str) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise RenderError(f"{label} must be a list of tables")
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, item in enumerate(value):
        item_label = f"{label}[{index}]"
        if not isinstance(item, dict):
            raise RenderError(f"{item_label} must be a table")
        identifier = _require_string(item.get("id"), f"{item_label}.id")
        if identifier in seen:
            raise RenderError(f"duplicate review layer id `{identifier}`")
        seen.add(identifier)
        layer = {
            "id": identifier,
            "name": _require_string(item.get("name", identifier), f"{item_label}.name"),
            "instruction": _require_string(item.get("instruction"), f"{item_label}.instruction", allow_empty=True),
        }
        if "when" in item:
            layer["when"] = _require_string(item["when"], f"{item_label}.when")
        result.append(layer)
    return result


def _keyed_by_code(tables: list[dict[str, Any]]) -> bool:
    """Menus key their items on `code`; review layers on `id`. Same order as `structural_merge`."""
    return all(isinstance(table.get("code"), str) for table in tables)


def _require_keyed_tables(value: Any, label: str, key: str) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise RenderError(f"{label} must be a list of tables")
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, item in enumerate(value):
        item_label = f"{label}[{index}]"
        if not isinstance(item, dict):
            raise RenderError(f"{item_label} must be a table")
        identifier = _require_string(item.get(key), f"{item_label}.{key}")
        if identifier in seen:
            raise RenderError(f"duplicate {label} {key} `{identifier}`")
        seen.add(identifier)
        result.append(
            {field: _require_string(text, f"{item_label}.{field}", allow_empty=True) for field, text in item.items()}
        )
    return result


def _standalone_guide(skill_dir: Path) -> Path | None:
    """A combined skill and module ships its guide next to its workflow."""
    from bmod_utils import guidance_path

    manifest = skill_dir / "bmod.toml"
    try:
        record = load_toml(manifest).get("bmod")
        relative = guidance_path(record, manifest) if isinstance(record, dict) else None
    except (ConfigError, ValueError):
        # Discovery and activation report invalid declarations.
        return None
    return (skill_dir / relative).resolve() if relative else None


def _load_sources(skill_dir: Path) -> dict[str, str]:
    guide = _standalone_guide(skill_dir)
    sources: dict[str, str] = {}
    for candidate in sorted(skill_dir.rglob("*.md")):
        if candidate.name == "SKILL.md" or (guide and candidate.resolve() == guide):
            continue
        name = candidate.relative_to(skill_dir).as_posix()
        if name.startswith(".eval-results/"):
            continue  # eval reports are output, not templates
        path = candidate.resolve(strict=True)
        if not path.is_relative_to(skill_dir):
            raise RenderError(f"render source escapes skill directory: {name}")
        if not path.is_file():
            raise RenderError(f"render source is missing or not a file: {path}")
        try:
            sources[name] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise RenderError(f"failed to read render source {path}: {error}") from error
    if "workflow.md" not in sources:
        raise RenderError(f"render entry is missing: {skill_dir / 'workflow.md'}")
    return sources


def _load_assets(skill_dir: Path, only: str | None = None) -> dict[str, bytes]:
    """Non-Markdown files under assets/ are copied into the generation unchanged, so a
    customization value's `{skill-root}` (bound to the generation) reaches them too."""
    assets: dict[str, bytes] = {}
    guide = _standalone_guide(skill_dir)
    for candidate in sorted((skill_dir / "assets").rglob("*")):
        if candidate.suffix == ".md" or (guide and candidate.resolve() == guide) or not candidate.is_file():
            continue
        name = candidate.relative_to(skill_dir).as_posix()
        if only is not None and name != only:
            continue
        path = candidate.resolve(strict=True)
        if not path.is_relative_to(skill_dir / "assets" if only is not None else skill_dir):
            raise RenderError(f"render asset escapes skill directory: {name}")
        try:
            assets[name] = path.read_bytes()
        except OSError as error:
            raise RenderError(f"failed to read render asset {path}: {error}") from error
    return assets


def _resolve_config_value(value: Any, label: str, project_root: Path, *, is_path: bool = False) -> str:
    text = _require_string(value, label)
    if is_path:
        fallback = resolve_worktree_path_fallback(text, project_root)
        if fallback is not None:
            return fallback.as_posix()
    if "{project-root}" not in text:
        return text
    resolved = text.replace("{project-root}", project_root.as_posix())
    if not Path(resolved).is_absolute():
        raise RenderError(f"{label} must resolve to an absolute path: {resolved}")
    return resolved


def _find_config_values(
    data: Any,
    key: str,
    prefix: str = "",
    parts: tuple[str, ...] = (),
) -> list[tuple[str, tuple[str, ...], Any, dict[str, Any]]]:
    matches: list[tuple[str, tuple[str, ...], Any, dict[str, Any]]] = []
    if not isinstance(data, dict):
        return matches
    for name, value in data.items():
        path = f"{prefix}.{name}" if prefix else name
        child_parts = (*parts, name)
        if name == key and not isinstance(value, (dict, list)):
            matches.append((path, child_parts, value, data))
        matches.extend(_find_config_values(value, key, path, child_parts))
    return matches


def _resolve_short_config(central: dict[str, Any], key: str, project_root: Path) -> tuple[str, str]:
    matches = _find_config_values(central, key)
    if not matches:
        raise RenderError(f"missing config value `{key}`")
    # Equal values in several modules are one value; the type keeps `true` and `1` apart.
    if len({(type(value), value) for _, _, value, _ in matches}) > 1:
        paths = ", ".join(path for path, _, _, _ in matches)
        raise RenderError(f"ambiguous config value `{key}` found at: {paths}")
    path, path_parts, value, parent_table = matches[0]
    return path, _resolve_config_value(
        value,
        f"config.{path}",
        project_root,
        is_path=is_path_field(path_parts, parent_table),
    )


def _format_markdown_list(items: list[str]) -> str:
    if not items:
        return "_None._"
    rendered = []
    for item in items:
        lines = item.splitlines() or [""]
        rendered.append("- " + lines[0])
        rendered.extend("  " + line for line in lines[1:])
    return "\n".join(rendered)


def _format_review_layers(layers: list[dict[str, str]]) -> str:
    active = [layer for layer in layers if layer["instruction"].strip()]
    if not active:
        return "No active review layers. HALT with blocking condition `no active review layers`."
    sections = []
    for layer in active:
        section = [f"#### {layer['name']} (`{layer['id']}`)"]
        if layer.get("when"):
            section.extend(["", f"Run only when: {layer['when']}"])
        section.extend(["", layer["instruction"].strip()])
        sections.append("\n".join(section))
    return "\n\n".join(sections)


def _resolve_customization_value(value: Any, default: Any, label: str) -> Any:
    """Validate an effective customization leaf against the shape of its shipped default."""
    if isinstance(default, str):
        # Agent voice fields and chat prefixes can be explicitly cleared.
        allow_empty = not default.strip() or label in {
            "customization.agent.icon",
            "customization.workflow.icon",
            "customization.agent.role",
            "customization.agent.identity",
            "customization.agent.communication_style",
        }
        return _require_string(value, label, allow_empty=allow_empty)
    if isinstance(default, list):
        if default and all(isinstance(item, dict) for item in default):
            if _keyed_by_code(default):
                return _require_keyed_tables(value, label, "code")
            return _require_review_layers(value, label)
        return _require_string_list(value, label)
    if isinstance(default, (bool, int, float, date, time)):
        if type(value) is not type(default):
            raise RenderError(f"{label} must be {type(default).__name__}, got {type(value).__name__}")
        return value
    raise RenderError(f"{label} has unsupported default type {type(default).__name__}")


class _Text(str):
    """A customization string. Looping over one is a template mistake, not a walk over its characters."""

    def __new__(cls, value: str, label: str) -> _Text:
        text = super().__new__(cls, value)
        text.label = label
        return text

    def __iter__(self):
        raise RenderError(f"`{self.label}` is a string, not a list")


class _Derived:
    """A name the renderer computes from the central config, when a template reaches it."""

    def __init__(self, compute: Callable[[], Any]) -> None:
        self.compute = compute


class _MarkdownList(list):
    """A string-list customization; inserted directly it renders as the Markdown list it always did."""

    def __str__(self) -> str:
        return _format_markdown_list(list(self))


class _LayerList(list):
    """A review-layer customization; inserted directly it renders as lens sections."""

    def __str__(self) -> str:
        return _format_review_layers(list(self))


class _TableList(list):
    """A code-keyed table customization such as a menu; inserted directly it renders one bullet per table."""

    def __str__(self) -> str:
        return _format_markdown_list(["\n".join(f"{key}: {text}" for key, text in table.items()) for table in self])


def _bind_customization(value: Any, label: str, root: str) -> Any:
    """Bind `{skill-root}` in customization prose to the generation and wrap lists for insertion."""
    if isinstance(value, str):
        return _Text(value.replace("{skill-root}", root), label)
    if isinstance(value, list):
        if value and all(isinstance(item, dict) for item in value):
            tables = [{key: text.replace("{skill-root}", root) for key, text in table.items()} for table in value]
            return _TableList(tables) if _keyed_by_code(tables) else _LayerList(tables)
        return _MarkdownList([item.replace("{skill-root}", root) for item in value])
    return value


class _Table:
    """A dotted namespace over a TOML table. Names never hit Python attributes, so `workflow.items` is a lookup."""

    def __init__(self, path: str) -> None:
        self._path = path

    def _child(self, name: str) -> str:
        return f"{self._path}.{name}"

    def _resolve(self, name: str) -> Any:
        raise NotImplementedError

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return self._resolve(name)

    def __getitem__(self, name: Any) -> Any:
        if not isinstance(name, str):
            raise RenderError(f"`{self._path}` is indexed by name, not {name!r}")
        return self._resolve(name)

    def __str__(self) -> str:
        raise RenderError(f"`{self._path}` is a table, not a value")


class _ConfigTable(_Table):
    """`config.key` looks up a scalar anywhere in the central config (equal copies resolve; differing copies halt); `config.a.b.c` is a path."""

    def __init__(
        self,
        central: dict[str, Any],
        table: dict[str, Any],
        path: str,
        ctx: _RenderContext,
        parts: tuple[str, ...] = (),
    ) -> None:
        super().__init__(path)
        self._central = central
        self._table = table
        self._ctx = ctx
        self._parts = parts

    def _resolve(self, name: str) -> Any:
        if self._path == "config" and name not in self._table:
            path, resolved = _resolve_short_config(self._central, name, self._ctx.project_root)
            self._ctx.inputs[f"config.{path}"] = resolved
            return _Text(resolved, f"config.{path}")
        label = self._child(name)
        if name not in self._table:
            raise RenderError(f"missing config value `{label.removeprefix('config.')}`")
        value = self._table[name]
        child_parts = (*self._parts, name)
        if isinstance(value, dict):
            return _ConfigTable(self._central, value, label, self._ctx, child_parts)
        resolved = _resolve_config_value(
            value,
            label,
            self._ctx.project_root,
            is_path=is_path_field(child_parts, self._table),
        )
        self._ctx.inputs[label] = resolved
        return _Text(resolved, label)


class _CustomizationTable(_Table):
    """The effective customization, each leaf validated against its `customize.toml` default."""

    def __init__(self, defaults: dict[str, Any] | None, values: dict[str, Any], path: str, ctx: _RenderContext) -> None:
        super().__init__(path)
        self._defaults = defaults
        self._values = values
        self._ctx = ctx

    def _resolve(self, name: str) -> Any:
        path = self._child(name)
        if self._defaults is None:
            raise RenderError(f"`{path}` requires customize.toml")
        if name not in self._defaults:
            raise RenderError(f"missing customization parameter `{path}`")
        if name not in self._values:
            raise RenderError(f"missing customization value `{path}`")
        default, value = self._defaults[name], self._values[name]
        label = f"customization.{path}"
        if isinstance(default, dict):
            if not isinstance(value, dict):
                raise RenderError(f"{label} must be a table, got {type(value).__name__}")
            return _CustomizationTable(default, value, path, self._ctx)
        resolved = _resolve_customization_value(value, default, label)
        self._ctx.inputs[label] = resolved
        return _bind_customization(resolved, label, self._ctx.destination)


class _RenderContext:
    """One rendering pass: the values it serves and the rendered() links each source makes."""

    def __init__(
        self,
        *,
        central: dict[str, Any],
        language_sources: dict,
        defaults: dict[str, Any] | None,
        customization: dict[str, Any],
        source_names: set[str],
        project_root: Path,
        destination: str,
    ) -> None:
        self.project_root = project_root
        self.destination = destination
        self.inputs: dict[str, Any] = {}
        self.links: dict[str, set[str]] = {}
        self._source_names = source_names
        self.variables = {
            "config": _ConfigTable(central, central, "config", self),
            "workflow": _CustomizationTable(
                None if defaults is None else defaults.get("workflow", {}),
                customization.get("workflow", {}),
                "workflow",
                self,
            ),
            "agent": _CustomizationTable(
                None if defaults is None else defaults.get("agent", {}),
                customization.get("agent", {}),
                "agent",
                self,
            ),
            "rendered": self._rendered,
            "halt": self._halt,
            "initiative_folder": _Derived(self._initiative_folder),
        }
        self._central = central
        self._language_sources = language_sources
        for name in ("language_guidance", "conversation_language_guidance", "document_language_guidance"):
            self.variables[name] = _Derived(lambda name=name: self._language_guidance(name))

    def _language_guidance(self, name: str) -> str:
        guidance = language_guidance(self._central, name, sources=self._language_sources)
        self.inputs[name] = guidance
        return guidance

    def _initiative_folder(self) -> _Text:
        """`core.output_folder`, extended by `/<core.active_initiative>` when an initiative is set."""
        folder = str(self.variables["config"].core.output_folder)
        core = self._central.get("core")
        initiative = core.get("active_initiative") if isinstance(core, dict) else None
        if initiative is not None:
            folder = f"{folder}/{_require_string(initiative, 'config.core.active_initiative')}"
        self.inputs["initiative_folder"] = folder
        return _Text(folder, "initiative_folder")

    @staticmethod
    def _halt(message: Any) -> str:
        """Let a template reject its inputs; the caller prefixes the source and line."""
        raise RenderError(str(message))

    @jinja2.pass_context
    def _rendered(self, context: jinja2.runtime.Context, target: Any) -> str:
        if not isinstance(target, str) or target not in self._source_names:
            raise RenderError(f"rendered() targets undeclared source: {target}")
        self.links.setdefault(context.name or "", set()).add(target)
        return f"{self.destination}/{target}"


class _Context(jinja2.runtime.Context):
    """Reaching a derived name computes it, so only the values a template reads key its generation."""

    def resolve_or_missing(self, key: str) -> Any:
        value = super().resolve_or_missing(key)
        return value.compute() if isinstance(value, _Derived) else value


class _SourceLoader(jinja2.BaseLoader):
    """Serve sources by name, and name them so template frames carry `source:line`."""

    def __init__(self, sources: dict[str, str]) -> None:
        self._sources = sources

    def get_source(self, environment: jinja2.Environment, template: str) -> tuple[str, str, Any]:
        if template not in self._sources:
            raise jinja2.TemplateNotFound(template)
        return self._sources[template], template, lambda: True


def _template_location(error: BaseException, source_names: set[str]) -> str | None:
    if isinstance(error, jinja2.TemplateSyntaxError):
        return f"{error.name}:{error.lineno}" if error.name else None
    location = None
    traceback = error.__traceback__
    while traceback is not None:
        filename = traceback.tb_frame.f_code.co_filename
        if filename in source_names:
            location = f"{filename}:{traceback.tb_lineno}"
        traceback = traceback.tb_next
    return location


def _render_sources(sources: dict[str, str], skill_dir: Path, context: _RenderContext) -> dict[str, str]:
    """Render every source as a Jinja2 template against the context; return the non-empty outputs."""
    # Skill sources name their bundled non-Markdown files (scripts, assets)
    # through {skill-root}; those stay in the installed skill directory.
    bound = {name: content.replace("{skill-root}", skill_dir.as_posix()) for name, content in sources.items()}
    environment = jinja2.Environment(
        loader=_SourceLoader(bound),
        undefined=jinja2.StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.context_class = _Context
    rendered: dict[str, str] = {}
    for name in sources:
        try:
            rendered[name] = environment.get_template(name).render(context.variables)
        except Exception as error:
            location = _template_location(error, set(sources))
            message = str(error) if isinstance(error, (RenderError, ConfigError, jinja2.TemplateError)) else repr(error)
            raise RenderError(f"{location or name}: {message}") from error
    # A source whose body renders to nothing is left out; links into it from survivors are broken.
    omitted = {name for name, text in rendered.items() if not text.strip()}
    if "workflow.md" in omitted:
        raise RenderError("workflow.md: rendered empty")
    for name in sorted(set(rendered) - omitted):
        for target in sorted(context.links.get(name, set()) & omitted):
            raise RenderError(f"{name}: rendered() targets omitted source: {target}")
    return {name: text for name, text in rendered.items() if name not in omitted}


def _verify_existing(destination: Path, manifest: dict[str, Any]) -> None:
    manifest_path = destination / "manifest.json"
    try:
        existing = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RenderError(f"corrupt existing generation {destination}: {error}") from error
    if existing != manifest:
        raise RenderError(f"generation collision or corruption at {destination}")
    # Only the manifest's own files are verified. Anything else in the folder (Thumbs.db,
    # editor swap files, sync conflict copies) is read by nobody and is left alone.
    missing = sorted(name for name in manifest["outputs"] if not (destination / name).is_file())
    if missing:
        raise RenderError(
            f"generation is missing rendered files: {', '.join(missing)} in {destination}; "
            "deleting that folder is safe because the next run renders it again"
        )
    for name, expected_hash in manifest["outputs"].items():
        try:
            actual_hash = _hash_bytes((destination / name).read_bytes())
        except OSError as error:
            raise RenderError(f"failed to verify {destination / name}: {error}") from error
        if actual_hash != expected_hash:
            raise RenderError(f"generation output hash mismatch: {destination / name}")


def _publish_dir_mode(path: Path) -> None:
    """Give a private staging folder the mode a plain mkdir would give it under the umask."""
    if sys.platform == "win32":
        return  # POSIX mode bits do not apply; Windows staging inherits its ACLs.
    mask = os.umask(0o022)
    os.umask(mask)
    # Keep a setgid bit staging inherited from a shared parent, as a plain mkdir would.
    path.chmod((0o777 & ~mask) | (path.stat().st_mode & stat.S_ISGID))


def _publish(destination: Path, outputs: dict[str, bytes], manifest: dict[str, Any]) -> None:
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            _verify_existing(destination, manifest)
            return
        # One attempt, not mkdtemp: on Windows, older Pythons' mkdtemp takes "access denied"
        # for a name collision and tries the next name, some two billion times. The render
        # would hang in a folder it cannot write to instead of halting.
        # No longer than the generation name, so staging never sets the longest path.
        staging = destination.parent / f".staging-{os.urandom(4).hex()}"
        staging.mkdir(mode=0o700)
        try:
            for name, content in outputs.items():
                path = staging / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            (staging / "manifest.json").write_bytes(
                json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True, default=_json_scalar).encode("utf-8")
                + b"\n"
            )
            _publish_dir_mode(staging)
            try:
                os.rename(staging, destination)
            except OSError:
                if destination.exists():
                    _verify_existing(destination, manifest)
                else:
                    raise
        finally:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
    except PermissionError as error:
        raise RenderError(
            f"permission denied writing render snapshot under {destination.parent}: {error}; "
            "pass --project-root pointing to a writable project directory or relax sandbox write restrictions"
        ) from error
    except OSError as error:
        # Windows reports a path past MAX_PATH as a missing file (WinError 2 or 3) or a name too long (206),
        # which hides the cause; any other error keeps its own message.
        name = str(error.filename or "")
        too_long = isinstance(error, FileNotFoundError) or getattr(error, "winerror", None) == 206
        if _WINDOWS and too_long and len(name) >= _WINDOWS_PATH_LIMIT:
            raise RenderError(
                f"{error}; the path is {len(name)} characters, likely past what Windows allows without long paths: "
                "enable Windows long paths (LongPathsEnabled) or move the project to a shorter path"
            ) from error
        raise


class _InMemory(NamedTuple):
    documents: dict[str, str]
    selected: dict[str, Any]


def render(
    project_root: Path,
    skill_dir: Path,
    *,
    start: Path | None = None,
    overrides: Path | None = None,
    assignments: list[str] | None = None,
    skill_roots: tuple[Path, ...] = (),
    include_workspace: bool = True,
    in_memory: bool = False,
) -> Path | _InMemory:
    project_root = project_root.resolve(strict=True)
    skill_dir = skill_dir.resolve(strict=True)
    if not (project_root / "_bmad").is_dir():
        raise RenderError(f"project root does not contain _bmad/: {project_root}")

    sources = _load_sources(skill_dir)
    roots = find_bmad_roots(start or project_root, include_workspace=include_workspace) or (project_root,)
    effective_root = roots[-1]
    discovered = tuple(discover_default_skill_roots(roots)) if not skill_roots else ()
    effective_skill_roots = tuple(
        dict.fromkeys((*(root.resolve() for root in skill_roots), *discovered, skill_dir.parent))
    )
    language_sources = {}
    central_layers = central_config_layers_for_roots(
        roots, require_project=True, skill_roots=effective_skill_roots, language_sources=language_sources, start=start
    )
    central = apply_worktree_path_fallbacks(merge_layers(central_layers), effective_root)
    has_customization = bool(overrides is not None or assignments) or (skill_dir / "customize.toml").is_file()
    defaults = load_toml(skill_dir / "customize.toml", required=True) if has_customization else None
    _check_persistent_layers(roots, skill_dir, defaults)
    customization = load_customization_for_roots(roots, skill_dir) if has_customization else {}
    supplied: set[str] = set()
    if defaults is not None:
        file_layer, command_layer = _invocation_customization(defaults, overrides, assignments or [])
        customization = structural_merge(structural_merge(customization, file_layer), command_layer)
        supplied = _leaf_paths(file_layer) | _leaf_paths(command_layer)

    def render_pass(destination: str) -> tuple[_RenderContext, dict[str, str]]:
        context = _RenderContext(
            central=central,
            language_sources=language_sources,
            defaults=defaults,
            customization=customization,
            source_names=set(sources),
            project_root=project_root,
            destination=destination,
        )
        return context, _render_sources(sources, skill_dir, context)

    # Conversation needs no generation directory. A stable link lets the caller
    # request another rendered source using the same invocation and overrides.
    virtual_root = f"rendered://{skill_dir.name}"
    probe, documents = render_pass(virtual_root)
    # An override may only name a key some template actually read; values are validated where consumed.
    unused = sorted(path for path in supplied if f"customization.{path}" not in probe.inputs)
    if unused:
        raise RenderError(f"invocation override not used by this render: {', '.join(unused)}")
    if in_memory:
        core = central.get("core", {})
        return _InMemory(documents, {key: core.get(key) for key in ("active_initiative", "output_folder")})

    assets = _load_assets(skill_dir)
    # Copied assets key the generation like rendered sources do, so an edited asset is not served stale.
    source_hashes = {name: _hash_bytes(content.encode("utf-8")) for name, content in sources.items()}
    source_hashes |= {name: _hash_bytes(content) for name, content in assets.items()}
    root_hash = _hash_bytes(str(project_root).encode("utf-8"))[:12]
    slug = re.sub(r"[^a-z0-9]+", "-", project_root.name.lower()).strip("-") or "project"
    slug = slug[:80].rstrip("-") or "project"
    # The hash alone keeps projects sharing one `_bmad/` apart: the folder already sits in the project, and
    # repeating its name there pushed snapshots past the Windows path limit. The manifest keeps the slug.
    namespace = project_root / "_bmad" / "render" / skill_dir.name / root_hash

    # Store TOML date/time inputs in the same JSON representation used on disk.
    input_values = json.loads(_canonical_json(probe.inputs))
    renderer_hash = _hash_bytes(Path(__file__).read_bytes())
    identity = {
        "project_root": str(project_root),
        "skill_root": str(skill_dir),
        "renderer_sha256": renderer_hash,
        "jinja2_version": jinja2.__version__,
        "resolved_values": input_values,
        "source_sha256": source_hashes,
    }
    generation_hash = _hash_bytes(_canonical_json(identity))[:20]
    destination = namespace / generation_hash
    _, rendered = render_pass(destination.as_posix())
    outputs = {name: content.encode("utf-8") for name, content in rendered.items()} | assets
    output_hashes = {name: _hash_bytes(content) for name, content in outputs.items()}
    manifest = {
        "schema_version": 1,
        "skill": skill_dir.name,
        "project_root": str(project_root),
        "project_slug": slug,
        "root_hash": root_hash,
        "generation_hash": generation_hash,
        "inputs": identity,
        "outputs": output_hashes,
    }
    _publish(destination, outputs, manifest)
    return destination / "workflow.md"


def _resolve_project_root(raw: str | None, *, include_workspace: bool = True) -> Path:
    """The explicit `--project-root`, else the nearest folder containing `_bmad/` via cwd walk-up or linked-worktree
    `commondir`, else the project of an installed `_bmad/scripts/` copy.

    `abspath`, not `resolve`: a `_bmad/` linked to a shared runtime still belongs to the project that links it.
    """
    if raw is not None:
        return Path(raw)
    found = find_project_root(include_workspace=include_workspace)
    if found is not None:
        return found
    if include_workspace:
        scripts = Path(os.path.abspath(__file__)).parent
        if scripts.name == "scripts" and scripts.parent.name == "_bmad":
            return scripts.parent.parent
    raise RenderError("project root not found; pass --project-root pointing to the folder containing _bmad/")


def _is_skill_dir(path: Path) -> bool:
    try:
        return path.is_dir() and (path / "SKILL.md").is_file()
    except OSError:
        return False


def _dot_skill_roots(base: Path) -> list[Path]:
    """The `.<tool>/skills` folders directly under `base`, sorted by tool folder name."""
    try:
        entries = sorted(base.iterdir(), key=lambda path: path.name)
    except OSError:
        return []
    roots: list[Path] = []
    for entry in entries:
        try:
            if entry.name.startswith(".") and (entry / "skills").is_dir():
                roots.append(entry / "skills")
        except OSError:
            continue
    return roots


def _unique_skill_matches(roots: list[Path], name: str) -> list[Path]:
    """`<root>/<name>` for each root holding that skill, dropping links to a folder already listed."""
    matches: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        candidate = root / name
        if not _is_skill_dir(candidate):
            continue
        try:
            resolved = candidate.resolve(strict=True)
        except OSError:
            continue
        if resolved not in seen:
            seen.add(resolved)
            matches.append(candidate)
    return matches


def _resolve_skill_dir(raw: str, project_root: Path, roots: tuple[Path, ...] = ()) -> Path:
    """`--skill` when it is a directory; otherwise its last name looked up as `<name>/SKILL.md` in the `--root`
    folders (first wins), then the project's `.<tool>/skills`, then the home folder's (a second copy halts).
    """
    if not raw.strip():
        raise RenderError("skill directory not found: empty --skill")
    candidate = Path(raw)
    try:
        if candidate.is_dir():
            return candidate
        if candidate.exists():
            raise RenderError(f"skill path is not a directory: {raw}")
    except OSError as error:
        raise RenderError(f"cannot inspect skill path {raw}: {error}") from error

    name = candidate.name
    if name in ("", ".", ".."):
        raise RenderError(f"skill directory not found: {raw}")

    for root in roots:
        if _is_skill_dir(root / name):
            return root / name

    bases = [("project", project_root)]
    try:
        bases.append(("user skill", Path.home()))
    except RuntimeError:
        pass
    for scope, base in bases:
        matches = _unique_skill_matches(_dot_skill_roots(base), name)
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            joined = ", ".join(str(path) for path in matches)
            raise RenderError(
                f"skill {name!r} matches multiple directories in {scope} roots ({joined}); "
                "pass --skill <path> or --root"
            )

    raise RenderError(f"skill directory not found: {raw}")


def report_owed_setup(skill_dir: Path, project_root: Path, roots: tuple[Path, ...] = ()) -> None:
    # Runs before rendering so the note lands ahead of the printed workflow,
    # and still shows when rendering halts. It must never fail the render.
    try:
        import setup_check
    except Exception:
        return
    setup_check.report(skill_dir, project_root, roots)


def _conversation(workflow: str, guidance: dict, entry: Path | _InMemory) -> str:
    """Attach session text after rendering. It never enters Jinja, a manifest or a cached workflow."""
    blocks = []
    module = guidance.get("module_guidance", {})
    if "problem" in module:
        blocks.append(module["problem"])
    if "text" in module:
        blocks.append(f"{module['text']}\n\n{module['use']} ID {module['id']} · {module['source']}")
    if "working_preferences" in guidance:
        blocks.append(
            f"## Private working preferences\n\n{guidance['preference_scope']}\n\n{guidance['working_preferences']}"
        )
    if isinstance(entry, _InMemory):
        blocks.append("## Selected work\n\n" + json.dumps(entry.selected, ensure_ascii=False))
        blocks.append(
            "For `rendered://` links, rerun this command with `--section <link>`. "
            "Pass the full command when delegating. Respect the user's recording limits."
        )
    if not blocks:
        return workflow
    # Keep the specialist's heading first and leave the rendered instructions intact.
    heading, separator, body = workflow.partition("\n")
    if separator and heading.startswith("# "):
        return "\n\n".join([heading, *blocks, body])
    return "\n\n".join([*blocks, workflow])


def main() -> int:
    parser = _ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        default=None,
        help="project root containing _bmad/ (inferred from cwd, linked worktree, or script location when omitted)",
    )
    parser.add_argument("--skill", required=True)
    parser.add_argument(
        "--in-memory", action="store_true", help="print rendered instructions without writing a snapshot"
    )
    parser.add_argument("--section", help="relative rendered document or UTF-8 asset to read with --in-memory")
    parser.add_argument("--known-guidance", help="ID of module text still present in this conversation")
    parser.add_argument(
        "--require-version",
        type=int,
        default=None,
        help="minimum renderer contract version required by the skill",
    )
    parser.add_argument("--overrides", type=Path, help="invocation-only customization TOML file")
    parser.add_argument("--set", dest="assignments", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument(
        "--root",
        type=Path,
        action="append",
        default=[],
        help="a skills root the host has active, in precedence order, project roots first (repeatable)",
    )
    parser.add_argument(
        "--no-workspace",
        action="store_true",
        help="read only the resolved repo's own _bmad/ root without inheriting an outer workspace root",
    )
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    try:
        args = parser.parse_args()
        if args.section is not None and not args.in_memory:
            parser.error("--section requires --in-memory")
        if args.require_version is not None:
            if args.require_version < 1:
                raise RenderError(f"--require-version must be a positive integer, got {args.require_version}")
            if args.require_version > RENDERER_VERSION:
                raise RenderError(
                    f"this skill requires render_skill.py version {args.require_version}, "
                    f"but this project has version {RENDERER_VERSION}; update the bmad skill, then run bmad setup in this project"
                )
        include_workspace = not args.no_workspace
        project_root = _resolve_project_root(args.project_root, include_workspace=include_workspace)
        start = project_root if args.project_root else Path.cwd()
        roots = tuple(args.root)
        skill_dir = _resolve_skill_dir(args.skill, project_root, roots)
        report_owed_setup(skill_dir.resolve(), project_root.resolve(), roots)
        entry = render(
            project_root,
            skill_dir,
            start=start,
            overrides=args.overrides,
            assignments=args.assignments,
            skill_roots=roots,
            include_workspace=include_workspace,
            in_memory=args.in_memory,
        )
        if isinstance(entry, _InMemory):
            name = (args.section or "").removeprefix(f"rendered://{skill_dir.resolve().name}/")
            if args.section is not None and name != "workflow.md":
                section = entry.documents.get(name)
                if section is None:
                    asset = _load_assets(skill_dir.resolve(), only=name).get(name)
                    if asset is None or b"\0" in asset:
                        raise RenderError("unknown rendered section or non-text asset")
                    # Windows stdout translates LF to CRLF, so feed it one LF per line break.
                    section = asset.decode("utf-8-sig").replace("\r\n", "\n")
                sys.stdout.write(section)
                return 0
            workflow = entry.documents["workflow.md"]
        else:
            workflow = entry.read_text(encoding="utf-8")
        projects = find_bmad_roots(start, include_workspace=include_workspace) or (project_root,)
        guidance = activation_guidance(skill_dir, projects, roots, args.known_guidance)
        workflow = _conversation(workflow, guidance, entry)
    except (ConfigError, RenderError, OSError, UnicodeError, ValueError) as error:
        sys.stdout.write(f"HALT: {' '.join(str(error).splitlines())}\n")
        return 1
    sys.stdout.write(workflow)
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
