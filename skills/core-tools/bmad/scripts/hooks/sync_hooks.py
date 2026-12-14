#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Static 4-platform lifecycle hook shim generator and non-destructive JSON merger for consumer projects.

Generates static shims targeting `_bmad/scripts/hooks/cli.py` for lifecycle events only
(`SessionStart`, `PreCompact` where supported, and `Stop` — zero tool-call shims) across
Claude Code, Antigravity, Codex, and Cursor so tuning `_bmad/custom/hooks.toml` never
invalidates Codex `trusted_hash` approvals.

Usage:
  uv run _bmad/scripts/hooks/sync_hooks.py --project-root <path> --write
  uv run _bmad/scripts/hooks/sync_hooks.py --project-root <path> --check
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from config import HARNESS_NAMES, load_hooks_config  # noqa: E402

BMAD_COMMAND_MARKER = "_bmad/scripts/hooks/cli.py"
ANTIGRAVITY_HOOK_KEY = "bmad-hooks"

_RETIRED_CLAUDE_CODEX_EVENTS = ("PreToolUse", "PostToolUse")
_RETIRED_CURSOR_EVENTS = ("beforeShellExecution", "preToolUse", "postToolUse", "afterFileEdit")


_HARNESS_ENV_HINTS: tuple[tuple[str, str], ...] = (
    ("ANTIGRAVITY_CLI", "antigravity"),
    ("ANTIGRAVITY_VERSION", "antigravity"),
    ("CLAUDECODE", "claude"),
    ("CLAUDE_CODE_ENTRYPOINT", "claude"),
    ("CLAUDE_PROJECT_DIR", "claude"),
    ("CODEX_HOME", "codex"),
    ("CODEX_SANDBOX", "codex"),
    ("CURSOR_TRACE_ID", "cursor"),
    ("CURSOR_AGENT", "cursor"),
    ("CURSOR_PROJECT_DIR", "cursor"),
    ("CURSOR_VERSION", "cursor"),
)


def platform_files(project_root: Path) -> dict[str, Path]:
    return {
        "claude": project_root / ".claude" / "settings.json",
        "antigravity": project_root / ".agents" / "hooks.json",
        "codex": project_root / ".codex" / "hooks.json",
        "cursor": project_root / ".cursor" / "hooks.json",
    }


def detect_harnesses(project_root: Path, *, env: Mapping[str, str] | None = None) -> list[str]:
    """Detect active harnesses from workspace markers, falling back to the running harness env var.

    Note: `.agents/` alone is NOT an Antigravity marker because `.agents/skills/` is shared across
    Cursor, Codex, Windsurf, Amp, and other harnesses. Antigravity is detected via `.gemini/`,
    `.agent/`, an existing `.agents/hooks.json`, or `ANTIGRAVITY_*` env vars.
    """
    found: list[str] = []
    if (project_root / ".claude").is_dir():
        found.append("claude")
    if (
        (project_root / ".gemini").is_dir()
        or (project_root / ".agent").is_dir()
        or (project_root / ".agents" / "hooks.json").is_file()
    ):
        found.append("antigravity")
    if (project_root / ".codex").is_dir():
        found.append("codex")
    if (project_root / ".cursor").is_dir():
        found.append("cursor")
    if found:
        return found
    environ = os.environ if env is None else env
    for var, harness in _HARNESS_ENV_HINTS:
        if environ.get(var, "").strip():
            return [harness]
    return []


