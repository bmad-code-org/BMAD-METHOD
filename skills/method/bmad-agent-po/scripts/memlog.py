#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""memlog — the append-only log Sofia keeps beside a ticket, `.memlog.md`.

A memlog is the dense, chronological record of everything that mattered in a piece of
work — every item the user generated or accepted — kept minimal like human memory: only
what's important, never bloated. It persists ACROSS sessions, so a fresh session can
load it and continue. It is NOT a deliverable; downstream artifacts (a brief, a PRD, a
deck, a report) are *derived* from it on demand. The host skill supplies the vocabulary
by how it calls `append` — the tool stays neutral.

It is a FLAT log: there are no sections or grouping. Every entry is one line, recorded
at the END in the order it happened. The chronology itself is the structure — an event
like "started technique X" is just another entry, same as an idea or an insight.

Three invariants make it trustworthy:

  1. Append-only, chronological. Entries land at the end, in the order they happen.
     Nothing is ever inserted backward, reordered, edited, or removed. There is no
     edit or delete subcommand by design; history is never rewritten.
  2. Write-only / blind. Every command is a context-free write and echoes the new state
     as one line of JSON, so the caller never re-reads the file mid-session. `append` adds
     its line with one OS append write, so concurrent appenders never drop each other.
     The one time the file is read is on resume — and the caller reads it itself, not
     via this script.
  3. No lifecycle status. A memory log has no "complete" flag. Whether the work is done,
     blocked, or paused is itself a fact that happened, so it is recorded as an entry
     (e.g. `append --type event --text "session complete"`), never as frontmatter the
     log would have to mutate. The chronology stays the single source of truth, and a
     resume learns the state by reading the last entries — the same way it learns
     everything else.

The frontmatter is YAML whose values all read as text, one line per field.

Atomicity: `init` and `set` write a temp file, flush and fsync it, then atomically rename
it over the target. `append` never rewrites the file: it adds the entry at the end of file
in a single append write (O_APPEND on POSIX, a FILE_APPEND_DATA handle on Windows), which the
OS places after whatever other processes appended, so parallel appends all land. `set` and
`append` share a per-file lock, so no append lands in a file a `set` is about to replace.

The file shape (.memlog.md):

    ---
    topic: Onboarding flow for a budgeting app
    goal: lift week-1 retention
    updated: 2026-06-07T14:22
    ---

    - (note) user picked techniques: SCAMPER, then Six Thinking Hats
    - (technique) started SCAMPER
    - (idea) skip the signup wall: let people try with sample data first
    - (idea) auto-import one bank account so the first screen shows real numbers
    - (question) is open-banking consent too heavy for step one?
    - (insight) the "scary numbers" risk and the "real numbers" idea are one lever: show real data, pre-categorized
    - (direction) optimize for the anxious first-timer, not the power user
    - (decision) lead with one pre-categorized account; defer multi-account import
    - (event) session complete

Each entry may carry an optional `--type` — what KIND it is (idea, insight, question,
decision, direction, assumption, gap, note, event, …) — and an optional `--by` naming
who it came from (e.g. `user`, `coach`), for sessions where authorship matters. Both
render into one short inline tag: `(idea)`, `(idea by user)`, `(by coach)`. Omit them
for a plain note. The host skill names the vocabulary; the script does not enforce one.

Commands:
  init   (--workspace DIR | --path FILE) [--field k=v ...]    create the memlog (errors if it exists)
  append (--workspace DIR | --path FILE) --text STR [--type T] [--by W]  append one entry at the end
  set    (--workspace DIR | --path FILE) --key K --value V    set/replace a descriptive frontmatter field

