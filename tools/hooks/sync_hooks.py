#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Declarative manifest and non-destructive JSON merger for all 4 agent platform hook configs.

Keeps `.claude/settings.json`, `.agents/hooks.json`, `.codex/hooks.json`, and `.cursor/hooks.json`
in strict parity while preserving any unrelated user settings or non-BMAD hooks.

Usage:
  uv run --no-cache --no-project tools/hooks/sync_hooks.py --write
  uv run --no-cache --no-project tools/hooks/sync_hooks.py --check
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
BMAD_COMMAND_MARKER = "tools/hooks/cli.py"
ANTIGRAVITY_HOOK_KEY = "bmad-repo-hooks"

PLATFORM_FILES: dict[str, Path] = {
    "claude": REPO_ROOT / ".claude" / "settings.json",
    "antigravity": REPO_ROOT / ".agents" / "hooks.json",
    "codex": REPO_ROOT / ".codex" / "hooks.json",
    "cursor": REPO_ROOT / ".cursor" / "hooks.json",
}


def _cmd(harness: str, event: str, *, relative_prefix: str = "") -> str:
    if harness in ("claude", "codex"):
        # Cross-platform repo-root resolver (works from any subdirectory on sh, PowerShell, and cmd.exe;
        # checks CLAUDE_PROJECT_DIR first when set, then walks up from cwd, enforcing Python >=3.11).
        finder = (
            "import os,pathlib,runpy,sys;"
            "bases=([pathlib.Path(os.environ['CLAUDE_PROJECT_DIR'])] if os.environ.get('CLAUDE_PROJECT_DIR') else [])"
            "+[pathlib.Path.cwd(),*pathlib.Path.cwd().parents];"
            f"r=next((p for p in bases if (p/'{BMAD_COMMAND_MARKER}').is_file()),None);"
            f"sys.argv=[str(r/'{BMAD_COMMAND_MARKER}'),*sys.argv[1:]] if r else sys.argv;"
            "r and runpy.run_path(sys.argv[0],run_name='__main__')"
        )
        return (
            f'uv run --no-cache --no-project --python ">=3.11" python -c "{finder}" --harness {harness} --event {event}'
        )
    return f"uv run --no-cache --no-project {relative_prefix}{BMAD_COMMAND_MARKER} --harness {harness} --event {event}"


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
        "PreToolUse": [
            {
                "matcher": "Bash|PowerShell|Edit|Write|MultiEdit|NotebookEdit",
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("claude", "pre_tool_use"),
                        "timeout": 10,
                    }
                ],
            }
        ],
        "PostToolUse": [
            {
                "matcher": "Edit|Write|MultiEdit|NotebookEdit|Bash|PowerShell",
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("claude", "post_tool_use"),
                        "timeout": 10,
                    }
                ],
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
    # Antigravity sets hook process cwd to `.agents/` (the directory containing `hooks.json`).
    return {
        "SessionStart": [
            {
                "type": "command",
                "command": _cmd("antigravity", "session_start", relative_prefix="../"),
                "timeout": 10,
            }
        ],
        "PreToolUse": [
            {
                "matcher": "run_command|edit_file|write_file|write_to_file|replace_file_content|multi_replace_file_content",
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("antigravity", "pre_tool_use", relative_prefix="../"),
                        "timeout": 10,
                    }
                ],
            }
        ],
        "PostToolUse": [
            {
                "matcher": "edit_file|write_file|write_to_file|replace_file_content|multi_replace_file_content",
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("antigravity", "post_tool_use", relative_prefix="../"),
                        "timeout": 10,
                    }
                ],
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
        "PreToolUse": [
            {
                "matcher": "Bash|apply_patch",
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("codex", "pre_tool_use"),
                        "timeout": 10,
                    }
                ],
            }
        ],
        "PostToolUse": [
            {
                "matcher": "Bash|apply_patch",
                "hooks": [
                    {
                        "type": "command",
                        "command": _cmd("codex", "post_tool_use"),
                        "timeout": 10,
                    }
                ],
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


def desired_cursor_hooks() -> dict[str, list[dict[str, Any]]]:
    return {
        "sessionStart": [
            {
                "command": _cmd("cursor", "session_start"),
                "timeout": 10,
            }
        ],
        "beforeShellExecution": [
            {
                "command": _cmd("cursor", "pre_tool_use"),
                "timeout": 10,
            }
        ],
        "preToolUse": [
            {
                "command": _cmd("cursor", "pre_tool_use"),
                "matcher": "Write|Edit|StrReplace|Delete",
                "timeout": 10,
            }
        ],
        "postToolUse": [
            {
                "command": _cmd("cursor", "post_tool_use"),
                "matcher": "Write|Edit|StrReplace|Delete",
                "timeout": 10,
            }
        ],
        "stop": [
            {
                "command": _cmd("cursor", "stop"),
                "loop_limit": 2,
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
    """Keep all non-BMAD entries intact and append/update BMAD-managed entries idempotently."""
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


def merge_platform_config(platform: str, existing: dict[str, Any] | None) -> dict[str, Any]:
    """Non-destructively merge BMAD hook entries into an existing platform config dict."""
    base = copy.deepcopy(existing) if isinstance(existing, dict) else {}

    if platform == "antigravity":
        base[ANTIGRAVITY_HOOK_KEY] = desired_antigravity_entry()
        return base

    if platform == "cursor":
        base.setdefault("version", 1)
        hooks_map = base.get("hooks") if isinstance(base.get("hooks"), dict) else {}
        merged_hooks = copy.deepcopy(hooks_map)
        # Cleanly retire legacy BMAD-managed `afterFileEdit` entries in favor of `postToolUse`.
        if "afterFileEdit" in merged_hooks:
            remaining = _merge_event_list(merged_hooks.get("afterFileEdit"), [])
            if remaining:
                merged_hooks["afterFileEdit"] = remaining
            else:
                merged_hooks.pop("afterFileEdit", None)
        for event_name, entries in desired_cursor_hooks().items():
            merged_hooks[event_name] = _merge_event_list(merged_hooks.get(event_name), entries)
        base["hooks"] = merged_hooks
        return base

    if platform in ("claude", "codex"):
        desired = desired_claude_hooks() if platform == "claude" else desired_codex_hooks()
        hooks_map = base.get("hooks") if isinstance(base.get("hooks"), dict) else {}
        merged_hooks = copy.deepcopy(hooks_map)
        for event_name, entries in desired.items():
            merged_hooks[event_name] = _merge_event_list(merged_hooks.get(event_name), entries)
        base["hooks"] = merged_hooks
        return base

    raise ValueError(f"unsupported platform: {platform}")


def format_json(data: dict[str, Any]) -> str:
    # Matches `.pre-commit-config.yaml` pretty-format-json (--no-sort-keys --no-ensure-ascii).
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _reconfigure_stdio() -> None:
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict")


def main(argv: list[str] | None = None) -> int:
    _reconfigure_stdio()
    parser = argparse.ArgumentParser(description="Generate or verify all 4 agent platform hook shims.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Write/merge all 4 platform hook configs")
    mode.add_argument("--check", action="store_true", help="Verify all 4 platform hook configs match the manifest")
    args = parser.parse_args(argv)

    drifted: list[str] = []
    for platform, path in PLATFORM_FILES.items():
        existing: dict[str, Any] | None = None
        if path.is_file():
            try:
                raw_bytes = path.read_bytes()
                if raw_bytes.startswith(b"\xef\xbb\xbf"):
                    drifted.append(f"{path.relative_to(REPO_ROOT).as_posix()}: contains UTF-8 BOM")
                parsed = json.loads(raw_bytes.decode("utf-8-sig"))
            except (OSError, UnicodeError, ValueError) as exc:
                print(f"error: failed to read {path}: {exc}", file=sys.stderr)
                return 1
            if not isinstance(parsed, dict):
                print(f"error: expected JSON object in {path}, got {type(parsed).__name__}", file=sys.stderr)
                return 1
            existing = parsed

        merged = merge_platform_config(platform, existing)
        expected_text = format_json(merged)

        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected_text, encoding="utf-8", newline="\n")
            print(f"wrote {path.relative_to(REPO_ROOT).as_posix()}")
        else:
            if not path.is_file():
                drifted.append(f"{path.relative_to(REPO_ROOT).as_posix()}: missing")
            else:
                current_text = path.read_text(encoding="utf-8")
                if current_text != expected_text:
                    drifted.append(
                        f"{path.relative_to(REPO_ROOT).as_posix()}: out of sync (run `uv run --no-cache --no-project tools/hooks/sync_hooks.py --write`)"
                    )

    if args.check and drifted:
        for item in drifted:
            print(item, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
