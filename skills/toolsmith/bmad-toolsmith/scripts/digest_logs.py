#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""digest_logs: extract structured turns, tools, files touched, and skills invoked from JSONL session logs.

Supports common agent-harness JSONL transcripts:
- Claude Code (`type: "user"|"assistant"`, `message.content` text / `tool_use` blocks, `<command-name>`)
- Codex (`type: "response_item"|"event_msg"`, `payload` messages, `function_call` / `custom_tool_call`)
- OpenAI / generic chat (`role: "user"|"assistant"`, `content`, `tool_calls` / `tool_use`)

Usage:
  digest_logs.py <path> [<path> ...] [--since YYYY-MM-DD] [--max-chars N]

Each <path> may be a `.jsonl` file or a directory searched recursively for `.jsonl` files.
By default (`--max-chars 0`), full user text is preserved. Pass `--max-chars N` (N > 0) to clip
user text to N characters and flag clipped turns with `user_truncated` / `next_user_truncated`.

Output, one JSON object on stdout:
  {"sessions": [{"path", "timestamp", "turns": [{"user", "tools": [{"name", "files"}], "next_user",
                 "user_truncated"?, "next_user_truncated"?}],
                 "skills_invoked": [...], "files_touched": [...]}],
   "unsupported": [{"path", "reason"}]}