def _cmd(harness: str, event: str, *, relative_prefix: str = "") -> str:
    del relative_prefix
    finder = (
        "import os,pathlib,runpy,shutil,subprocess,sys;"
        "P=pathlib.Path;"
        "b=([P(os.environ['CLAUDE_PROJECT_DIR'])] if os.environ.get('CLAUDE_PROJECT_DIR') else [])"
        "+[P.cwd(),*P.cwd().parents];"
        f"m='{BMAD_COMMAND_MARKER}';"
        "r=next((p for p in b if (p/m).is_file()),None);"
        "git=None if r else shutil.which('git');"
        "wd=next((p for p in b if p.is_dir()),None);"
        "g=(subprocess.run([git,'rev-parse','--path-format=absolute','--git-common-dir'],"
        "cwd=wd,capture_output=True,text=True,encoding='utf-8',errors='replace') if git else None);"
        "c=P(g.stdout.strip()).parent if g and g.returncode==0 and g.stdout.strip() else None;"
        "r=r or (next((p for p in (c,*c.parents) if (p/m).is_file()),None) if c else None);"
        "sys.argv=[str(r/m),*sys.argv[1:]] if r else sys.argv;"
        "r and runpy.run_path(sys.argv[0],run_name='__main__')"
    )
    return (
        f'uv run --no-project --with "pyyaml>=6.0.2,<7" --python ">=3.11" '
        f'python -c "{finder}" --harness {harness} --event {event}'
    )


def desired_claude_hooks() -> dict[str, list[dict[str, Any]]]:
    return {
        "SessionStart": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("claude", "session_start"),
                        "timeout": 10,
                    }
                ]
            }
        ],
        "PreCompact": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("claude", "pre_compact"),
                        "timeout": 10,
                    }
                ]
            }
        ],
        "Stop": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("claude", "stop"),
                        "timeout": 30,
                    }
                ]
            }
        ],
    }


def desired_antigravity_entry() -> dict[str, Any]:
    return {
        "SessionStart": [
            {
                "type": "command",
                "command": _cmd("antigravity", "session_start", relative_prefix="../"),
                "timeout": 10,
            }
        ],
        "Stop": [
            {
                "type": "command",
                "command": _cmd("antigravity", "stop", relative_prefix="../"),
                "timeout": 30,
            }
        ],
    }


def desired_codex_hooks() -> dict[str, list[dict[str, Any]]]:
    return {
        "SessionStart": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("codex", "session_start"),
                        "timeout": 10,
                    }
                ]
            }
        ],
        "Stop": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("codex", "stop"),
                        "timeout": 30,
                    }
                ]
            }
        ],
    }


def desired_cursor_hooks(*, max_loops: int = 2) -> dict[str, list[dict[str, Any]]]:
    return {
        "sessionStart": [
            {
                "command": _cmd("cursor", "session_start"),
                "timeout": 10,
            }
        ],
        "stop": [
            {
                "command": _cmd("cursor", "stop"),
                "loop_limit": max(1, max_loops),
                "timeout": 30,
            }
        ],
    }


