#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""ideas — the append-only log of a brainstorming session, `ideas.md` in the session's folder.

The log is the session: every idea, question, decision and bit of direction, one line each, in the
order it happened. Every output is built from it and a resume reloads it. Entries are only ever
added at the end; nothing is edited, reordered or removed.

    ---
    topic: Onboarding flow for a budgeting app
    goal: lift week-1 retention
    mode: facilitator
    created: 2026-06-07T14:22
    ---

    - (technique) started SCAMPER
    - (idea by user) skip the signup wall: let people try with sample data first
    - (question) is open-banking consent too heavy for step one?

Commands, each printing one line of JSON (`--project-root DIR`, the project with BMad set up, goes before the command):
  start    --folder DIR (--topic T [--goal G] [--mode M] | --input PATH|-)   create DIR/ideas.md (exit 2 if it exists)
  add      --folder DIR (--text STR ... [--type T] [--by W] | --input PATH|-) add entries at the end
  set      --folder DIR (--key K --value V | --input PATH|-)                  set frontmatter fields: `status`, `mode`
  finalize --folder DIR --input PATH|-                                        add TOC + Final Summary above the log and set status: complete
  open     --root DIR [--root DIR ...] [--glob PATTERN]                       list sessions not yet `status: complete`

`--input` reads a UTF-8 JSON payload from a file path or `-` (stdin) so literal `$amounts`, `$0`,
quotes, and backticks bypass shell variable expansion:
  start:    {"topic": "...", "goal": "...", "mode": "..."}
  add:      {"type": "idea", "by": "user", "text": "..."} or {"type": "...", "texts": [...]} or a JSON array of objects
  set:      {"key": "status", "value": "complete"} or {"fields": {"mode": "partner", "status": "open"}}
  finalize: {"summary": "...", "chosen": [...], "secondary": [...], "constraints": [...], "open_questions": [...]}

`--type` says what kind of entry it is (idea, insight, question, decision, direction, technique) and
`--by` who it came from (user, coach); both render as one tag, `(idea by user)`.

A session written before the log had this name keeps it in `.memlog.md`. `start`, `add` and `set` rename
that file to `ideas.md` the first time they touch its folder, and stop with an error when they cannot;
`open` lists it where it is.

Exit codes: 0 done, 2 usage error or a missing or unreadable log.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402

NAME = "ideas.md"
OLD_NAME = ".memlog.md"
KEY_RE = re.compile(r"^[A-Za-z_][\w-]*$")
STAMP = "%Y-%m-%dT%H:%M"


class LogError(Exception):
    pass


def log_path(folder: Path) -> Path:
    """DIR/ideas.md, taking over a `.memlog.md` left by an earlier version."""
    path, old = folder / NAME, folder / OLD_NAME
    if path.exists() or not old.is_file():
        return path
    try:
        os.replace(old, path)
    except OSError as error:
        if not path.exists():  # another writer may have renamed it first
            raise LogError(f"cannot rename {old} to {NAME}: {error.strerror or error}") from error
    return path