Exit 0 when at least one supported session log was digested, 1 when none could be read or parsed, 2 on usage error.
"""

from __future__ import annotations

import argparse
import errno
import json
import os
import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache"}
UNSUPPORTED_LOG_SUFFIXES = {".json", ".md", ".txt", ".log"}
DATE_RE = re.compile(r"(\d{4})[-/](\d{2})[-/](\d{2})")
SKILL_SLASH_RE = re.compile(r"(?:^|(?<=\s))/(bmad|[a-z][a-z0-9]*(?:-[a-z0-9]+)+)(?=$|[\s,;:!?)])")
COMMAND_NAME_RE = re.compile(r"<command-name>\s*/?([a-z][a-z0-9-]*)\s*</command-name>")
COMMAND_ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.DOTALL)
SYNTHETIC_TAG_RE = re.compile(
    r"<(?:system-reminder|local-command-caveat|local-command-stdout|command-name|command-message)>"
    r".*?"
    r"</(?:system-reminder|local-command-caveat|local-command-stdout|command-name|command-message)>",
    re.DOTALL,
)
PATCH_FILE_RE = re.compile(r"^\*\*\* (?:(?:Update|Add|Delete) File|Move to): (.+)$", re.MULTILINE)
FILE_ARG_KEYS = (
    "file_path",
    "path",
    "Path",
    "target_file",
    "TargetFile",
    "AbsolutePath",
    "file",
    "filename",
    "files",
    "paths",
)
SKILL_ARG_KEYS = ("skill", "skill_name", "name")
SKILL_TOOL_NAMES = {"skill", "invoke_skill", "load_skill", "use_skill"}
TOOL_RECORD_TYPES = {"tool_use", "tool_call", "function_call", "custom_tool_call"}


def parse_since(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"invalid --since date {raw!r}; expected YYYY-MM-DD") from exc


def _safe_resolve(path: Path) -> tuple[Path | None, str | None]:
    """Strictly resolve `path`; return (resolved, None) or (None, error_reason)."""
    try:
        return path.resolve(strict=True), None
    except FileNotFoundError:
        if path.is_symlink():
            return None, "broken symlink (target does not exist)"
        return None, "path does not exist"
    except (OSError, RuntimeError) as exc:
        eloop = getattr(errno, "ELOOP", None)
        if (eloop is not None and getattr(exc, "errno", None) == eloop) or isinstance(exc, RuntimeError):
            return None, "cannot resolve path (symlink loop)"
        return None, f"cannot resolve path ({exc})"


def collect_files(inputs: list[Path]) -> tuple[list[Path], list[dict]]:
    files: list[Path] = []
    unsupported: list[dict] = []
    seen: set[Path] = set()
    for raw in inputs:
        path = raw.expanduser()
        is_link = path.is_symlink()
        resolved, err = _safe_resolve(path)
        if resolved is None:
            if not is_link and err == "path does not exist":
                unsupported.append({"path": str(raw), "reason": "path does not exist"})
            else:
                unsupported.append(
                    {"path": path.as_posix(), "reason": err or "cannot resolve path (symlink loop or OS error)"}
                )
            continue
        if resolved.is_file():
            if resolved not in seen:
                seen.add(resolved)
                if path.suffix.lower() == ".jsonl":
                    files.append(path)
                else:
                    unsupported.append(
                        {"path": path.as_posix(), "reason": f"unsupported extension {path.suffix or '(none)'}"}
                    )
        elif resolved.is_dir():
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
                for fname in sorted(filenames):
                    child = Path(dirpath) / fname
                    if child.is_symlink():
                        child_resolved, child_err = _safe_resolve(child)
                        if child_resolved is None:
                            suffix = child.suffix.lower()
                            if (
                                suffix == ".jsonl"
                                or suffix in UNSUPPORTED_LOG_SUFFIXES
                                or "symlink loop" in (child_err or "")
                            ):
                                unsupported.append(
                                    {
                                        "path": child.as_posix(),
                                        "reason": child_err or "cannot resolve path (symlink loop or OS error)",
                                    }
                                )
                            continue
                    else:
                        if not child.is_file():
                            continue
                        child_resolved, child_err = _safe_resolve(child)
                        if child_resolved is None:
                            unsupported.append(
                                {
                                    "path": child.as_posix(),
                                    "reason": child_err or "cannot resolve path (symlink loop or OS error)",
                                }
                            )
                            continue
                    if not child_resolved.is_file():
                        continue
                    if child_resolved in seen:
                        continue
                    seen.add(child_resolved)
                    suffix = child.suffix.lower()
                    if suffix == ".jsonl":
                        files.append(child)
                    elif suffix in UNSUPPORTED_LOG_SUFFIXES:
                        unsupported.append(
                            {"path": child.as_posix(), "reason": f"unsupported extension {child.suffix}"}
                        )
        else:
            unsupported.append({"path": path.as_posix(), "reason": "not a regular file or directory"})
    files.sort(key=lambda p: p.as_posix())
    return files, unsupported


def extract_date(value: object) -> date | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        secs = float(value)
        if secs > 1e11:  # epoch milliseconds
            secs /= 1000.0
        try:
            return datetime.fromtimestamp(secs, tz=UTC).date()
        except (OSError, OverflowError, ValueError):
            return None
    if not isinstance(value, str):
        return None
    match = DATE_RE.search(value)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _timestamp_str(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        secs = float(value)
        if secs > 1e11:
            secs /= 1000.0
        try:
            return datetime.fromtimestamp(secs, tz=UTC).isoformat().replace("+00:00", "Z")
        except (OSError, OverflowError, ValueError):
            return None
    return None


def extract_files_from_args(args: object, raw_args: object = None) -> list[str]:
    found: list[str] = []
    if isinstance(args, dict):
        for key in FILE_ARG_KEYS:
            val = args.get(key)
            if isinstance(val, str) and val.strip():
                found.append(val.strip())
            elif isinstance(val, list):
                found.extend(str(item).strip() for item in val if isinstance(item, str) and item.strip())
    if isinstance(raw_args, str) and "*** " in raw_args:
        for match in PATCH_FILE_RE.finditer(raw_args):
            target = match.group(1).strip()
            if target:
                found.append(target)
    return sorted(dict.fromkeys(found))


def extract_skill_from_tool(name: str, args: object) -> str | None:
    if name.lower() not in SKILL_TOOL_NAMES or not isinstance(args, dict):
        return None
    for key in SKILL_ARG_KEYS:
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip().lstrip("/")
    return None


def parse_tool_args(raw: object) -> object:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}
    return {}


def _pick_raw_args(mapping: dict, primary: str, fallback: str) -> object:
    val = mapping.get(primary)
    return mapping.get(fallback) if val is None else val


def _strip_synthetic_tags(text: str) -> str:
    unwrapped = COMMAND_ARGS_RE.sub(lambda m: m.group(1).strip(), text)
    return SYNTHETIC_TAG_RE.sub("", unwrapped).strip()


def extract_record(obj: dict) -> tuple[str | None, str, list[dict], list[str], str | None, str]:
    """Return (role, text, tools, skills, timestamp, source_kind) for one JSONL record."""
    if obj.get("isMeta") is True or obj.get("isSidechain") is True:
        return None, "", [], [], _timestamp_str(obj.get("timestamp")), "meta"

    ts = _timestamp_str(obj.get("timestamp")) or _timestamp_str(obj.get("created_at")) or _timestamp_str(obj.get("ts"))
    top_type = obj.get("type") if isinstance(obj.get("type"), str) else ""
    payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else None
    source_kind = top_type or "chat"

    # Codex event_msg: user_message carries the human prompt when response_item is absent or paired.
    if top_type == "event_msg" and payload is not None:
        if payload.get("type") == "user_message" and isinstance(payload.get("message"), str):
            raw_text = payload["message"].strip()
            skills = SKILL_SLASH_RE.findall(raw_text) if raw_text else []
            return "user", raw_text, [], skills, ts, "event_msg"
        return None, "", [], [], ts, "event_msg"

    # Unwrap Codex response_item payloads or Claude Code message envelopes.
    container = payload if (top_type == "response_item" and payload is not None) else obj
    msg = container.get("message") if isinstance(container.get("message"), dict) else container

    tools: list[dict] = []
    skills: list[str] = []

    # Standalone tool call item (e.g. Codex response_item with payload.type == "function_call" | "custom_tool_call").
    ctype = container.get("type") if isinstance(container.get("type"), str) else ""
    if ctype in TOOL_RECORD_TYPES:
        tname = str(container.get("name") or "").strip()
        raw_targs = _pick_raw_args(container, "arguments", "input")
        targs = parse_tool_args(raw_targs)
        if tname:
            tools.append({"name": tname, "files": extract_files_from_args(targs, raw_targs)})
            skill = extract_skill_from_tool(tname, targs)
            if skill:
                skills.append(skill)
        return "assistant", "", tools, skills, ts, source_kind

    role = msg.get("role") if isinstance(msg.get("role"), str) else None
    if role is None and top_type in ("user", "assistant"):
        role = top_type

    texts: list[str] = []
    content = msg.get("content")
    if isinstance(content, str):
        skills.extend(COMMAND_NAME_RE.findall(content))
        cleaned = _strip_synthetic_tags(content)
        if cleaned:
            texts.append(cleaned)
    elif isinstance(content, list):
        has_tool_result = any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content)
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype in ("text", "input_text", "output_text") and isinstance(block.get("text"), str):
                raw_block = block["text"]
                skills.extend(COMMAND_NAME_RE.findall(raw_block))
                cleaned = _strip_synthetic_tags(raw_block)
                # Ignore synthetic text blocks attached to Claude Code tool_result turns.
                if cleaned and not (has_tool_result and role == "user"):
                    texts.append(cleaned)
            elif btype in TOOL_RECORD_TYPES:
                tname = str(block.get("name") or "").strip()
                raw_targs = _pick_raw_args(block, "input", "arguments")
                targs = parse_tool_args(raw_targs)
                if tname:
                    tools.append({"name": tname, "files": extract_files_from_args(targs, raw_targs)})
                    skill = extract_skill_from_tool(tname, targs)
                    if skill:
                        skills.append(skill)

    raw_calls = msg.get("tool_calls") or container.get("tool_calls") or []
    if isinstance(raw_calls, list):
        for call in raw_calls:
            if not isinstance(call, dict):
                continue
            fn = call.get("function") if isinstance(call.get("function"), dict) else call
            tname = str(fn.get("name") or "").strip()
            raw_targs = _pick_raw_args(fn, "arguments", "input")
            targs = parse_tool_args(raw_targs)
            if tname:
                tools.append({"name": tname, "files": extract_files_from_args(targs, raw_targs)})
                skill = extract_skill_from_tool(tname, targs)
                if skill:
                    skills.append(skill)

    text = "\n".join(part.strip() for part in texts if part.strip())
    if role == "user" and text:
        skills.extend(SKILL_SLASH_RE.findall(text))
    return role, text, tools, skills, ts, source_kind


def _clip_text(text: str, max_chars: int) -> tuple[str, bool]:
    if max_chars > 0 and len(text) > max_chars:
        return text[:max_chars], True
    return text, False


def digest_file(path: Path, since: date | None, max_chars: int = 0) -> tuple[dict | None, str | None]:
    """Return (session_dict, error_reason). (None, None) means filtered out by --since."""
    recognized = 0
    first_ts: str | None = None
    latest_date: date | None = None
    turns: list[dict] = []
    turn_sources: list[str] = []
    all_files: list[str] = []
    all_skills: list[str] = []

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            for line_no, raw_line in enumerate(handle, 1):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    obj = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    return None, f"invalid JSONL: {exc.msg} at line {line_no}"
                if not isinstance(obj, dict):
                    continue
                role, text, tools, skills, ts, source_kind = extract_record(obj)
                if ts:
                    if first_ts is None:
                        first_ts = ts
                    rec_date = extract_date(ts)
                    if rec_date is not None and (latest_date is None or rec_date > latest_date):
                        latest_date = rec_date
                if role not in ("user", "assistant") and not tools:
                    continue
                recognized += 1
                all_skills.extend(skills)
                for tool in tools:
                    all_files.extend(tool["files"])
                if role == "user" and text:
                    clipped, truncated = _clip_text(text, max_chars)
                    # Codex emits both event_msg(user_message) and response_item(role=user) for the same turn.
                    if (
                        turns
                        and not turns[-1]["tools"]
                        and turns[-1]["user"] == clipped
                        and {turn_sources[-1], source_kind} == {"event_msg", "response_item"}
                    ):
                        continue
                    if turns:
                        turns[-1]["next_user"] = clipped
                        if truncated:
                            turns[-1]["next_user_truncated"] = True
                    turn: dict = {"user": clipped, "tools": [], "next_user": None}
                    if truncated:
                        turn["user_truncated"] = True
                    turns.append(turn)
                    turn_sources.append(source_kind)
                elif tools:
                    if not turns:
                        turns.append({"user": "", "tools": [], "next_user": None})
                        turn_sources.append(source_kind)
                    turns[-1]["tools"].extend(tools)
    except (OSError, UnicodeDecodeError) as exc:
        return None, f"unreadable: {exc}"

    if recognized == 0:
        return None, "no recognized user/assistant turns"

    if since is not None:
        parent_dates = [
            d for m in DATE_RE.finditer(path.parent.as_posix()) if (d := extract_date(m.group(0))) is not None
        ]
        session_date = (
            latest_date
            or extract_date(first_ts)
            or extract_date(path.name)
            or (parent_dates[-1] if parent_dates else None)
        )
        if session_date is None:
            return None, "no timestamp or filename date for --since filter"
        if session_date < since:
            return None, None

    return (
        {
            "path": path.as_posix(),
            "timestamp": first_ts,
            "turns": turns,
            "skills_invoked": sorted(dict.fromkeys(all_skills)),
            "files_touched": sorted(dict.fromkeys(all_files)),
        },
        None,
    )


def digest(inputs: list[Path], since: date | None = None, max_chars: int = 0) -> dict:
    files, unsupported = collect_files(inputs)
    sessions: list[dict] = []
    for path in files:
        session, reason = digest_file(path, since, max_chars=max_chars)
        if reason is not None:
            unsupported.append({"path": path.as_posix(), "reason": reason})
        elif session is not None:
            sessions.append(session)
    return {"sessions": sessions, "unsupported": unsupported}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="+", type=Path, help="JSONL session log files or directories")
    p.add_argument("--since", help="only include sessions on or after YYYY-MM-DD")
    p.add_argument(
        "--max-chars",
        type=int,
        default=0,
        metavar="N",
        help="clip user text to N characters (0 = unlimited, default: 0)",
    )
    args = p.parse_args(argv)
    if args.max_chars < 0:
        p.error("--max-chars must be >= 0")
    try:
        since = parse_since(args.since)
    except ValueError as exc:
        p.error(str(exc))

    result = digest(args.paths, since=since, max_chars=args.max_chars)
    if not result["sessions"]:
        print(json.dumps(result, indent=2))
        print("digest_logs: no supported session logs found", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