def _is_bmad_handler(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    cmd = entry.get("command")
    if isinstance(cmd, str) and BMAD_COMMAND_MARKER in cmd:
        return True
    nested = entry.get("hooks")
    if isinstance(nested, list) and nested and all(_is_bmad_handler(h) for h in nested):
        return True
    return False


def _merge_event_list(existing: Any, managed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    preserved: list[dict[str, Any]] = []
    if isinstance(existing, list):
        for item in existing:
            if _is_bmad_handler(item):
                continue
            if isinstance(item, dict) and isinstance(item.get("hooks"), list):
                cleaned = copy.deepcopy(item)
                cleaned["hooks"] = [h for h in cleaned["hooks"] if not _is_bmad_handler(h)]
                if cleaned["hooks"]:
                    preserved.append(cleaned)
            else:
                preserved.append(copy.deepcopy(item))
    return [*preserved, *copy.deepcopy(managed)]


def _strip_retired_events(merged_hooks: dict[str, Any], retired_events: tuple[str, ...]) -> None:
    for event_name in retired_events:
        if event_name not in merged_hooks:
            continue
        remaining = _merge_event_list(merged_hooks.get(event_name), [])
        if remaining:
            merged_hooks[event_name] = remaining
        else:
            merged_hooks.pop(event_name, None)


def merge_platform_config(
    platform: str,
    existing: dict[str, Any] | None,
    *,
    max_loops: int = 2,
) -> dict[str, Any]:
    base = copy.deepcopy(existing) if isinstance(existing, dict) else {}

    if platform == "antigravity":
        base[ANTIGRAVITY_HOOK_KEY] = desired_antigravity_entry()
        return base

    if platform == "cursor":
        base.setdefault("version", 1)
        hooks_map = base.get("hooks") if isinstance(base.get("hooks"), dict) else {}
        merged_hooks = copy.deepcopy(hooks_map)
        _strip_retired_events(merged_hooks, _RETIRED_CURSOR_EVENTS)
        for event_name, entries in desired_cursor_hooks(max_loops=max_loops).items():
            merged_hooks[event_name] = _merge_event_list(merged_hooks.get(event_name), entries)
        base["hooks"] = merged_hooks
        return base

    if platform in ("claude", "codex"):
        desired = desired_claude_hooks() if platform == "claude" else desired_codex_hooks()
        hooks_map = base.get("hooks") if isinstance(base.get("hooks"), dict) else {}
        merged_hooks = copy.deepcopy(hooks_map)
        _strip_retired_events(merged_hooks, _RETIRED_CLAUDE_CODEX_EVENTS)
        for event_name, entries in desired.items():
            merged_hooks[event_name] = _merge_event_list(merged_hooks.get(event_name), entries)
        base["hooks"] = merged_hooks
        return base

    raise ValueError(f"unsupported platform: {platform}")


def strip_platform_config(platform: str, existing: dict[str, Any]) -> dict[str, Any]:
    """Remove only BMAD-managed hook entries from an existing platform config while preserving user entries."""
    base = copy.deepcopy(existing)

    if platform == "antigravity":
        base.pop(ANTIGRAVITY_HOOK_KEY, None)
        return base

    if platform in ("claude", "codex", "cursor"):
        hooks_map = base.get("hooks")
        if not isinstance(hooks_map, dict):
            return base
        cleaned_hooks = copy.deepcopy(hooks_map)
        for event_name in list(cleaned_hooks.keys()):
            remaining = _merge_event_list(cleaned_hooks.get(event_name), [])
            if remaining:
                cleaned_hooks[event_name] = remaining
            else:
                cleaned_hooks.pop(event_name, None)
        base["hooks"] = cleaned_hooks
        return base

    raise ValueError(f"unsupported platform: {platform}")


def _read_existing_json_object(
    path: Path,
) -> tuple[bool, dict[str, Any] | None, bytes | None]:
    """Read an existing JSON config file, returning `(ok, parsed_object, raw_bytes)`."""
    if not path.is_file():
        return True, None, None
    try:
        raw_bytes = path.read_bytes()
        parsed = json.loads(raw_bytes.decode("utf-8-sig"))
    except (OSError, UnicodeError, ValueError) as exc:
        sys.stderr.write(f"error: failed to read {path}: {exc}\n")
        return False, None, None
    if not isinstance(parsed, dict):
        sys.stderr.write(f"error: expected JSON object in {path}, got {type(parsed).__name__}\n")
        return False, None, None
    return True, parsed, raw_bytes


def _detect_indent(old_bytes: bytes | None) -> int | str:
    """Detect existing JSON indentation (`\\t` or space count), defaulting to 2 spaces."""
    if not old_bytes:
        return 2
    try:
        text = old_bytes.decode("utf-8-sig")
    except UnicodeError:
        return 2
    for line in text.splitlines():
        if not line or line.isspace():
            continue
        if line[0] == "\t":
            return "\t"
        stripped = line.lstrip(" ")
        spaces = len(line) - len(stripped)
        if spaces > 0:
            return spaces
    return 2


def _encode_like(text: str, old_bytes: bytes | None) -> bytes:
    """Encode JSON text preserving existing CRLF/LF, trailing newline, and UTF-8 BOM when present."""
    clean = text.removeprefix("\ufeff").replace("\r\n", "\n")
    if old_bytes is not None and old_bytes and not old_bytes.endswith(b"\n"):
        clean = clean.rstrip("\n")
    data = clean.encode("utf-8")
    crlf = old_bytes.count(b"\r\n") if old_bytes else 0
    if crlf and crlf > old_bytes.count(b"\n") - crlf:
        data = data.replace(b"\n", b"\r\n")
    if old_bytes and old_bytes.startswith(b"\xef\xbb\xbf"):
        data = b"\xef\xbb\xbf" + data
    return data


def format_json(data: dict[str, Any], *, indent: int | str = 2) -> str:
    return json.dumps(data, indent=indent, ensure_ascii=False) + "\n"


def _reconfigure_stdio() -> None:
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict")


def main(argv: list[str] | None = None) -> int:
    _reconfigure_stdio()
    parser = argparse.ArgumentParser(description="Generate or verify static 4-platform BMAD consumer hook shims.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd(), help="Project root holding `_bmad/`")
    parser.add_argument(
        "--harnesses",
        nargs="+",
        choices=list(HARNESS_NAMES),
        help="Override target harnesses instead of reading `_bmad/custom/hooks.toml`",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Write/merge platform hook shims")
    mode.add_argument("--check", action="store_true", help="Verify platform hook shims match manifest")
    args = parser.parse_args(argv)

    project_root = args.project_root.expanduser().resolve()
    # Read team hooks.toml only so personal hooks.user.toml overrides never strip shared shims.
    cfg_result = load_hooks_config(project_root, include_user=False)
    if not cfg_result["ok"]:
        for err in cfg_result["errors"]:
            sys.stderr.write(f"error: invalid hooks config: {err}\n")
        return 1
    cfg = cfg_result["config"]
    max_loops = max(1, int(cfg.get("max_loops", 2) or 2))

    if args.harnesses:
        targets = list(args.harnesses)
        deselected: list[str] = []
    else:
        raw_h = cfg.get("harnesses", "auto")
        targets = detect_harnesses(project_root) if raw_h == "auto" else [h for h in raw_h if h in HARNESS_NAMES]
        deselected = [h for h in HARNESS_NAMES if h not in targets]

    files_map = platform_files(project_root)
    drifted: list[str] = []
    if args.write and not targets:
        sys.stderr.write(
            "no supported harness detected; pass --harnesses <claude|antigravity|codex|cursor> "
            "or set [hooks].harnesses in _bmad/custom/hooks.toml\n"
        )
    for platform in targets:
        path = files_map[platform]
        ok, existing, old_bytes = _read_existing_json_object(path)
        if not ok:
            return 1

        merged = merge_platform_config(platform, existing, max_loops=max_loops)
        rel = path.relative_to(project_root).as_posix()

        if args.write:
            if existing is not None and merged == existing:
                continue
            indent = _detect_indent(old_bytes)
            expected_bytes = _encode_like(format_json(merged, indent=indent), old_bytes)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(expected_bytes)
            sys.stdout.write(f"wrote {rel}\n")
        else:
            if existing is None:
                drifted.append(f"{rel}: missing")
            elif existing != merged:
                drifted.append(f"{rel}: out of sync")

    for platform in deselected:
        path = files_map[platform]
        if not path.is_file():
            continue
        ok, existing, old_bytes = _read_existing_json_object(path)
        if not ok or existing is None:
            return 1
        stripped = strip_platform_config(platform, existing)
        if stripped == existing:
            continue
        rel = path.relative_to(project_root).as_posix()
        if args.write:
            indent = _detect_indent(old_bytes)
            path.write_bytes(_encode_like(format_json(stripped, indent=indent), old_bytes))
            sys.stdout.write(f"cleaned {rel}\n")
        else:
            drifted.append(f"{rel}: contains stale BMAD hooks for deselected harness {platform}")

    if args.check and drifted:
        for item in drifted:
            sys.stderr.write(item + "\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
