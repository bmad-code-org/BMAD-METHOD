#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Deep Recon evidence and workspace tools. Run COMMAND --help for arguments.

Results are JSON. Exit 0 means success, 1 signals findings and 2 signals a command error.
"""

from __future__ import annotations

import argparse
import calendar
import json
import os
import posixpath
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402

MARKER_RE = re.compile(r"\[(\d+)\](?!\()")  # [3] but not a [3](url) link
ROW_ID_RE = re.compile(r"\[(\d+)\]")  # appendix row id: [n], never a bare number
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")  # any indent: fences nest in list items
BACKTICKS_RE = re.compile(r"`+")
# A line that opens a new block, so an inline code span never continues across it.
BLOCK_START_RE = re.compile(r"\s*(?:#{1,6}(?:\s|$)|>|\||(?:[-*+]|\d{1,9}[.)])(?:\s|$))")
SINGLE_LINE_BLOCK_RE = re.compile(r"\s*(?:#{1,6}(?:\s|$)|\|)")  # a heading or a table row
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


def out(payload: dict, exit_code: int) -> int:
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return exit_code


def read_text(path_arg: str) -> str:
    if path_arg == "-":
        # Decode the bytes ourselves: the locale's encoding may not be UTF-8.
        buffer = getattr(sys.stdin, "buffer", None)
        return buffer.read().decode("utf-8") if buffer is not None else sys.stdin.read()
    return Path(path_arg).read_text(encoding="utf-8")


def fence_after(line: str, opener: str) -> str:
    """A closing fence must match the opener's character and be at least as long."""
    match = FENCE_RE.match(line)
    if not match:
        return opener
    marker = match[1]
    if not opener:
        return marker
    return "" if marker.startswith(opener) and line.strip() == marker else opener


def strip_fences(text: str) -> str:
    """Blank fenced code while preserving line numbers."""
    lines, opener = [], ""
    for line in text.splitlines():
        previous, opener = opener, fence_after(line, opener)
        lines.append("" if previous or opener else line)
    return "\n".join(lines)


def strip_code_spans(text: str) -> str:
    """Blank out inline code spans, so `argv[2]` never counts as a marker.

    As in CommonMark, a span opens on a backtick run and closes on the next
    run of the same length; a run with no closer is literal text. A backslash
    escapes the first backtick of an opening run, but inside a span it is
    literal, so it never stops a run from closing one. TEXT is one paragraph:
    a span may wrap onto its next line.
    """
    runs = [(m.start(), m.end()) for m in BACKTICKS_RE.finditer(text)]
    parts, start, i = [], 0, 0
    while i < len(runs):
        opens, end = runs[i]
        backslashes = opens - len(text[:opens].rstrip("\\"))
        if backslashes % 2:
            opens += 1  # an escaped backtick is literal; the rest of the run may still open a span
        size = end - opens
        closer = next((j for j in range(i + 1, len(runs)) if runs[j][1] - runs[j][0] == size), None)
        if not size or closer is None:
            i += 1
            continue
        parts.append(text[start:opens])
        parts.append(" ")
        start = runs[closer][1]
        i = closer + 1
    parts.append(text[start:])
    return "".join(parts)


def paragraphs(lines: list[str]) -> list[str]:
    """Group lines into the blocks an inline code span can wrap within."""
    blocks: list[str] = []
    group: list[str] = []

    def flush() -> None:
        if group:
            blocks.append("\n".join(group))
            group.clear()

    for ln in lines:
        if not ln.strip():
            flush()
            continue
        if BLOCK_START_RE.match(ln):
            flush()
        group.append(ln)
        if SINGLE_LINE_BLOCK_RE.match(ln):
            flush()
    flush()
    return blocks


def split_appendix(text: str) -> tuple[list[str], list[tuple[int, list[str]]]]:
    """Separate source rows so a row cannot count as its own citation."""
    lines = text.splitlines()
    rows = []
    for i, line in enumerate(lines):
        if line.lstrip().startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) >= 2 and (match := ROW_ID_RE.fullmatch(cells[0])):
                rows.append((int(match[1]), cells))
                lines[i] = ""
    return lines, rows


def appendix_rows(text: str) -> list[tuple[int, list[str]]]:
    return split_appendix(text)[1]


def duplicate_ids(rows: list[tuple[int, list[str]]]) -> list[int]:
    return sorted(n for n, count in Counter(n for n, _ in rows).items() if count > 1)


# --- citations ---------------------------------------------------------------


def web_link_kind(cells: list[str]) -> str:
    """Classify Markdown links without fetching external content."""
    kind = "missing"
    for cell in cells[1:]:
        for match in re.finditer(r"\[[^\]]+\]\((https?://[^\s)]+)\)", strip_code_spans(cell), re.IGNORECASE):
            try:
                url = urlsplit(match[1])
                if url.hostname:
                    if url.path.strip("/") or url.query or url.fragment:
                        return "page"
                    kind = "homepage"
            except ValueError:
                continue
    return kind


