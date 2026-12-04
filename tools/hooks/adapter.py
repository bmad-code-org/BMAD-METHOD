"""Repo-agnostic harness adapter normalizing hook I/O across Claude Code, Antigravity, Codex, and Cursor.

Kept strictly free of repository-specific rules so this dialect layer can later be
promoted verbatim into `_bmad/scripts/` for consumer BMAD skills.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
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
    termination_reason: str = ""
    is_subagent: bool = False
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class HookDecision:
    action: str = "allow"  # "allow" | "block" | "advise"
    reason: str = ""
    additional_context: str = ""
    system_message: str = ""
    check_id: str = ""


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
        if hook_name == "afterFileEdit":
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
            termination_reason=termination_reason,
            is_subagent=is_subagent,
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
    stop_active = bool(payload.get("stop_hook_active", False))
    termination_reason = str(payload.get("status") or "")
    is_subagent = bool(
        payload.get("agent_id")
        or payload.get("subagent_id")
        or str(payload.get("hook_event_name") or "").lower() in ("subagentstop", "subagent_stop")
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
        termination_reason=termination_reason,
        is_subagent=is_subagent,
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
            return 0, "", ""
        if event == "session_start":
            msg = decision.additional_context or decision.system_message
            if decision.action == "advise" and msg:
                return 0, _dump({"systemMessage": msg}), ""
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
            return 0, "{}\n", ""
        if event == "session_start":
            msg = decision.additional_context or decision.system_message
            if decision.action == "advise" and msg:
                return 0, _dump({"additional_context": msg}), ""
            return 0, "{}\n", ""
        if event == "stop":
            if decision.action == "block":
                return 0, _dump({"followup_message": decision.reason}), ""
            return 0, "{}\n", ""

    return 0, "", ""