Addressing: `--workspace` is the run folder, and the memlog is always {workspace}/.memlog.md.
`--path` points straight at the memlog file instead, for callers that already hold the path.
`--project-root` names the project with BMad set up and goes before the command.
"""

from __future__ import annotations

import argparse
import codecs
import contextlib
import hashlib
import json
import os
import sys
import tempfile
import time
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402

MEMLOG = ".memlog.md"


def now() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M")


def resolve(args) -> Path:
    """The memlog file, from either addressing mode: {workspace}/.memlog.md or an explicit --path."""
    return Path(args.path) if args.path else Path(args.workspace) / MEMLOG


def detect_eol(raw: bytes) -> str:
    if b"\r\n" in raw:
        return "\r\n"
    if b"\r" in raw and b"\n" not in raw:
        return "\r"
    return "\n"


def write_log(path: Path, meta: dict, body: str, *, eol: str = "\n", bom: bool = False) -> None:
    # Fold newlines so each field stays on one line.
    meta = {" ".join(k.splitlines()): " ".join(str(v).splitlines()) for k, v in meta.items()}
    body = "\n".join(body.splitlines()).strip("\n")
    write_atomic(path, frontmatter.dump(meta) + "\n" + body + "\n", eol=eol, bom=bom)


def touch(meta: dict) -> None:
    """Stamp `updated` and keep it last so the field order stays predictable."""
    meta.pop("updated", None)
    meta["updated"] = now()


@contextlib.contextmanager
def log_lock(path: Path, wait: float = 120.0) -> Iterator[None]:
    """Hold this memlog's lock: `set` keeps it from its read to its rename, and `append` waits for it, so an entry
    never lands in a file a rename is about to replace. An advisory lock in the temp folder, keyed by the path."""
    # Keyed by the real folder and the file's own name, so a symlinked folder or another letter case shares the
    # lock, and a log that is itself a symlink keeps one key after `set` replaces the link with a plain file.
    real = os.path.join(os.path.realpath(path.parent), path.name)
    digest = hashlib.sha256(os.path.normcase(real).encode("utf-8")).hexdigest()[:16]
    fd = os.open(Path(tempfile.gettempdir()) / f"bmad-memlog-{digest}.lock", os.O_RDWR | os.O_CREAT, 0o600)
    deadline = time.monotonic() + wait
    try:
        while True:
            try:
                if sys.platform == "win32":
                    import msvcrt

                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise ValueError(f"another memlog.py command is still writing {path}; run again") from None
                time.sleep(0.02)
        try:
            yield
        finally:
            with contextlib.suppress(OSError):
                if sys.platform == "win32":
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def write_atomic(path: Path, text: str, *, eol: str = "\n", bom: bool = False) -> None:
    """Temp + flush + fsync + atomic rename, so a crash never half-writes an entry."""
    encoded = text.replace("\n", eol).encode("utf-8")
    if bom:
        encoded = codecs.BOM_UTF8 + encoded
    tmp = path.with_name(f"{path.name}.{os.urandom(6).hex()}.tmp")  # unique, so two writers never share one
    with open(tmp, "wb") as f:
        f.write(encoded)
        f.flush()
        os.fsync(f.fileno())
    # Windows refuses the rename while another program (an antivirus or indexer) briefly holds the file; retry.
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if sys.platform != "win32" or attempt == 19:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


def append_line(path: Path, text: str, *, eol: str = "\n") -> None:
    """Add text at end of file in one OS append write, then sync it to disk. Never creates the file."""
    data = text.replace("\n", eol).encode("utf-8")
    if sys.platform != "win32":
        fd = os.open(path, os.O_WRONLY | os.O_APPEND)
        try:
            if os.write(fd, data) != len(data):
                raise OSError(f"short write appending to {path}")
            os.fsync(fd)
        finally:
            os.close(fd)
        return
    # The CRT's append mode seeks then writes in two steps; a handle with only
    # FILE_APPEND_DATA access makes Windows itself place every write at end of file.
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.WriteFile.argtypes = [
        wintypes.HANDLE,
        ctypes.c_char_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
    ]
    k32.WriteFile.restype = wintypes.BOOL
    k32.FlushFileBuffers.argtypes = [wintypes.HANDLE]
    k32.FlushFileBuffers.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    file_append_data, share_all, open_existing, normal = 0x4, 0x7, 3, 0x80
    handle = k32.CreateFileW(str(path), file_append_data, share_all, None, open_existing, normal, None)
    if handle is None or handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        written = wintypes.DWORD()
        if not k32.WriteFile(handle, data, len(data), ctypes.byref(written), None):
            raise ctypes.WinError(ctypes.get_last_error())
        if written.value != len(data):
            raise OSError(f"short write appending to {path}")
        if not k32.FlushFileBuffers(handle):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k32.CloseHandle(handle)


def entry_count(body: str) -> int:
    return sum(1 for ln in body.splitlines() if ln.startswith("- "))


def ack(path: Path, body: str) -> None:
    """Echo new state so the caller never re-reads the file to know where it stands."""
    print(
        json.dumps(
            {
                "ok": True,
                "memlog": str(path),
                "entries": entry_count(body),
            }
        )
    )


def cmd_init(args) -> int:
    path = resolve(args)
    if path.exists():
        print(f"error: {path} already exists; use append/set to update it", file=sys.stderr)
        return 2
    path.parent.mkdir(parents=True, exist_ok=True)
    meta: dict[str, str] = {}
    for pair in args.field or []:
        if "=" not in pair:
            print(f"error: --field expects key=value, got {pair!r}", file=sys.stderr)
            return 2
        k, v = pair.split("=", 1)
        meta[k.strip()] = v.strip()
    touch(meta)
    write_log(path, meta, "")
    ack(path, "")
    return 0


def cmd_append(args) -> int:
    path = resolve(args)
    text = " ".join(args.text.split())  # collapse newlines/runs → one-line entry, no prose bloat
    label = args.type or ""
    if args.by:
        label = f"{label} by {args.by}".strip()  # attribution: "(idea by user)" / "(by coach)"
    tag = f"({label}) " if label else ""
    entry = f"- {tag}{text}"
    with log_lock(path):
        raw_bytes = path.read_bytes()
        eol = detect_eol(raw_bytes)
        raw = raw_bytes.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        frontmatter.split(raw)  # a log without frontmatter fails here, before anything is written
        append_line(path, ("" if raw.endswith("\n") else "\n") + entry + "\n", eol=eol)
        # Read for the reply while still locked: on Windows an open read would make a `set`'s rename fail.
        _, body = frontmatter.split(path.read_text(encoding="utf-8-sig"))
    ack(path, body)
    return 0


def cmd_set(args) -> int:
    path = resolve(args)
    with log_lock(path):  # appends wait, so none lands in the file the rename replaces
        raw_bytes = path.read_bytes()
        eol = detect_eol(raw_bytes)
        bom = raw_bytes.startswith(codecs.BOM_UTF8)
        raw = raw_bytes.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        fields, body = frontmatter.split(raw)
        meta = frontmatter.load(fields)
        meta[args.key] = args.value
        touch(meta)
        write_log(path, meta, body, eol=eol, bom=bom)
    ack(path, body)
    return 0


def add_target(sp) -> None:
    """Every command addresses the memlog the same way: a run folder or an explicit path."""
    g = sp.add_mutually_exclusive_group(required=True)
    g.add_argument("--workspace", help="run folder; the memlog is {workspace}/.memlog.md")
    g.add_argument("--path", help="explicit memlog file path (alternative to --workspace)")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--project-root", type=Path, default=None, help="optional project folder; kept for compatibility")
    sub = p.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("init", help="create the memlog")
    add_target(pi)
    pi.add_argument("--field", action="append", metavar="KEY=VALUE", help="frontmatter field (repeatable)")
    pi.set_defaults(func=cmd_init)

    pa = sub.add_parser("append", help="append one entry at the end")
    add_target(pa)
    pa.add_argument("--text", required=True)
    pa.add_argument("--type", help="entry kind, rendered as an inline tag")
    pa.add_argument("--by", help="who the entry came from (e.g. user, coach); rendered into the tag")
    pa.set_defaults(func=cmd_append)

    pset = sub.add_parser("set", help="set a descriptive frontmatter field")
    add_target(pset)
    pset.add_argument("--key", required=True)
    pset.add_argument("--value", required=True)
    pset.set_defaults(func=cmd_set)

    args = p.parse_args(argv)

    try:
        return args.func(args)
    except ValueError as exc:
        print("error:", " ".join(str(exc).split()), file=sys.stderr)
        return 2


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