def cmd_citations(args) -> int:
    text = strip_fences(read_text(args.file))
    lines, rows = split_appendix(text)
    ids = {n for n, _ in rows}
    duplicates = duplicate_ids(rows)
    markers: set[int] = set()
    for block in paragraphs(lines):
        markers.update(int(n) for n in MARKER_RE.findall(strip_code_spans(block)))
    dangling = sorted(markers - ids)
    orphaned = sorted(ids - markers)
    redirects = sorted(n for n, cells in rows if any("/grounding-api-redirect/" in cell for cell in cells))
    links = [(n, web_link_kind(cells)) for n, cells in rows] if args.web else []
    unlinked = sorted(n for n, kind in links if kind == "missing")
    homepages = sorted(n for n, kind in links if kind == "homepage")
    ok = not (dangling or orphaned or duplicates or redirects or unlinked)
    return out(
        {
            "markers": sorted(markers),
            "appendix_rows": sorted(ids),
            "dangling_markers": dangling,
            "orphaned_rows": orphaned,
            "duplicate_rows": duplicates,
            "temporary_redirect_rows": redirects,
            "unlinked_web_rows": unlinked,
            "homepage_only_rows": homepages,
            "ok": ok,
        },
        0 if ok else 1,
    )


# --- ledger ------------------------------------------------------------------

LEDGER = "claims.md"
OLD_LEDGER = ".memlog.md"
FIELD_KEY_RE = re.compile(r"^[A-Za-z_][\w-]*$")
LOG_TYPES = ("decision", "source", "claim", "assumption", "question", "event")


class LedgerError(Exception):
    pass


def split_optional_frontmatter(label: str, text: str) -> tuple[str | None, str]:
    """Return (frontmatter_text, body); treat a missing opening fence as plain body, fail on unterminated."""
    try:
        return frontmatter.split(text)
    except ValueError as exc:
        if "no frontmatter" in str(exc):
            return None, text
        raise LedgerError(f"{label}: {exc}") from None


def ledger_path(folder: Path) -> tuple[Path, bool]:
    """FOLDER/claims.md and whether it was just taken over from a `.memlog.md` of an earlier version."""
    path, old = folder / LEDGER, folder / OLD_LEDGER
    if path.exists() or not old.is_file():
        return path, False
    try:
        os.replace(old, path)
    except OSError as error:
        if path.exists():  # another writer renamed it first
            return path, False
        raise LedgerError(f"cannot rename {old} to {LEDGER}: {error.strerror or error}") from error
    return path, True


def ledger_parts(path: Path, text: str) -> tuple[dict[str, str], str]:
    """The ledger's fields and its body; a ledger without frontmatter is all body."""
    front, body = split_optional_frontmatter(str(path), text)
    if front is None:
        return {}, body
    try:
        return frontmatter.load(front), body
    except ValueError:
        raise LedgerError(f"{path} has frontmatter that is not YAML fields") from None


def ledger_state(path: Path, **extra) -> dict:
    if not path.is_file():
        return {"path": path.as_posix(), "exists": False, **extra}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise LedgerError(f"cannot read {path}: {e}") from e
    fields, body = ledger_parts(path, text)
    entries = sum(1 for ln in body.splitlines() if ln.startswith("- "))
    return {"path": path.as_posix(), "exists": True, **extra, "fields": fields, "entries": entries}


def append_line(path: Path, text: str) -> None:
    """Add text at end of file in one OS append write, so entries from parallel researchers all land."""
    data = text.encode("utf-8")
    if sys.platform != "win32":
        fd = os.open(path, os.O_WRONLY | os.O_APPEND)
        try:
            if os.write(fd, data) != len(data):
                raise OSError(f"short write appending to {path}")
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
    finally:
        k32.CloseHandle(handle)


def field_pairs(pairs, option):
    for pair in pairs or []:
        key, sep, value = pair.partition("=")
        if not sep or not FIELD_KEY_RE.fullmatch(key.strip()):
            raise LedgerError(f"{option} expects key=value with a plain key, got {pair!r}")
        yield key.strip(), value


def cmd_ledger(args) -> int:
    folder = Path(args.folder)
    fields = {key: " ".join(value.split()) for key, value in field_pairs(args.field, "--field")}
    path, renamed = ledger_path(folder)
    extra = {"renamed_from": OLD_LEDGER} if renamed else {}
    if path.exists() or not fields:
        return out(ledger_state(path, created=False, **extra), 0)
    fields["created"] = datetime.now().strftime("%Y-%m-%dT%H:%M")
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise LedgerError(f"cannot create {folder}: {e.strerror or e}") from e
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as handle:  # "x": two starters cannot both create it
            handle.write(frontmatter.dump(fields) + "\n")
    except FileExistsError:
        return out(ledger_state(path, created=False), 0)
    except OSError as e:
        raise LedgerError(f"cannot create {path}: {e.strerror or e}") from e
    return out(ledger_state(path, created=True), 0)


def cmd_log(args) -> int:
    path, _ = ledger_path(Path(args.folder))
    if not path.is_file():
        raise LedgerError(f"no {LEDGER} in {args.folder}; create it with: ledger FOLDER --field topic=...")
    inputs = read_text("-").splitlines() if args.stdin else args.text
    texts = [" ".join(text.split()) for text in inputs if text.strip()]
    if not texts:
        raise LedgerError("log requires at least one nonblank entry")
    for text in texts if args.type == "claim" else []:
        metadata = text.partition("—")[0]
        if not re.search(r"(?<![\w-])status=[\w-]+", metadata) or re.search(r"(?<![\w-])ref=(?!\[\d+\])", metadata):
            raise LedgerError(f"a claim carries status=<word> and, when it has a ref, ref=[<number>]: {text[:60]!r}")
    tag = f"{args.type} by {args.by}" if args.by else args.type
    try:
        existing = path.read_text(encoding="utf-8")
        _, body = ledger_parts(path, existing)
        entries = sum(line.startswith("- ") for line in body.splitlines())
        prefix = "" if existing.endswith("\n") else "\n"
        append_line(path, prefix + "".join(f"- ({tag}) {text}\n" for text in texts))
    except (OSError, UnicodeDecodeError) as e:
        raise LedgerError(f"cannot update {path}: {e}") from e
    return out({"path": path.as_posix(), "entries": entries + len(texts)}, 0)


