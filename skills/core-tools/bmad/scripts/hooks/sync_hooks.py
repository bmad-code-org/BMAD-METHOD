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
import sys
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


def platform_files(project_root: Path) -> dict[str, Path]:
    return {
        "claude": project_root / ".claude" / "settings.json",
        "antigravity": project_root / ".agents" / "hooks.json",
        "codex": project_root / ".codex" / "hooks.json",
        "cursor": project_root / ".cursor" / "hooks.json",
    }


def detect_harnesses(project_root: Path) -> list[str]:
    markers = (
        ("claude", ".claude"),
        ("antigravity", ".agents"),
        ("codex", ".codex"),
        ("cursor", ".cursor"),
    )
    found = [name for name, folder in markers if (project_root / folder).is_dir()]
    return found if found else list(HARNESS_NAMES)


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
    project_root: Path,
    drifted: list[str],
) -> tuple[bool, dict[str, Any] | None]:
    """Read an existing JSON config file, rejecting malformed or non-object JSON."""
    if not path.is_file():
        return True, None
    try:
        raw_bytes = path.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            drifted.append(f"{path.relative_to(project_root).as_posix()}: contains UTF-8 BOM")
        parsed = json.loads(raw_bytes.decode("utf-8-sig"))
    except (OSError, UnicodeError, ValueError) as exc:
        sys.stderr.write(f"error: failed to read {path}: {exc}\n")
        return False, None
    if not isinstance(parsed, dict):
        sys.stderr.write(f"error: expected JSON object in {path}, got {type(parsed).__name__}\n")
        return False, None
    return True, parsed


def format_json(data: dict[str, Any]) -> str:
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
    cfg_result = load_hooks_config(project_root)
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
    for platform in targets:
        path = files_map[platform]
        ok, existing = _read_existing_json_object(path, project_root, drifted)
        if not ok:
            return 1

        merged = merge_platform_config(platform, existing, max_loops=max_loops)
        expected_text = format_json(merged)

        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected_text, encoding="utf-8", newline="\n")
            sys.stdout.write(f"wrote {path.relative_to(project_root).as_posix()}\n")
        else:
            if not path.is_file():
                drifted.append(f"{path.relative_to(project_root).as_posix()}: missing")
            else:
                current_text = path.read_text(encoding="utf-8-sig")
                if current_text != expected_text:
                    drifted.append(f"{path.relative_to(project_root).as_posix()}: out of sync")

    for platform in deselected:
        path = files_map[platform]
        if not path.is_file():
            continue
        ok, existing = _read_existing_json_object(path, project_root, drifted)
        if not ok or existing is None:
            return 1
        stripped = strip_platform_config(platform, existing)
        if stripped == existing:
            continue
        rel = path.relative_to(project_root).as_posix()
        if args.write:
            path.write_text(format_json(stripped), encoding="utf-8", newline="\n")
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
