#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""digest_logs: extract structured turns, tools, files touched, and skills invoked from JSONL session logs.

Supports common agent-harness JSONL transcripts:
- Claude Code (`type: "user"|"assistant"`, `message.content` text / `tool_use` blocks)
- OpenAI / Codex / generic chat (`role: "user"|"assistant"`, `content`, `tool_calls` / `tool_use`)

Usage:
  digest_logs.py <path> [<path> ...] [--since YYYY-MM-DD]

Each <path> may be a `.jsonl` file or a directory searched recursively for `.jsonl` files.

Output, one JSON object on stdout:
  {"sessions": [{"path", "timestamp", "turns": [{"user", "tools": [{"name", "files"}], "next_user"}],
                 "skills_invoked": [...], "files_touched": [...]}],
   "unsupported": [{"path", "reason"}]}
Exit 0 when at least one supported session log was digested, 1 when none could be read or parsed, 2 on usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache"}
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
SKILL_SLASH_RE = re.compile(r"(?:^|\s)/([a-z][a-z0-9]*(?:-[a-z0-9]+)+)\b")
FILE_ARG_KEYS = ("file_path", "path", "Path", "target_file", "TargetFile", "file", "filename", "files")
SKILL_ARG_KEYS = ("skill", "skill_name", "name")
SKILL_TOOL_NAMES = {"skill", "invoke_skill", "load_skill", "use_skill"}
MAX_TEXT_CHARS = 800


def parse_since(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"invalid --since date {raw!r}; expected YYYY-MM-DD") from exc


def collect_files(inputs: list[Path]) -> tuple[list[Path], list[dict]]:
    files: list[Path] = []
    unsupported: list[dict] = []
    seen: set[Path] = set()
    for raw in inputs:
        path = raw.expanduser()
        if not path.exists():
            unsupported.append({"path": str(raw), "reason": "path does not exist"})
            continue
        if path.is_file():
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                if path.suffix.lower() == ".jsonl":
                    files.append(path)
                else:
                    unsupported.append(
                        {"path": path.as_posix(), "reason": f"unsupported extension {path.suffix or '(none)'}"}
                    )
        elif path.is_dir():
            for child in sorted(path.rglob("*.jsonl"), key=lambda p: p.as_posix()):
                if any(part in SKIP_DIRS for part in child.relative_to(path).parts):
                    continue
                resolved = child.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    files.append(child)
        else:
            unsupported.append({"path": path.as_posix(), "reason": "not a regular file or directory"})
    return files, unsupported


def extract_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    match = DATE_RE.search(value)
    if not match:
        return None
    try:
        return date.fromisoformat(match.group(1))
    except ValueError:
        return None


def extract_files_from_args(args: object) -> list[str]:
    if not isinstance(args, dict):
        return []
    found: list[str] = []
    for key in FILE_ARG_KEYS:
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            found.append(val.strip())
        elif isinstance(val, list):
            found.extend(str(item).strip() for item in val if isinstance(item, str) and item.strip())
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


def extract_record(obj: dict) -> tuple[str | None, str, list[dict], list[str], str | None]:
    """Return (role, text, tools, skills, timestamp) for one JSONL record."""
    ts = obj.get("timestamp") if isinstance(obj.get("timestamp"), str) else None
    msg = obj.get("message") if isinstance(obj.get("message"), dict) else obj
    role = msg.get("role") if isinstance(msg.get("role"), str) else None
    if role is None and isinstance(obj.get("type"), str) and obj["type"] in ("user", "assistant"):
        role = obj["type"]

    texts: list[str] = []
    tools: list[dict] = []
    skills: list[str] = []

    content = msg.get("content")
    if isinstance(content, str):
        texts.append(content)
    elif isinstance(content, list):
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype in ("text", "input_text", "output_text") and isinstance(block.get("text"), str):
                texts.append(block["text"])
            elif btype in ("tool_use", "tool_call", "function_call"):
                tname = str(block.get("name") or "").strip()
                targs = parse_tool_args(block.get("input", block.get("arguments")))
                if tname:
                    tools.append({"name": tname, "files": extract_files_from_args(targs)})
                    skill = extract_skill_from_tool(tname, targs)
                    if skill:
                        skills.append(skill)

    raw_calls = msg.get("tool_calls") or obj.get("tool_calls") or []
    if isinstance(raw_calls, list):
        for call in raw_calls:
            if not isinstance(call, dict):
                continue
            fn = call.get("function") if isinstance(call.get("function"), dict) else call
            tname = str(fn.get("name") or "").strip()
            targs = parse_tool_args(fn.get("arguments", fn.get("input")))
            if tname:
                tools.append({"name": tname, "files": extract_files_from_args(targs)})
                skill = extract_skill_from_tool(tname, targs)
                if skill:
                    skills.append(skill)

    text = "\n".join(part.strip() for part in texts if part.strip())
    if role == "user" and text:
        skills.extend(SKILL_SLASH_RE.findall(text))
    return role, text, tools, skills, ts


def digest_file(path: Path, since: date | None) -> tuple[dict | None, str | None]:
    """Return (session_dict, error_reason). (None, None) means filtered out by --since."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        return None, f"unreadable: {exc}"

    records = 0
    recognized = 0
    first_ts: str | None = None
    turns: list[dict] = []
    all_files: list[str] = []
    all_skills: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as exc:
            return None, f"invalid JSONL: {exc.msg} at line {records + 1}"
        records += 1
        if not isinstance(obj, dict):
            continue
        role, text, tools, skills, ts = extract_record(obj)
        if ts and first_ts is None:
            first_ts = ts
        if role not in ("user", "assistant") and not tools:
            continue
        recognized += 1
        all_skills.extend(skills)
        for tool in tools:
            all_files.extend(tool["files"])
        if role == "user" and text:
            clipped = text[:MAX_TEXT_CHARS]
            if turns:
                turns[-1]["next_user"] = clipped
            turns.append({"user": clipped, "tools": [], "next_user": None})
        elif tools:
            if not turns:
                turns.append({"user": "", "tools": [], "next_user": None})
            turns[-1]["tools"].extend(tools)

    if recognized == 0:
        return None, "no recognized user/assistant turns"

    if since is not None:
        session_date = extract_date(first_ts) or extract_date(path.name)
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


def digest(inputs: list[Path], since: date | None = None) -> dict:
    files, unsupported = collect_files(inputs)
    sessions: list[dict] = []
    for path in files:
        session, reason = digest_file(path, since)
        if reason is not None:
            unsupported.append({"path": path.as_posix(), "reason": reason})
        elif session is not None:
            sessions.append(session)
    return {"sessions": sessions, "unsupported": unsupported}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="+", type=Path, help="JSONL session log files or directories")
    p.add_argument("--since", help="only include sessions on or after YYYY-MM-DD")
    args = p.parse_args(argv)
    try:
        since = parse_since(args.since)
    except ValueError as exc:
        p.error(str(exc))

    result = digest(args.paths, since=since)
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