# --- tally -------------------------------------------------------------------

ENTRY_RE = re.compile(r"^- (?:\(([\w-]+)(?: by [^)]*)?\)\s*)?(.*)$")


def read_claims(label: str, text: str) -> tuple[Counter, list[dict]]:
    """Fold verdicts into their claims once for both tally and freshness checks."""
    _, body = split_optional_frontmatter(label, text)
    types = Counter()
    by_ref: dict[int, dict] = {}
    unnumbered = []
    for line in body.splitlines():
        match = ENTRY_RE.match(line)
        if not match:
            continue
        types[match[1] or "note"] += 1
        if match[1] != "claim":
            continue
        metadata, sep, sentence = match[2].partition("—")
        ref = re.search(r"(?<![\w-])ref=\[?(\d+)\]?", metadata)
        if ref:
            number = int(ref[1])
            claim = by_ref.setdefault(number, {"ref": number})
        else:
            claim = {}
            unnumbered.append(claim)
        for key, value in re.findall(r"(?<![\w-])(status|kind|class|pub)=([^\s]+)", metadata):
            claim["pub_date" if key == "pub" else key] = value
        if not sep:
            sentence = re.sub(r"(?:^|\s)[\w-]+=\S+", "", metadata)
        if sentence.strip():
            claim["claim"] = sentence.strip()
    return types, [*by_ref.values(), *unnumbered]


def tally_text(label: str, text: str) -> dict:
    types, claims = read_claims(label, text)
    statuses = Counter(c.get("status", "unknown") for c in claims)
    return {
        "entries": types.total(),
        "by_type": dict(sorted(types.items())),
        "claims": dict(sorted(statuses.items())),
        "claims_total": len(claims),
    }


def cmd_tally(args) -> int:
    return out(tally_text(args.file, read_text(args.file)), 0)


# --- staleness ---------------------------------------------------------------

DEFAULT_STALENESS_WINDOWS: dict[str, int] = {
    "pricing": 3,
    "versions": 3,
    "benchmarks": 6,
    "quantitative": 18,
    "market": 18,
    "regulatory": 0,
    "empirical": 12,
    "sentiment": 18,
    "structural": 36,
}


def parse_date(raw: str) -> date:
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unparseable date: {raw!r} (want YYYY[-MM[-DD]])")


