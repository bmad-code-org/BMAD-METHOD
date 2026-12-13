#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Cross-platform lifecycle hook I/O adapter for Claude Code, Antigravity, Codex, and Cursor.

Normalizes stdin payloads for `session_start`, `pre_compact`, and `stop` into a canonical
HookEvent and formats HookDecision outputs into each harness's strict wire schema.
Stdlib-only and 100% module-agnostic.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HARNESSES = frozenset({"claude", "antigravity", "codex", "cursor"})
EVENTS = frozenset({"session_start", "pre_compact", "stop"})

_WAITING_SUBAGENT_REASONS = frozenset(
    {"WAITING_FOR_SUBAGENT", "WAITING_FOR_BACKGROUND_TASKS", "SUBAGENT_PENDING", "YIELDING"}
)


@dataclass(frozen=True)
class HookEvent:
    harness: str
    event: str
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
    plain_stdout: str = ""
    check_id: str = ""


_CURSOR_EVENT_KEYS: dict[str, tuple[str, ...]] = {
    "session_start": ("sessionStart",),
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
    cursor_marker: str | None = "hooks/cli.py",
) -> bool:
    """Short-circuit `--harness claude` when Cursor auto-loads `.claude/settings.json` beside `.cursor/hooks.json`."""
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


def _extract_str(mapping: dict[str, Any], *keys: str) -> str:
    for key in keys:
        val = mapping.get(key)
        if isinstance(val, str) and val:
            return val
    return ""


def parse_event(harness: str, event: str, payload: dict[str, Any]) -> HookEvent:
    """Normalize harness-specific stdin JSON into a canonical HookEvent."""
    if harness not in HARNESSES:
        raise ValueError(f"unsupported harness: {harness}")
    if event not in EVENTS:
        raise ValueError(f"unsupported event: {event}")

    env_subagent_active = os.environ.get("BMAD_SUBAGENT_ACTIVE", "").strip().lower() in {"1", "true", "yes"}

    if harness == "antigravity":
        workspace_paths = payload.get("workspacePaths")
        cwd = _extract_str(payload, "cwd")
        if not cwd and isinstance(workspace_paths, list) and workspace_paths and isinstance(workspace_paths[0], str):
            cwd = workspace_paths[0]
        session_id = _extract_str(payload, "conversationId")
        stop_active = bool(payload.get("continuationActive", False))
        termination_reason = str(payload.get("terminationReason") or "")
        is_subagent = bool(payload.get("parentConversationId") or payload.get("subagent"))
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
    """Translate a canonical HookDecision into `(exit_code, stdout, stderr)` for the target harness."""
    if harness == "antigravity":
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
        return 0, "{}\n", ""

    if harness == "claude":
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
        if event == "pre_compact":
            text = decision.plain_stdout or decision.additional_context
            if decision.action == "advise" and text:
                return 0, text.rstrip("\n") + "\n", ""
            return 0, "", ""
        if event == "stop":
            if decision.action == "block":
                out: dict[str, Any] = {"decision": "block", "reason": decision.reason}
                if decision.system_message:
                    out["systemMessage"] = decision.system_message
                return 0, _dump(out), ""
            if decision.action == "advise" and decision.system_message:
                return 0, _dump({"systemMessage": decision.system_message}), ""
            return 0, "", ""

    if harness == "codex":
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
        if event == "pre_compact":
            return 0, "", ""
        if event == "stop":
            if decision.action == "block":
                return 0, _dump({"decision": "block", "reason": decision.reason}), ""
            if decision.action == "advise" and decision.system_message:
                return 0, _dump({"systemMessage": decision.system_message}), ""
            return 0, "", ""

    if harness == "cursor":
        if event == "session_start":
            msg = decision.additional_context or decision.system_message
            if decision.action == "advise" and msg:
                return 0, _dump({"additional_context": msg}), ""
            return 0, "{}\n", ""
        if event == "pre_compact":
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
