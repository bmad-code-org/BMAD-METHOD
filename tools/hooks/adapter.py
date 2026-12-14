"""Repo-agnostic harness adapter normalizing hook I/O across Claude Code, Antigravity, Codex, and Cursor.

Kept strictly free of repository-specific rules so this dialect layer can later be
promoted verbatim into `_bmad/scripts/` for consumer BMAD skills.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HARNESSES = frozenset({"claude", "antigravity", "codex", "cursor"})
EVENTS = frozenset({"session_start", "pre_tool_use", "post_tool_use", "stop"})

_SHELL_TOOLS = frozenset({"bash", "powershell", "run_command", "shell", "shell_command"})
_EDIT_TOOLS = frozenset(
    {
        "edit",
        "write",
        "multiedit",
        "notebookedit",
        "edit_file",
        "write_file",
        "write_to_file",
        "replace_file_content",
        "multi_replace_file_content",
        "strreplace",
        "delete",
        "apply_patch",
    }
)

_PATCH_HEADER_RE = re.compile(r"^\*\*\* (?:(?:Update|Add|Delete) File|Move to): (.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class HookEvent:
    harness: str
    event: str
    tool_name: str = ""
    canonical_tool: str = ""
    command: str = ""
    file_paths: tuple[str, ...] = ()
    cwd: str = ""
    session_id: str = ""
    stop_hook_active: bool = False
    loop_count: int = 0
    termination_reason: str = ""
    is_subagent: bool = False
    has_active_subagents: bool = False
    permission_mode: str = ""
    source: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class HookDecision:
    action: str = "allow"  # "allow" | "block" | "advise"
    reason: str = ""
    additional_context: str = ""
    system_message: str = ""
    check_id: str = ""


_WAITING_SUBAGENT_REASONS = frozenset(
    {"WAITING_FOR_SUBAGENT", "WAITING_FOR_BACKGROUND_TASKS", "SUBAGENT_PENDING", "YIELDING"}
)


_CURSOR_EVENT_KEYS: dict[str, tuple[str, ...]] = {
    "session_start": ("sessionStart",),
    "pre_tool_use": ("beforeShellExecution", "preToolUse"),
    "post_tool_use": ("postToolUse", "afterFileEdit"),
    "stop": ("stop",),
    "pre_compact": (),
}


def _cursor_entries_have_marker(entries: Any, marker: str | None) -> bool:
    if not isinstance(entries, list) or not entries:
        return False
    if not marker:
        return True
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        cmd = entry.get("command")
        if isinstance(cmd, str) and marker in cmd:
            return True
        nested = entry.get("hooks")
        if _cursor_entries_have_marker(nested, marker):
            return True
    return False


def should_dedup_cursor_claude(
    harness: str,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
    *,
    event: str | None = None,
    cursor_marker: str | None = "tools/hooks/cli.py",
) -> bool:
    """Return True when Cursor double-fires a `--harness claude` shim alongside `.cursor/hooks.json`."""
    if harness != "claude":
        return False
    environ = os.environ if env is None else env
    if not (environ.get("CURSOR_PROJECT_DIR", "").strip() or environ.get("CURSOR_VERSION", "").strip()):
        return False
    if event is not None and not _CURSOR_EVENT_KEYS.get(event, ()):
        return False
    if repo_root is None:
        return True
    cursor_cfg = repo_root / ".cursor" / "hooks.json"
    if not cursor_cfg.is_file():
        return False
    try:
        data = json.loads(cursor_cfg.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    hooks_map = data.get("hooks")
    if not isinstance(hooks_map, dict):
        return False
    keys_to_check = _CURSOR_EVENT_KEYS.get(event, ()) if event is not None else tuple(hooks_map.keys())
    return any(_cursor_entries_have_marker(hooks_map.get(key), cursor_marker) for key in keys_to_check)


def _has_active_collection(payload: dict[str, Any], *keys: str) -> bool:
    for key in keys:
        val = payload.get(key)
        if isinstance(val, bool):
            if val:
                return True
        elif isinstance(val, int):
            if val > 0:
                return True
        elif isinstance(val, (list, dict, tuple, set)) and len(val) > 0:
            return True
    return False


def _safe_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def extract_apply_patch_paths(patch_text: str) -> list[str]:
    """Extract only target/destination paths from apply_patch headers, ignoring hunk bodies."""
    if not patch_text:
        return []
    paths: list[str] = []
    for match in _PATCH_HEADER_RE.finditer(patch_text):
        path = match.group(1).strip()
        if path and path not in paths:
            paths.append(path)
    return paths


def _canonical_tool(tool_name: str, harness: str, event: str, payload: dict[str, Any]) -> str:
    lower = tool_name.lower()
    if lower in _SHELL_TOOLS:
        return "shell"
    if lower in _EDIT_TOOLS:
        return "edit"
    if harness == "cursor":
        hook_name = str(payload.get("hook_event_name") or "")
        if hook_name == "beforeShellExecution" or (event == "pre_tool_use" and "command" in payload):
            return "shell"
        if hook_name in ("afterFileEdit", "postToolUse"):
            return "edit"
    return lower


def _extract_str(mapping: dict[str, Any], *keys: str) -> str:
    for key in keys:
        val = mapping.get(key)
        if isinstance(val, str) and val:
            return val
    return ""


def _extract_file_paths(tool_name: str, tool_input: dict[str, Any], payload: dict[str, Any]) -> list[str]:
    paths: list[str] = []

    def _add(val: Any) -> None:
        if isinstance(val, str) and val.strip():
            cleaned = val.strip()
            if cleaned not in paths:
                paths.append(cleaned)

    if tool_name.lower() == "apply_patch":
        patch_text = _extract_str(tool_input, "input", "patch", "raw_input", "command")
        if not patch_text and isinstance(payload.get("tool_input"), str):
            patch_text = payload["tool_input"]
        for path in extract_apply_patch_paths(patch_text):
            _add(path)
        for key in ("file_path", "path"):
            _add(tool_input.get(key))
        return paths

    for source in (tool_input, payload):
        for key in ("file_path", "FilePath", "Path", "path", "TargetFile", "notebook_path", "target_file"):
            _add(source.get(key))
        files = source.get("files")
        if isinstance(files, list):
            for entry in files:
                if isinstance(entry, str):
                    _add(entry)
                elif isinstance(entry, dict):
                    _add(entry.get("file_path") or entry.get("path") or entry.get("Path"))
    return paths


def parse_event(harness: str, event: str, payload: dict[str, Any]) -> HookEvent:
    """Normalize harness-specific stdin JSON into a canonical HookEvent."""
    if harness not in HARNESSES:
        raise ValueError(f"unsupported harness: {harness}")
    if event not in EVENTS:
        raise ValueError(f"unsupported event: {event}")

    if harness == "antigravity":
        tool_call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
        tool_name = str(tool_call.get("name") or "")
        tool_args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}
        command = _extract_str(tool_args, "CommandLine", "command")
        file_paths = _extract_file_paths(tool_name, tool_args, payload)
        workspace_paths = payload.get("workspacePaths")
        # Prefer per-command Cwd when run_command targets another worktree/directory.
        cwd = _extract_str(tool_args, "Cwd", "cwd") or _extract_str(payload, "cwd")
        if not cwd and isinstance(workspace_paths, list) and workspace_paths and isinstance(workspace_paths[0], str):
            cwd = workspace_paths[0]
        session_id = _extract_str(payload, "conversationId")
        stop_active = bool(payload.get("continuationActive", False))
        termination_reason = str(payload.get("terminationReason") or "")
        is_subagent = bool(payload.get("parentConversationId") or payload.get("subagent"))
        env_subagent_active = os.environ.get("BMAD_SUBAGENT_ACTIVE", "").strip().lower() in {"1", "true", "yes"}
        has_active_subagents = (
            payload.get("fullyIdle") is False
            or _has_active_collection(
                payload, "activeSubagents", "pendingSubagents", "runningSubagents", "backgroundTasks"
            )
            or bool(payload.get("hasActiveSubagents"))
            or termination_reason.upper() in _WAITING_SUBAGENT_REASONS
            or env_subagent_active
        )
        return HookEvent(
            harness=harness,
            event=event,
            tool_name=tool_name,
            canonical_tool=_canonical_tool(tool_name, harness, event, payload),
            command=command,
            file_paths=tuple(file_paths),
            cwd=cwd,
            session_id=session_id,
            stop_hook_active=stop_active,
            loop_count=max(0, _safe_int(payload.get("loopCount", 0))),
            termination_reason=termination_reason,
            is_subagent=is_subagent,
            has_active_subagents=has_active_subagents,
            permission_mode=str(payload.get("permissionMode") or ""),
            source=str(payload.get("source") or ""),
            raw=payload,
        )

    tool_name = str(payload.get("tool_name") or "")
    raw_tool_input = payload.get("tool_input")
    tool_input = raw_tool_input if isinstance(raw_tool_input, dict) else {}
    canonical = _canonical_tool(tool_name, harness, event, payload)
    # Only populate `command` for shell tools so apply_patch payloads carrying a `command` key are never parsed as shell.
    command = (
        (_extract_str(tool_input, "command", "cmd") or _extract_str(payload, "command")) if canonical == "shell" else ""
    )
    file_paths = _extract_file_paths(tool_name, tool_input, payload)

    cwd = _extract_str(payload, "cwd", "workspace_cwd")
    if not cwd:
        roots = payload.get("workspace_roots")
        if isinstance(roots, list) and roots and isinstance(roots[0], str):
            cwd = roots[0]

    session_id = _extract_str(payload, "session_id", "conversation_id", "generation_id")
    loop_count = max(0, _safe_int(payload.get("loop_count", 0)))
    stop_active = bool(payload.get("stop_hook_active", False)) or loop_count > 0
    termination_reason = str(payload.get("status") or "")
    is_subagent = bool(
        payload.get("agent_id")
        or payload.get("subagent_id")
        or str(payload.get("hook_event_name") or "").lower() in ("subagentstop", "subagent_stop")
    )
    env_subagent_active = os.environ.get("BMAD_SUBAGENT_ACTIVE", "").strip().lower() in {"1", "true", "yes"}
    has_active_subagents = (
        payload.get("fully_idle") is False
        or _has_active_collection(
            payload, "background_tasks", "active_subagents", "pending_subagents", "running_subagents"
        )
        or bool(payload.get("has_active_subagents"))
        or env_subagent_active
    )

    return HookEvent(
        harness=harness,
        event=event,
        tool_name=tool_name,
        canonical_tool=canonical,
        command=command,
        file_paths=tuple(file_paths),
        cwd=cwd,
        session_id=session_id,
        stop_hook_active=stop_active,
        loop_count=loop_count,
        termination_reason=termination_reason,
        is_subagent=is_subagent,
        has_active_subagents=has_active_subagents,
        permission_mode=str(payload.get("permission_mode") or ""),
        source=str(payload.get("source") or ""),
        raw=payload,
    )


def _dump(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False) + "\n"


def format_response(harness: str, event: str, decision: HookDecision) -> tuple[int, str, str]:
    """Translate a canonical HookDecision into (exit_code, stdout, stderr) for the target harness."""
    if harness == "antigravity":
        if event == "pre_tool_use":
            if decision.action == "block":
                return 0, _dump({"decision": "deny", "reason": decision.reason}), ""
            return 0, _dump({"decision": "allow"}), ""
        if event == "post_tool_use":
            # Never emit overwriteResult for advisories; it replaces the tool output in Antigravity.
            return 0, "{}\n", ""
        if event == "session_start":
            msg = decision.additional_context or decision.system_message
            if decision.action == "advise" and msg:
                return 0, _dump({"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}), ""
            return 0, "{}\n", ""
        if event == "stop":
            if decision.action == "block":
                return 0, _dump({"decision": "continue", "reason": decision.reason}), ""
            msg = decision.system_message or decision.additional_context
            if decision.action == "advise" and msg:
                # Antigravity Stop protojson schema allows only `decision` and `reason`;
                # any decision other than "continue" allows stop without forcing a loop.
                return 0, _dump({"decision": "allow", "reason": msg}), ""
            return 0, "{}\n", ""

    if harness == "claude":
        if event == "pre_tool_use":
            if decision.action == "block":
                return 2, "", decision.reason + "\n"
            return 0, "", ""
        if event == "post_tool_use":
            if decision.action == "advise" and decision.additional_context:
                return (
                    0,
                    _dump(
                        {
                            "hookSpecificOutput": {
                                "hookEventName": "PostToolUse",
                                "additionalContext": decision.additional_context,
                            }
                        }
                    ),
                    "",
                )
            return 0, "", ""
        if event == "session_start":
            msg = decision.additional_context or decision.system_message
            if decision.action == "advise" and msg:
                return (
                    0,
                    _dump(
                        {
                            "hookSpecificOutput": {
                                "hookEventName": "SessionStart",
                                "additionalContext": msg,
                            }
                        }
                    ),
                    "",
                )
            return 0, "", ""
        if event == "stop":
            if decision.action == "block":
                out: dict[str, Any] = {"decision": "block", "reason": decision.reason}
                if decision.system_message:
                    out["systemMessage"] = decision.system_message
                return 0, _dump(out), ""
            if decision.action == "advise" and decision.system_message:
                # systemMessage displays advisory without forcing a Stop continuation loop.
                return 0, _dump({"systemMessage": decision.system_message}), ""
            return 0, "", ""

    if harness == "codex":
        if event == "pre_tool_use":
            if decision.action == "block":
                return 2, "", decision.reason + "\n"
            return 0, "", ""
        if event == "post_tool_use":
            if decision.action == "advise" and decision.additional_context:
                return (
                    0,
                    _dump(
                        {
                            "hookSpecificOutput": {
                                "hookEventName": "PostToolUse",
                                "additionalContext": decision.additional_context,
                            }
                        }
                    ),
                    "",
                )
            return 0, "", ""
        if event == "session_start":
            msg = decision.additional_context or decision.system_message
            if decision.action == "advise" and msg:
                return (
                    0,
                    _dump(
                        {
                            "hookSpecificOutput": {
                                "hookEventName": "SessionStart",
                                "additionalContext": msg,
                            }
                        }
                    ),
                    "",
                )
            return 0, "", ""
        if event == "stop":
            if decision.action == "block":
                return 2, "", decision.reason + "\n"
            if decision.action == "advise" and decision.system_message:
                return 0, _dump({"systemMessage": decision.system_message}), ""
            return 0, "", ""

    if harness == "cursor":
        if event == "pre_tool_use":
            if decision.action == "block":
                return (
                    0,
                    _dump(
                        {
                            "permission": "deny",
                            "user_message": decision.reason,
                            "agent_message": decision.reason,
                        }
                    ),
                    "",
                )
            return 0, _dump({"permission": "allow"}), ""
        if event == "post_tool_use":
            if decision.action == "advise" and decision.additional_context:
                return 0, _dump({"additional_context": decision.additional_context}), ""
            return 0, "{}\n", ""
        if event == "session_start":
            msg = decision.additional_context or decision.system_message
            if decision.action == "advise" and msg:
                return 0, _dump({"additional_context": msg}), ""
            return 0, "{}\n", ""
        if event == "stop":
            if decision.action == "block":
                return 0, _dump({"followup_message": decision.reason}), ""
            msg = decision.system_message or decision.additional_context
            if decision.action == "advise" and msg:
                # Surface advisory without `followup_message` so Cursor does not force a continuation loop.
                return 0, _dump({"user_message": msg}), ""
            return 0, "{}\n", ""

    return 0, "", ""