def add_months(d: date, months: int) -> date:
    total = d.month - 1 + months
    year, month = d.year + total // 12, total % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def cmd_staleness(args) -> int:
    raw = read_text(args.file)
    try:
        if args.windows is not None:
            raw_windows = json.loads(args.windows)
            if not isinstance(raw_windows, dict):
                raise ValueError("--windows must be a JSON object of class -> months")
            windows = {k.lower(): int(v) for k, v in raw_windows.items()}
        else:
            windows = dict(DEFAULT_STALENESS_WINDOWS)
        today = parse_date(args.today) if args.today else date.today()
    except (TypeError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    stripped = raw.lstrip()
    if stripped.startswith(("[", "{")):
        try:
            payload = json.loads(raw)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        claims = payload.get("claims") if isinstance(payload, dict) else payload
        if not isinstance(claims, list) or not all(isinstance(c, dict) for c in claims):
            print('error: claims must be a JSON array of objects, or {"claims": [...]}', file=sys.stderr)
            return 2
    else:
        _, claims = read_claims(args.file, raw)
        claims = [c for c in claims if c.get("status") != "overturned" and c.get("kind") not in ("code", "history")]
    results, no_window, stale_count = [], set(), 0
    earliest: date | None = None
    undated = []
    for c in claims:
        if c.get("pub_date") in (None, "", "undated"):
            undated.append(c)
            continue
        cls = str(c.get("class", "")).lower()
        try:
            pub = parse_date(str(c["pub_date"]))
        except (KeyError, ValueError) as e:
            print(f"error in claim {c!r}: {e}", file=sys.stderr)
            return 2
        months = windows.get(cls)
        if months is None:
            no_window.add(cls)
            results.append({**c, "recheck": None, "stale": None})
            continue
        recheck = add_months(pub, months)
        stale = recheck <= today
        stale_count += stale
        earliest = recheck if earliest is None or recheck < earliest else earliest
        results.append({**c, "recheck": recheck.isoformat(), "stale": stale})
    return out(
        {
            "today": today.isoformat(),
            "claims": results,
            "undated": undated,
            "stale_count": stale_count,
            "earliest_recheck": earliest.isoformat() if earliest else None,
            "no_window_classes": sorted(no_window),
        },
        1 if stale_count else 0,
    )


# --- slug --------------------------------------------------------------------


def slugify(text: str, max_len: int = 40) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return re.sub(r"-{2,}", "-", text)[:max_len].rstrip("-")


def cmd_slug(args) -> int:
    slug = slugify(args.topic)
    if not slug:
        print("error: topic slugified to an empty string", file=sys.stderr)
        return 2
    values = {
        "{research_type}": args.type or "recon",
        "{topic_slug}": slug,
        "{date}": args.date or date.today().isoformat(),
    }
    folder = re.sub(r"\{(?:research_type|topic_slug|date)\}", lambda m: values[m.group(0)], args.pattern)
    return out({"topic_slug": slug, "folder": folder}, 0)


# --- frontmatter -------------------------------------------------------------


def parse_field_value(raw: str) -> object:
    trimmed = raw.strip()
    if trimmed.startswith(("[", "{")):
        try:
            return json.loads(trimmed)
        except ValueError:
            pass
    return raw


def cmd_frontmatter(args) -> int:
    path = Path(args.file)
    if not path.is_file():
        raise FileNotFoundError(f"report not found: {path}")
    text = path.read_text(encoding="utf-8")
    front, body = split_optional_frontmatter(str(path), text)
    updates = {key: parse_field_value(value) for key, value in field_pairs(args.set, "--set")}
    if args.claims_from:
        claims_path = Path(args.claims_from)
        tallied = tally_text(str(claims_path), claims_path.read_text(encoding="utf-8"))
        updates["claims"] = tallied["claims"]
    remove = tuple(k.strip() for k in (args.remove or []) if k.strip())
    if front is None:
        merged = {k: v for k, v in updates.items() if k not in remove}
        new_text = frontmatter.dump(merged, flow_lists=True) + "\n" + body.lstrip("\n")
    else:
        try:
            merged = frontmatter.load(front, typed=True)
        except ValueError as exc:
            raise LedgerError(f"{path}: invalid report frontmatter: {exc}") from exc
        merged.update(updates)
        for key in remove:
            merged.pop(key, None)
        try:
            updated_yaml = frontmatter.set_fields(front, updates, remove=remove)
            # A flow mapping can look like one entry and lose its other fields.
            if frontmatter.load(updated_yaml, typed=True) != merged:
                raise ValueError("field edit changed other values")
            new_text = f"---\n{updated_yaml}---\n{body}"
        except ValueError:
            new_text = frontmatter.dump(merged, flow_lists=True) + body
    final_front, _ = split_optional_frontmatter(str(path), new_text)
    loaded = frontmatter.load(final_front, typed=True) if final_front is not None else {}
    if "sources" in updates or loaded.get("status") == "complete":
        sources = loaded.get("sources")
        if not isinstance(sources, list) or not sources or any(s not in ("corpus", "codebase", "web") for s in sources):
            raise LedgerError(
                "sources must be a nonempty JSON array of track names, e.g. --set 'sources=[\"corpus\"]'. Put file paths in corpus_paths."
            )
    path.write_text(new_text, encoding="utf-8", newline="\n")
    return out({"path": path.as_posix(), "fields": loaded, "removed": list(remove)}, 0)


# --- inventory ---------------------------------------------------------------


def read_title_and_fields(path: Path) -> tuple[str | None, dict]:
    """Read YAML frontmatter fields and title (or first heading) from the top of a file."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            head = "".join(fh.readline() for _ in range(40))
    except OSError:
        return None, {}
    fields: dict = {}
    body = head
    try:
        front, body = frontmatter.split(head)
        fields = frontmatter.load(front)
    except ValueError:
        pass
    title = fields.get("title") if isinstance(fields.get("title"), str) else None
    if not title:
        for ln in body.splitlines():
            m = HEADING_RE.match(ln)
            if m:
                title = m.group(2).strip()
                break
    return title, fields


def repo_exclusions(repo: Path, paths: list[str]) -> list[str]:
    """Git tree names are repo-relative, while resolved output paths can be absolute."""
    root = repo.resolve()
    excludes = []
    for raw in paths:
        if not raw.strip():
            continue
        path = Path(raw.replace("\\", "/"))
        if path.is_absolute():
            path = path.resolve()
            if not path.is_relative_to(root):
                continue
            path = path.relative_to(root)
        excludes.append(posixpath.normpath(path.as_posix()))
    return excludes


def cmd_inventory(args) -> int:
    output_dir = Path(args.output_path)
    runs: list[dict] = []
    if output_dir.is_dir():
        for entry in sorted(output_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            report = entry / f"{entry.name}.md"
            ledger = entry / LEDGER
            brief = entry / "brief.md"
            if not (report.is_file() or ledger.is_file() or brief.is_file()):
                continue
            source_file = report if report.is_file() else (ledger if ledger.is_file() else brief)
            title, fields = read_title_and_fields(source_file)
            runs.append(
                {
                    "folder": entry.name,
                    "path": entry.as_posix(),
                    "title": title,
                    "topic": fields.get("topic") or fields.get("subject"),
                    "sources": fields.get("sources") or fields.get("type"),
                    "status": fields.get("status"),
                    "updated": fields.get("updated") or fields.get("created"),
                    "has_brief": brief.is_file(),
                    "has_report": report.is_file(),
                    "has_ledger": ledger.is_file(),
                }
            )
    payload: dict[str, object] = {"output_path": output_dir.as_posix(), "runs": runs}
    if args.repo:
        repo = repo_root(Path(args.repo))
        if repo is None:
            print(f"error: --repo {args.repo} is not inside a git working tree", file=sys.stderr)
            return 2
        revision = git(repo, "log", "-1", "--no-show-signature", "--format=%H %h", "HEAD", "--")
        if revision.returncode:
            raise GitError(revision)
        commit, short_commit = revision.stdout.split()
        payload["repo"] = {
            "root": repo.as_posix(),
            "commit": commit,
            "short_commit": short_commit,
            "branch": git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(),
        }
        payload["excludes"] = repo_exclusions(repo, args.exclude or [])
    return out(payload, 0)


# --- corpus-index ------------------------------------------------------------

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}


def corpus_files(roots: list[Path], errors: list[dict]):
    def scan_error(exc: OSError) -> None:
        errors.append({"path": str(exc.filename), "error": str(exc)})

    for root in roots:
        if not root.is_dir():
            yield root, root.as_posix()
            continue
        boundary = root.resolve()
        for dirpath, dirnames, filenames in os.walk(root, onerror=scan_error):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and d != ".source")
            for name in sorted(filenames):
                if name.startswith("."):
                    continue
                path = Path(dirpath) / name
                try:
                    if not path.resolve(strict=True).is_relative_to(boundary):
                        errors.append({"path": str(path), "error": "outside named directory"})
                        continue
                except (OSError, RuntimeError) as exc:
                    errors.append({"path": str(path), "error": str(exc)})
                    continue
                yield path, (path.relative_to(root) if len(roots) == 1 else path).as_posix()


def cmd_corpus_index(args) -> int:
    roots = [Path(p) for p in args.paths]
    files = []
    errors = []
    truncated = False
    for path, display in corpus_files(roots, errors):
        if len(files) >= max(1, args.max_files):
            truncated = True
            break
        try:
            if not path.is_file():
                raise OSError("not a readable regular file")
            # Planning needs the scope and scale, never the contents of a dataset.
            with path.open("rb") as handle:
                entry = {"path": display, "size_bytes": os.fstat(handle.fileno()).st_size}
        except OSError as exc:
            entry = {"path": display, "error": str(exc)}
        files.append(entry)
    return out(
        {
            "roots": [r.as_posix() for r in roots],
            "total_files": len(files),
            "truncated": truncated,
            "total_bytes": sum(f.get("size_bytes", 0) for f in files),
            "files": files,
            "errors": errors,
        },
        1 if errors or any("error" in f for f in files) else 0,
    )


# --- anchors -----------------------------------------------------------------

# A path starts a token, so a URL is never read as one, and may hold a balanced (group) as Next.js routes do.
PATH_CHAR = r"(?:[^\s:`'\"()<>|*]|\([^\s:`'\"()<>|*/]*\))"
CITED_PATH = rf"(?<![\w./:\\)-])((?:[A-Za-z]:[\\/])?{PATH_CHAR}+)"
# A path may hold spaces, so this takes up to five words before it; spaced_path keeps those the commit's tree has.
CODE_CLAIM_RE = re.compile(
    rf"(?<![\w./:\\)-])({PATH_CHAR}+(?: {PATH_CHAR}+){{0,5}})"
    + r":(\d+)(?:-(\d+))?[ \t]*\(([^()\n]*)\)[ \t]*@[ \t]*([0-9a-f]{7,40})\b"
)
# Not after "@ ": that sha ends a code claim, and a quote after it is not a subject.
# A subject may hold quotes (Revert "x"): it ends at a quote not followed by a word or another quote.
HISTORY_CLAIM_RE = re.compile(r"(?<![\w./:\\-])(?<!@ )([0-9a-f]{7,40})[ \t]+\"(.+?)\"(?![\w\"])(?:[ \t]+#(\d+))?")
PR_SUFFIX_RE = re.compile(r"\s*\(#(\d+)\)$")
SUBJECT_END_RE = re.compile(r"\"(?:[ \t]+#(\d+))?")
# Citation-shaped text: what no claim consumed is reported as unparsed.
LOOSE_CODE_RE = re.compile(
    CITED_PATH + r":\d+(?:[-:]\d+)*\b(?:[ \t]*\((?:[^()\n]|\([^()\n]*\))*\))?(?:[ \t]*@[ \t]*([0-9a-fA-F]{7,40})\b)?"
)
FILE_EXT_RE = re.compile(r"\.\w*[A-Za-z]\w*$")
SHA_TAIL_RE = re.compile(r"(?<![\w.@/-])@[ \t]*[0-9a-fA-F]{7,40}\b")  # not user@host or action@sha
CURLY_SUBJECT_RE = re.compile(
    r"(?<![\w./:\\-])[0-9a-fA-F]{7,40}[ \t]+[\u2018\u2019\u201c\u201d][^\n]*?(?:[\u2018\u2019\u201c\u201d]|$)", re.M
)
RANGE_DASH_RE = re.compile(r"(:\d+)[\u2013\u2014](?=\d)")
CURLY_DOUBLE = str.maketrans("\u201c\u201d", '""')
CURLY_ANY = str.maketrans("\u201c\u201d\u2018\u2019", "\"\"''")
# What git prints when the object or path is not there; any other failure is an error.
GIT_MISSING_RE = re.compile(
    r"not a valid object name|does not exist in|exists on disk, but not in|bad file|outside repository", re.I
)


class GitError(Exception):
    """git failed for a reason other than a missing object or path."""

    def __init__(self, proc: subprocess.CompletedProcess[str]):
        super().__init__(f"git {' '.join(proc.args[1:])} exited {proc.returncode}: {proc.stderr.strip()}")


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    # Drop GIT_DIR and the rest: a git hook exports them, and they would override --repo.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["LC_ALL"] = "C"  # untranslated messages, which GIT_MISSING_RE reads
    return subprocess.run(
        ["git", *args], cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def raise_unless_missing(proc: subprocess.CompletedProcess[str]) -> None:
    if not GIT_MISSING_RE.search(proc.stderr):
        raise GitError(proc)


def repo_root(path: Path) -> Path | None:
    if not path.exists():
        return None
    proc = git(path if path.is_dir() else path.parent, "rev-parse", "--show-toplevel")
    top = proc.stdout.strip()
    return Path(top) if proc.returncode == 0 and top else None


def blob_lines(repo: Path, rev: str, path: str) -> list[str] | None:
    """The file's lines at rev, or None when rev holds no file at path."""
    proc = git(repo, "cat-file", "blob", f"{rev}:{path}")  # not git show, which lists a directory with exit 0
    if proc.returncode:
        raise_unless_missing(proc)
        return None
    lines = proc.stdout.split("\n")  # as git counts lines; splitlines() also breaks on form feeds
    return lines[:-1] if lines[-1] == "" else lines


def is_commit(repo: Path, sha: str) -> bool:
    proc = git(repo, "cat-file", "-e", f"{sha}^{{commit}}")
    if proc.returncode:
        raise_unless_missing(proc)
    return proc.returncode == 0


def tree_paths(repo: Path, sha: str, cache: dict[str, set[str]]) -> set[str]:
    """Every file path at sha, or none when sha is not a commit."""
    if sha not in cache:
        proc = git(repo, "ls-tree", "-r", "--name-only", "-z", sha) if is_commit(repo, sha) else None
        if proc is not None and proc.returncode:
            raise_unless_missing(proc)
        cache[sha] = set(proc.stdout.split("\0")) if proc is not None and not proc.returncode else set()
    return cache[sha]


def spaced_path(repo: Path, m: re.Match, cache: dict[str, set[str]]) -> tuple[str, int]:
    """The cited path and where it starts: the most trailing words of the match's path the commit's tree has, else the last."""
    words = m[1].split(" ")
    paths = tree_paths(repo, m[5], cache) if len(words) > 1 else set()
    for i in range(len(words) - 1):
        if posixpath.normpath(" ".join(words[i:])) in paths:
            break
    else:
        i = len(words) - 1
    return " ".join(words[i:]), m.start(1) + len(" ".join(words[:i])) + (1 if i else 0)


def commit_subject(repo: Path, sha: str) -> str | None:
    if not is_commit(repo, sha):
        return None
    log = git(repo, "log", "-1", "--no-show-signature", "--format=%s", sha, "--")
    if log.returncode:
        raise GitError(log)
    return log.stdout.strip()


def history_claim(m: re.Match, actual: str | None) -> tuple[str, str, int | None, tuple[int, int]]:
    """Resolve quotes inside a cited subject against the actual Git subject."""
    end = m.end(2)
    if actual:
        prefix = norm_subject(actual)
        line = m.string[m.start(2) :].partition("\n")[0]
        for quote in reversed(list(re.finditer('"', line))):
            if prefix.startswith(norm_subject(line[: quote.start()])):
                end = m.start(2) + quote.start()
                break
    suffix = SUBJECT_END_RE.match(m.string, end)
    return m[1], m.string[m.start(2) : end], int(suffix[1]) if suffix[1] else None, (m.start(), suffix.end())


def find_block(lines: list[str], block: list[str]) -> int | None:
    """The 1-based line where block starts in lines, or None."""
    return next((i + 1 for i in range(len(lines) - len(block) + 1) if lines[i : i + len(block)] == block), None)


def symbol_found(symbol: str, lines: list[str]) -> bool:
    """Whether the symbol's last identifier stands as a whole word in lines."""
    parts = [part for part in re.split(r"::|[.#\s]", symbol) if part]
    return bool(parts) and re.search(rf"(?<!\w){re.escape(parts[-1])}(?!\w)", "\n".join(lines)) is not None


def check_code(repo: Path, at: str, sha: str, path: str, line: int, end_line: int | None, symbol: str) -> dict:
    unread = {"line_text": None, "changed_since": None, "head_line": None, "symbol_found": None}
    if not is_commit(repo, sha):
        return {"status": "unknown-commit", **unread}
    path = posixpath.normpath(path)  # git reads rev:path literally, so src/../x.md would need a folder named ".."
    lines = blob_lines(repo, sha, path)
    if lines is None or not all(1 <= n <= len(lines) for n in (line, end_line) if n is not None):
        return {"status": "missing", **unread}
    last = max(line, end_line or line)
    block = [text.strip() for text in lines[line - 1 : last]]
    # Literal, so a path such as app/[slug]/page.tsx is not read as a glob.
    diff = git(repo, "--literal-pathspecs", "diff", "--quiet", sha, at, "--", path)
    if diff.returncode not in (0, 1):
        raise GitError(diff)
    if diff.returncode == 0:
        status, head_line = "anchored", line
    else:
        head = [text.strip() for text in blob_lines(repo, at, path) or []]
        status, head_line = "moved", find_block(head, block) or find_block(head, block[:1])
    return {
        "status": status if symbol else "incomplete",
        "line_text": block[0],
        "changed_since": diff.returncode == 1,
        "head_line": head_line,
        "symbol_found": symbol_found(symbol, lines[max(0, line - 81) : last]),
    }


def subject_pr(subject: str) -> int | None:
    m = PR_SUFFIX_RE.search(" ".join(subject.split()))
    return int(m.group(1)) if m else None


def norm_subject(subject: str) -> str:
    return PR_SUFFIX_RE.sub("", " ".join(subject.translate(CURLY_ANY).split())).casefold()


def check_history(actual: str | None, subject: str, pr: int | None) -> dict:
    if actual is None:
        return {"status": "unknown-commit", "actual_subject": None, "actual_pr": None}
    actual_pr = subject_pr(actual)
    named = {n for n in (pr, subject_pr(subject)) if n is not None}
    if not norm_subject(actual).startswith(norm_subject(subject)):
        status = "subject-mismatch"
    elif actual_pr is not None and named != {actual_pr}:
        status = "pr-mismatch"
    else:
        status = "anchored"
    return {"status": status, "actual_subject": actual, "actual_pr": actual_pr}


def normalize(text: str) -> str:
    """Fold en and em dash ranges and curly double quotes to ASCII, one character for one, so offsets still match."""
    return RANGE_DASH_RE.sub(r"\1-", text.translate(CURLY_DOUBLE))


def unparsed_spans(text: str, norm: str, consumed: list[tuple[int, int]]) -> list[dict]:
    """Citation-shaped spans no claim consumed, overlapping ones merged, as written in text."""
    taken = bytearray(len(text))
    for start, end in consumed:
        taken[start:end] = b"\1" * (end - start)
    spans = [m.span() for m in LOOSE_CODE_RE.finditer(norm) if "/" in m[1] or FILE_EXT_RE.search(m[1])]
    spans += [m.span() for m in SHA_TAIL_RE.finditer(norm)]
    spans += [m.span() for m in CURLY_SUBJECT_RE.finditer(text)]  # text, since norm has no curly double quotes
    merged: list[list[int]] = []
    for start, end in sorted(spans):
        if taken.find(1, start, end) >= 0:
            continue
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    found, line, pos = [], 1, 0
    for start, end in merged:
        line += text.count("\n", pos, start)
        pos = start
        found.append({"text": text[start:end], "line": line})
    return found


def corpus_spans(text: str, norm: str, repo: Path, at: str, trees: dict) -> list[tuple[int, int]]:
    """Only declared local sources can use line citations without a Git revision."""
    front, _ = split_optional_frontmatter("report", text)
    if front is None:
        return []
    try:
        fields = frontmatter.load(front)
    except ValueError as exc:
        raise LedgerError(f"invalid report frontmatter: {exc}") from exc
    paths = fields.get("corpus_paths")
    if "corpus" not in (fields.get("sources") or []) or not isinstance(paths, list):
        return []
    roots = [Path(p) for p in paths if isinstance(p, str) and p.strip()]
    spans = []
    for match in LOOSE_CODE_RE.finditer(norm):
        path = Path(match[1])
        if ".." in path.parts or not any(path.is_relative_to(root) for root in roots):
            continue
        if match[2] or re.match(r"[ \t]*@", norm[match.end() :]):
            continue
        if path.is_absolute() and not path.is_relative_to(repo):
            path = path.resolve()
        if path.is_relative_to(repo):
            path = path.relative_to(repo)
        if path.as_posix() not in tree_paths(repo, at, trees):
            spans.append(match.span())
    return spans


def cmd_anchors(args) -> int:
    text = read_text(args.file)
    repo = repo_root(Path(args.repo))
    if repo is None:
        print(f"error: --repo {args.repo} is not inside a git working tree", file=sys.stderr)
        return 2
    at = git(repo, "rev-parse", "--verify", "--quiet", f"{args.at}^{{commit}}").stdout.strip()
    if not at:
        print(f"error: --at {args.at} does not name a commit", file=sys.stderr)
        return 2
    norm = normalize(text)
    trees: dict[str, set[str]] = {}
    code_matches = [(m, *spaced_path(repo, m, trees)) for m in CODE_CLAIM_RE.finditer(norm)]
    code_claims = Counter(
        (path, int(m[2]), int(m[3]) if m[3] else None, m[4].strip(), m[5]) for m, path, _ in code_matches
    )
    history_matches: list[tuple[str, str, int | None, tuple[int, int]]] = []
    subjects: dict[str, str | None] = {}
    for m in HISTORY_CLAIM_RE.finditer(norm):
        if not history_matches or m.start() >= history_matches[-1][3][1]:  # not inside a subject run on past its quote
            if m[1] not in subjects:
                subjects[m[1]] = commit_subject(repo, m[1])
            history_matches.append(history_claim(m, subjects[m[1]]))
    history_claims = Counter((sha, subject, pr) for sha, subject, pr, _ in history_matches)
    code = [
        {
            "path": path,
            "line": line,
            "end_line": end_line,
            "symbol": symbol,
            "commit": sha,
            **check_code(repo, at, sha, path, line, end_line, symbol),
            "occurrences": n,
        }
        for (path, line, end_line, symbol, sha), n in code_claims.items()
    ]
    history = [
        {"commit": sha, "subject": subject, "pr": pr, **check_history(subjects[sha], subject, pr), "occurrences": n}
        for (sha, subject, pr), n in history_claims.items()
    ]
    consumed = [(start, m.end()) for m, _, start in code_matches] + [span for *_, span in history_matches]
    consumed.extend(corpus_spans(text, norm, repo, at, trees))
    unparsed = unparsed_spans(text, norm, consumed)
    statuses = Counter(c["status"] for c in code + history)
    failing = ("incomplete", "missing", "unknown-commit", "subject-mismatch", "pr-mismatch")
    counts = {"code": len(code), "history": len(history)}
    for status in ("anchored", "moved", *failing):
        counts[status.replace("-", "_")] = statuses[status]
    counts["unparsed"] = len(unparsed)
    failed = sum(statuses[status] for status in failing) + len(unparsed)
    return out(
        {
            "file": args.file,
            "repo": str(repo),
            "at": at,
            "code": code,
            "history": history,
            "unparsed": unparsed,
            "counts": counts,
        },
        1 if failed else 0,
    )


# --- entry point -------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-root", type=Path, default=None, help="optional project folder; kept for compatibility")
    sub = p.add_subparsers(dest="cmd", metavar="COMMAND", required=True)

    pc = sub.add_parser("citations", help="cross-check [n] markers vs the source appendix")
    pc.add_argument("file", help="path to the research report (or - for stdin)")
    pc.add_argument("--web", action="store_true", help="require a Markdown HTTP(S) link in every source row")
    pc.set_defaults(func=cmd_citations)

    pl = sub.add_parser("ledger", help="the run's claims.md: its state, or create it with --field")
    pl.add_argument("folder", help="the run folder")
    pl.add_argument("--field", action="append", metavar="KEY=VALUE", help="frontmatter for a new ledger (repeatable)")
    pl.set_defaults(func=cmd_ledger)

    pw = sub.add_parser(
        "log",
        help="append ledger entries",
        description="Append one entry per line. A claim uses ref=[n] status=unverified — finding. "
        "Reuse the ref for later verdicts. Only the latest status counts.",
    )
    pw.add_argument("folder", help="the run folder")
    pw.add_argument("--type", required=True, choices=LOG_TYPES)
    inputs = pw.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--text", action="append", help="one entry (repeatable)")
    inputs.add_argument("--stdin", action="store_true", help="one literal UTF-8 entry per nonblank input line")
    pw.add_argument("--by", help="who the entry came from")
    pw.set_defaults(func=cmd_log)

    pt = sub.add_parser("tally", help="count entries and claims (last status per ref wins)")
    pt.add_argument("file", help="path to claims.md (or - for stdin)")
    pt.set_defaults(func=cmd_tally)

    ps = sub.add_parser("staleness", help="list stale and undated claims for review")
    ps.add_argument("file", help="claims.md ledger OR claims JSON [{claim, class, pub_date}] (or - for stdin)")
    ps.add_argument("--windows", help="optional JSON months-per-class map overriding built-in defaults")
    ps.add_argument("--today", help="override today's date (YYYY-MM-DD)")
    ps.set_defaults(func=cmd_staleness)

    pg = sub.add_parser("slug", help="expand the run-folder pattern deterministically")
    pg.add_argument("topic", help="research topic text")
    pg.add_argument("--type", default="recon", help="optional type token for {research_type} patterns")
    pg.add_argument(
        "--pattern",
        default="research-{topic_slug}",
        help="folder pattern (default: research-{topic_slug})",
    )
    pg.add_argument("--date", help="override date (YYYY-MM-DD; default today)")
    pg.set_defaults(func=cmd_slug)

    pf = sub.add_parser("frontmatter", help="initialize or update YAML frontmatter on a report")
    pf.add_argument("file", help="path to the markdown report")
    pf.add_argument("--set", action="append", metavar="KEY=VALUE", help="set a frontmatter field (repeatable)")
    pf.add_argument("--remove", action="append", metavar="KEY", help="remove a frontmatter key (repeatable)")
    pf.add_argument("--claims-from", metavar="CLAIMS_MD", help="set and return numeric fields.claims from the ledger")
    pf.set_defaults(func=cmd_frontmatter)

    pi = sub.add_parser("inventory", help="list saved reports and optionally pin a Git snapshot")
    pi.add_argument("output_path", help="research output directory to scan for run folders")
    pi.add_argument("--repo", help="optional git repository path to inspect commit, areas, and ADRs")
    pi.add_argument(
        "--exclude", action="append", metavar="PATH", help="absolute or repo-relative path to exclude (repeatable)"
    )
    pi.set_defaults(func=cmd_inventory)

    px = sub.add_parser("corpus-index", help="list paths and sizes only, without parsing files")
    px.add_argument("paths", nargs="+", help="one or more local files or directories to index")
    px.add_argument(
        "--max-files", type=int, default=200, help="limit listings (default 200). Check truncated and errors"
    )
    px.set_defaults(func=cmd_corpus_index)

    pa = sub.add_parser(
        "anchors",
        help="re-find each code and history citation in git",
        description=(
            "moved means the file changed between the cited commit and --at (default HEAD), not that the line shifted; head_line says where the cited text now sits, or null when it is gone. "
            "incomplete means the symbol is empty; pr-mismatch means the subject ends in (#n) and the citation names no PR or another one; unparsed lists citation-shaped text no claim matched. All three fail the run. symbol_found says whether the symbol's last identifier is in the cited lines or the 80 lines above them; it never fails the run."
        ),
    )
    pa.add_argument("file", help="path to the research report (or - for stdin)")
    pa.add_argument("--repo", required=True, help="the git working tree, or any path inside it")
    pa.add_argument("--at", default="HEAD", help="revision to compare against (default: HEAD)")
    pa.set_defaults(func=cmd_anchors)

    args = p.parse_args(argv)

    try:
        return args.func(args)
    except (FileNotFoundError, GitError, LedgerError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