def read(path: Path) -> tuple[dict[str, str], str]:
    """Frontmatter fields in file order, and the body."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise LogError(f"no {NAME} in {path.parent}; run start first") from None
    except (OSError, UnicodeDecodeError) as error:
        raise LogError(f"cannot read {path}: {error}") from error
    try:
        front, body = frontmatter.split(text)
    except ValueError:
        raise LogError(f"{path} has no frontmatter") from None
    try:
        fields = frontmatter.load(front)
    except ValueError:
        raise LogError(f"{path} has frontmatter that is not YAML fields") from None
    return fields, "\n".join(body.splitlines()).strip("\n")


def write(path: Path, fields: dict[str, str], body: str) -> None:
    """Whole-file write through a temp file, so a crash never leaves half a log."""
    one_line = {key: " ".join(value.split()) for key, value in fields.items()}
    block = frontmatter.dump(one_line)
    tmp = path.with_name(f".{path.name}.{os.urandom(6).hex()}.tmp")
    try:
        tmp.write_text(f"{block}\n{body}\n" if body else block, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


SESSION_LOG_HEADING = "## Session Log"


def extract_log_entries(body: str) -> list[str]:
    """Return chronological `- ` session log entries, ignoring generated TOC/summary sections."""
    lines = body.splitlines()
    for idx, line in enumerate(lines):
        if line.strip() == SESSION_LOG_HEADING:
            lines = lines[idx + 1 :]
            break
    return [line for line in lines if line.startswith("- ")]


def count(body: str) -> int:
    return len(extract_log_entries(body))


def _slugify(heading: str) -> str:
    slug = re.sub(r"[^a-z0-9\s-]", "", heading.lower())
    return re.sub(r"\s+", "-", slug.strip())


def _optional_str_list(payload: dict, field: str) -> list[str]:
    raw = payload.get(field)
    if raw is None:
        return []
    if isinstance(raw, str):
        clean = " ".join(raw.split())
        return [clean] if clean else []
    if not isinstance(raw, list):
        raise LogError(f"{field} must be a JSON array of strings")
    items: list[str] = []
    for entry in raw:
        clean = " ".join(require_str(entry, f"{field}[]").split())
        if clean:
            items.append(clean)
    return items


def _build_finalized_body(
    fields: dict[str, str],
    log_entries: list[str],
    summary: str,
    chosen: list[str],
    secondary: list[str],
    constraints: list[str],
    open_questions: list[str],
) -> tuple[str, list[dict]]:
    """Build a lean finalized body with a deterministic line-numbered TOC above the preserved log."""
    one_line = {key: " ".join(value.split()) for key, value in fields.items()}
    fm_block = frontmatter.dump(one_line)
    # `write()` joins `fm_block + "\n" + body + "\n"`; fm_block ends with "\n".
    body_start_line = len(fm_block.splitlines()) + 2

    summary_lines = ["## Final Summary", "", summary]
    if chosen:
        summary_lines.extend(["", "**Chosen direction:**", *[f"- {item}" for item in chosen]])
    if secondary:
        summary_lines.extend(["", "**Secondary & pairing threads:**", *[f"- {item}" for item in secondary]])

    sections: list[tuple[str, list[str]]] = [("Final Summary", summary_lines)]
    if constraints:
        sections.append(
            ("Constraints & Vetoes", ["## Constraints & Vetoes", "", *[f"- {item}" for item in constraints]])
        )
    if open_questions:
        sections.append(("Open Questions", ["## Open Questions", "", *[f"- {item}" for item in open_questions]]))
    log_lines = [SESSION_LOG_HEADING, "", *log_entries] if log_entries else [SESSION_LOG_HEADING]
    sections.append(("Session Log", log_lines))

    tech_re = re.compile(r"^- \(technique(?: by [^)]+)?\) (?:started )?(.+)$")

    def render_toc(section_meta: list[dict], tech_meta: list[tuple[str, int]]) -> list[str]:
        lines = ["## Contents", ""]
        for item in section_meta:
            lines.append(
                f"- [{item['title']}](#{_slugify(item['title'])}) (lines {item['start_line']}-{item['end_line']})"
            )
            if item["title"] == "Session Log" and tech_meta:
                for label, line_no in tech_meta:
                    lines.append(f"  - Technique: {label} (line {line_no})")
        return lines

    # Fixed-point pass (converges in 2 iterations) so TOC line numbers match the final file exactly.
    toc_lines = ["## Contents", "", *["- placeholder" for _ in sections]]
    section_meta: list[dict] = []
    for _ in range(4):
        cursor = body_start_line + len(toc_lines) + 1  # +1 blank line after Contents
        next_meta: list[dict] = []
        tech_meta: list[tuple[str, int]] = []
        for title, sec_lines in sections:
            start = cursor
            end = start + len(sec_lines) - 1
            next_meta.append({"title": title, "start_line": start, "end_line": end})
            if title == "Session Log":
                for offset, line in enumerate(sec_lines):
                    match = tech_re.match(line)
                    if match:
                        tech_meta.append((match.group(1).strip(), start + offset))
            cursor = end + 2  # +1 blank line between sections
        new_toc = render_toc(next_meta, tech_meta)
        section_meta = next_meta
        if new_toc == toc_lines:
            break
        toc_lines = new_toc

    blocks = ["\n".join(toc_lines), *("\n".join(sec_lines) for _, sec_lines in sections)]
    return "\n\n".join(blocks), section_meta


def cmd_finalize(args) -> int:
    payload = read_json_input(args.input)
    if not isinstance(payload, dict):
        raise LogError("finalize --input must be a JSON object")
    summary = " ".join(require_str(payload.get("summary", ""), "summary").split())
    if not summary:
        raise LogError("finalize requires a non-empty summary string")
    chosen = _optional_str_list(payload, "chosen")
    secondary = _optional_str_list(payload, "secondary")
    constraints = _optional_str_list(payload, "constraints")
    open_questions = _optional_str_list(payload, "open_questions")

    path = log_path(Path(args.folder))
    fields, body = read(path)
    fields.pop("updated", None)
    fields["status"] = "complete"
    log_entries = extract_log_entries(body)
    final_body, section_meta = _build_finalized_body(
        fields, log_entries, summary, chosen, secondary, constraints, open_questions
    )
    write(path, fields, final_body)
    return done(path, final_body, status="complete", sections=section_meta)


def done(path: Path, body: str, **extra) -> int:
    print(json.dumps({"ok": True, "ideas": path.as_posix(), "entries": count(body), **extra}, ensure_ascii=False))
    return 0


def read_json_input(source: str):
    """Read a UTF-8 JSON payload from stdin (`-`) or a file path."""
    try:
        raw = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise LogError(f"cannot read --input {source!r}: {error}") from error
    try:
        return json.loads(raw)
    except ValueError as error:
        raise LogError(f"invalid JSON in --input {source!r}: {error}") from error


def require_str(value, field: str) -> str:
    if not isinstance(value, str):
        raise LogError(f"{field} must be a string")
    return value


def cmd_start(args) -> int:
    topic, goal, mode = args.topic, args.goal, args.mode
    if args.input is not None:
        payload = read_json_input(args.input)
        if not isinstance(payload, dict):
            raise LogError("start --input must be a JSON object")
        if topic is None and "topic" in payload and payload["topic"] is not None:
            topic = require_str(payload["topic"], "topic")
        if not goal and "goal" in payload and payload["goal"] is not None:
            goal = require_str(payload["goal"], "goal")
        if not mode and "mode" in payload and payload["mode"] is not None:
            mode = require_str(payload["mode"], "mode")
    if not topic or not topic.strip():
        raise LogError("start requires --topic or a non-empty JSON topic field")
    folder = Path(args.folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = log_path(folder)
    if path.exists():
        raise LogError(f"{path} already exists; use add and set, or resume the session")
    fields = {"topic": topic, "goal": goal, "mode": mode, "created": datetime.now().strftime(STAMP)}
    write(path, {k: v for k, v in fields.items() if v}, "")
    return done(path, "")


def _format_entry(text: str, kind: str | None, by: str | None) -> str:
    clean = " ".join(text.split())
    if not clean:
        raise LogError("entry text cannot be empty")
    tag = " ".join(part for part in (kind or "", f"by {by}" if by else "") if part)
    return (f"- ({tag}) " if tag else "- ") + clean


def _entries_from_payload(payload, default_type: str | None, default_by: str | None) -> list[str]:
    items = payload if isinstance(payload, list) else [payload]
    if not items:
        raise LogError("add --input must contain at least one entry")
    entries: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            raise LogError("each add --input entry must be a JSON object")
        kind = require_str(item["type"], "type") if item.get("type") is not None else default_type
        by = require_str(item["by"], "by") if item.get("by") is not None else default_by
        has_text = "text" in item and item["text"] is not None
        has_texts = "texts" in item and item["texts"] is not None
        if has_text and has_texts:
            raise LogError("an add --input entry cannot specify both text and texts")
        if has_text:
            entries.append(_format_entry(require_str(item["text"], "text"), kind, by))
        elif has_texts:
            texts = item["texts"]
            if not isinstance(texts, list) or not texts:
                raise LogError("texts must be a non-empty JSON array of strings")
            for text in texts:
                entries.append(_format_entry(require_str(text, "texts[]"), kind, by))
        else:
            raise LogError("each add --input entry requires text or texts")
    return entries


def cmd_add(args) -> int:
    if args.input is not None and args.text:
        raise LogError("pass either --text or --input, not both")
    if args.input is None and not args.text:
        raise LogError("add requires --text or --input")
    path = log_path(Path(args.folder))
    _, body = read(path)
    if args.input is not None:
        entries = _entries_from_payload(read_json_input(args.input), args.type, args.by)
    else:
        entries = [_format_entry(text, args.type, args.by) for text in args.text]
    raw = path.read_bytes()
    # The first entry sits one blank line under the frontmatter; a log cut off mid-line gets its newline back.
    gap = "" if raw.endswith(b"\n\n") or (body and raw.endswith(b"\n")) else "\n"
    with open(path, "ab") as handle:  # one writer per session, so a plain append is enough
        handle.write((gap + "".join(f"{entry}\n" for entry in entries)).encode())
    return done(path, "\n".join([body, *entries]))


def cmd_set(args) -> int:
    updates: dict[str, str] = {}
    if args.input is not None:
        if args.key is not None or args.value is not None:
            raise LogError("pass either --key/--value or --input, not both")
        payload = read_json_input(args.input)
        if not isinstance(payload, dict):
            raise LogError("set --input must be a JSON object")
        if "fields" in payload:
            raw_fields = payload["fields"]
            if not isinstance(raw_fields, dict) or not raw_fields:
                raise LogError("set --input fields must be a non-empty JSON object")
            for k, v in raw_fields.items():
                updates[require_str(k, "key")] = require_str(v, f"fields.{k}")
        elif "key" in payload and "value" in payload:
            updates[require_str(payload["key"], "key")] = require_str(payload["value"], "value")
        else:
            raise LogError("set --input requires key and value, or fields")
    else:
        if args.key is None or args.value is None:
            raise LogError("set requires --key and --value, or --input")
        updates[args.key] = args.value
    for key in updates:
        if not KEY_RE.match(key):
            raise LogError(f"--key must be a plain word, got {key!r}")
    path = log_path(Path(args.folder))
    fields, body = read(path)
    fields.pop("updated", None)  # earlier versions stamped it on some writes only; `open` reports the file's own time
    fields.update(updates)
    write(path, fields, body)
    return done(path, body, **updates)


def cmd_open(args) -> int:
    sessions: list[dict] = []
    seen: set[Path] = set()
    for root in args.root:
        try:
            folders = sorted(p for p in Path(root).glob(args.glob) if p.is_dir())
        except (ValueError, NotImplementedError, IndexError, OSError) as error:
            raise LogError(f"--glob {args.glob!r} is not a folder pattern: {error}") from error
        for folder in folders:
            if folder.resolve() in seen:
                continue
            seen.add(folder.resolve())
            item: dict = {"folder": folder.as_posix()}
            path, older = folder / NAME, False
            if not path.is_file():
                path, older = folder / OLD_NAME, True
                if not path.is_file():
                    continue
            try:
                fields, body = read(path)
            except LogError as error:
                if not older:
                    sessions.append({**item, "error": str(error)})
                continue
            # Listing never renames, and a `.memlog.md` without `mode` is some other skill's log.
            if fields.get("status") == "complete" or (older and "mode" not in fields):
                continue
            changed = datetime.fromtimestamp(path.stat().st_mtime).strftime(STAMP)
            sessions.append({**fields, **item, "ideas": path.as_posix(), "updated": changed, "entries": count(body)})
    print(json.dumps({"ok": True, "sessions": sessions}, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--project-root", type=Path, default=None, help="optional project folder; kept for compatibility")
    sub = p.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("start", help="create the session's ideas.md")
    ps.add_argument("--folder", required=True, help="the session's folder")
    ps.add_argument("--topic", default=None)
    ps.add_argument("--goal", default="")
    ps.add_argument("--mode", default="", help="facilitator, partner or autonomous")
    ps.add_argument("--input", default=None, help="UTF-8 JSON file path or `-` for stdin")
    ps.set_defaults(func=cmd_start)

    pa = sub.add_parser("add", help="add one or more entries at the end")
    pa.add_argument("--folder", required=True)
    pa.add_argument("--text", action="append", help="one entry (repeatable)")
    pa.add_argument("--type", help="entry kind, rendered as a tag")
    pa.add_argument("--by", help="who it came from, rendered into the tag")
    pa.add_argument("--input", default=None, help="UTF-8 JSON file path or `-` for stdin")
    pa.set_defaults(func=cmd_add)

    pt = sub.add_parser("set", help="set one or more frontmatter fields")
    pt.add_argument("--folder", required=True)
    pt.add_argument("--key", default=None)
    pt.add_argument("--value", default=None)
    pt.add_argument("--input", default=None, help="UTF-8 JSON file path or `-` for stdin")
    pt.set_defaults(func=cmd_set)

    pf = sub.add_parser("finalize", help="write TOC + Final Summary above the log and mark complete")
    pf.add_argument("--folder", required=True)
    pf.add_argument("--input", required=True, help="UTF-8 JSON file path or `-` for stdin")
    pf.set_defaults(func=cmd_finalize)

    po = sub.add_parser("open", help="list the sessions that are not complete")
    po.add_argument("--root", action="append", required=True, help="folder holding session folders (repeatable)")
    po.add_argument("--glob", default="brainstorm-*", help="session folder pattern (default brainstorm-*)")
    po.set_defaults(func=cmd_open)

    args = p.parse_args(argv)

    try:
        return args.func(args)
    except (LogError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict")
    sys.exit(main())
