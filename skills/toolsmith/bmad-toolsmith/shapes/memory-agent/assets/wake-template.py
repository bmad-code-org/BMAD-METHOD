#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Waking: load the agent's self in one pass, or route to First Breath.

Run on activation. Determines the mode from the filesystem (and the --pulse
flag) and, when the sanctum is complete, prints the identity files in a single
read (PERSONA, CREED, BOND, HOW-I-REMEMBER, CAPABILITIES), the capabilities
table, a map of the memory and a map of the dominion. The capabilities table is
built from frontmatter each waking: built-ins from the skill's references/,
learned ones from the sanctum's capabilities/, a learned file with a built-in's
code replacing it and `retired: true` dropping it. The memory map is each folder
under memory/ and raw/ with its file count, the newest dated files, the raw files
no file under memory/ names as its source, when the memory was last tended
(memory/.tended) with the session notes written since, and memory/pending.md when it has
content. The dominion map is each area in `agent.dominion`, read through
_bmad/scripts/resolve_customization.py: where it is, its access, its folders
and newest dated files (only a count for a private area), and whether it is
missing or lacks a README; an entry with `retired = true` is left out, and a
malformed one is named. Memory and area files themselves are not printed; the
agent reads the ones a conversation reaches. In --pulse mode it also appends PULSE.md. It says when the name in
PERSONA.md has gone from the SKILL.md description. Until First Breath is complete, show only setup status and built-ins.
After the owner agrees to resume, --resume-setup loads partial answers and open
questions. An unfinished agent never runs a scheduled task.

It writes nothing.

Usage:
    uv run {skill-root}/scripts/wake.py <project-root> [--pulse | --resume-setup] [--map-offset N] [--raw-offset N]

    project-root: the folder holding _bmad/
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402

# The skill folder is the parent of this script's scripts/; its name is the skill name.
SKILL_ROOT = Path(__file__).resolve().parent.parent
SKILL_NAME = SKILL_ROOT.name

# References that are not capabilities.
SKILL_ONLY_FILES = {"first-breath.md"}

# Load order: the "become yourself" set. All must exist for the sanctum to count as born.
IDENTITY_FILES = [
    "PERSONA.md",
    "CREED.md",
    "BOND.md",
    "HOW-I-REMEMBER.md",
    "CAPABILITIES.md",
]

RECENT_COUNT = 8
PULSE_FIELD_RE = re.compile(r"\{(?:pulse-[\w-]+|/?if-dominion)\}")
DATED_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
PERSONA_NAME_RE = re.compile(r"^- \*\*Name:\*\*[ \t]+([^{*\s][^{*\r\n]*)$", re.MULTILINE)
# A template placeholder is prose in braces, such as {learned at First Breath}; a bare token has no spaces.
PLACEHOLDER_RE = re.compile(r"\{[^\W\d_][^{}\n]*[ \t][^{}\n]*\}")

# Never walked when mapping an area: hidden, tool and dependency folders, and anything starting with _bmad.
SKIP_DIRS = {"node_modules", "__pycache__", "venv"}


def emit(path: Path) -> None:
    print(f"\n===== {path.name} =====")
    try:
        print(path.read_text(encoding="utf-8-sig", errors="replace").rstrip())
    except OSError as exc:
        print(f"(unreadable: {exc.strerror or exc})")


def folder_lines(root: Path, label: str) -> list[str]:
    """One line per folder under root (root itself when it has files), with its file count."""
    if not root.is_dir():
        return []
    lines = []
    direct = [p for p in root.iterdir() if p.is_file() and not p.name.startswith(".")]
    if direct:
        lines.append(f"{label}/ ({len(direct)} files)")
    subdirs: list[Path] = []
    for current, dirs, _files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS)
        for d in dirs:
            subdirs.append(Path(current) / d)
    for folder in sorted(subdirs, key=lambda p: p.as_posix()):
        count = sum(1 for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))
        rel = folder.relative_to(root.parent).as_posix()
        lines.append(f"{rel}/ ({count} files)")
    return lines


def recent_dated(root: Path) -> list[str]:
    """The newest dated files under root, by the date in their names."""
    if not root.is_dir():
        return []
    dated: list[Path] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS)
        for fname in files:
            if not fname.startswith(".") and DATED_RE.match(fname):
                dated.append(Path(current) / fname)
    dated.sort(key=lambda p: (DATED_RE.match(p.name).group(1), p.name, p.as_posix()), reverse=True)
    return [p.relative_to(root.parent).as_posix() for p in dated[:RECENT_COUNT]]


def _extract_sources(path: Path) -> tuple[list[str], str | None]:
    """Return (cited source strings from YAML frontmatter or leading source header, error message if broken)."""
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    clean = text.removeprefix("\ufeff")
    if frontmatter._FENCE.match(clean):
        try:
            meta = frontmatter.load(frontmatter.split(clean)[0])
        except ValueError:
            return [], "frontmatter failed to parse"
    elif clean.startswith("source:"):
        header_lines: list[str] = []
        for idx, line in enumerate(clean.splitlines()):
            if idx == 0:
                header_lines.append(line)
            elif line.startswith((" ", "\t", "- ")):
                header_lines.append(line)
            else:
                break
        try:
            meta = frontmatter.load("\n".join(header_lines))
        except ValueError:
            return [], "source header failed to parse"
    else:
        return [], None
    src = meta.get("source")
    if isinstance(src, str):
        return [src], None
    if isinstance(src, list):
        return [str(item) for item in src if item is not None], None
    return [], None


def undistilled(sanctum: Path) -> tuple[list[str], list[str]]:
    """Return (raw files no memory/ file cites as source, unreadable or broken memory file errors)."""
    raw, memory = sanctum / "raw", sanctum / "memory"
    if not raw.is_dir():
        return [], []
    sources: list[str] = []
    errors: list[str] = []
    mem_files: list[Path] = []
    if memory.is_dir():
        for current, dirs, files in os.walk(memory):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS)
            for fname in sorted(files):
                if not fname.startswith(".") and fname.lower().endswith(".md"):
                    mem_files.append(Path(current) / fname)
    for p in sorted(mem_files, key=lambda x: x.as_posix()):
        rel = p.relative_to(sanctum).as_posix()
        try:
            found, err = _extract_sources(p)
        except OSError as exc:
            errors.append(f"{rel}: {exc.strerror or exc}")
            continue
        if err:
            errors.append(f"{rel}: {err}")
        sources.extend(found)
    cited = {s.strip().replace("\\", "/") for s in sources}
    raw_rels: list[str] = []
    for current, dirs, files in os.walk(raw):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS)
        for fname in sorted(files):
            if not fname.startswith("."):
                raw_rels.append((Path(current) / fname).relative_to(raw).as_posix())
    raw_rels.sort()
    return [rel for rel in raw_rels if f"raw/{rel}" not in cited], errors


def tending_line(sanctum: Path) -> str:
    """When memory was last tended and how many session notes came after it."""
    stamp = sanctum / "memory" / ".tended"
    tended = ""
    if stamp.is_file():
        try:
            raw_stamp = stamp.read_text(encoding="utf-8-sig", errors="replace").strip()
            match = DATED_RE.match(raw_stamp)
            tended = match.group(1) if match else ""
        except OSError:
            tended = ""
    sessions = sanctum / "memory" / "sessions"
    notes = [p for p in sessions.iterdir() if p.is_file() and DATED_RE.match(p.name)] if sessions.is_dir() else []
    if not tended:
        return f"Never tended; session notes: {len(notes)}"
    # The stamp is a date, so a note dated that same day is told apart by which file was written last.
    try:
        stamped = stamp.stat().st_mtime
    except OSError:
        return f"Never tended; session notes: {len(notes)}"
    since = [
        p
        for p in notes
        if (day := DATED_RE.match(p.name).group(1)) > tended or (day == tended and p.stat().st_mtime > stamped)
    ]
    return f"Tended: {tended}; session notes since: {len(since)}"


def emit_map(sanctum: Path, offset: int, map_offset: int = 0) -> None:
    print("\n===== memory map =====")
    lines = folder_lines(sanctum / "memory", "memory") + folder_lines(sanctum / "raw", "raw")
    if not lines:
        print("(empty: nothing remembered yet)")
    else:
        page = lines[map_offset : map_offset + 40]
        print("\n".join(page) if page else "(end of map)")
        if map_offset or len(lines) > len(page):
            print(f"Map folders: {len(page)} shown of {len(lines)}")
        if map_offset + len(page) < len(lines):
            print(f"More folders: --map-offset {map_offset + len(page)}")
    recent = recent_dated(sanctum / "memory")
    if recent:
        print("\nNewest:")
        print("\n".join(f"  {r}" for r in recent))
    print(f"\n{tending_line(sanctum)}")
    raw, read_errors = undistilled(sanctum)
    if raw:
        print(f"\nUndistilled raw ({len(raw)}):")
        print("\n".join(f"  raw/{r}" for r in raw[offset : offset + 20]))
        if offset + 20 < len(raw):
            print(f"More raw files: --raw-offset {offset + 20}")
    pending = sanctum / "memory" / "pending.md"
    pending_text: str | None = None
    try:
        if pending.is_file():
            content = pending.read_text(encoding="utf-8-sig", errors="replace")
            if content.strip():
                pending_text = content.rstrip()
    except OSError as exc:
        err_line = f"memory/pending.md: {exc.strerror or exc}"
        if err_line not in read_errors:
            read_errors.append(err_line)
    if read_errors:
        print(f"\nMemory read errors ({len(read_errors)}):")
        print("\n".join(f"  {e}" for e in read_errors))
    if pending_text is not None:
        print(f"\n===== {pending.name} =====")
        print(pending_text[:2000])
        if len(pending_text) > 2000:
            print("More in memory/pending.md. Read the remainder before updating it.")


def read_frontmatter(path: Path) -> dict | None:
    """The file's frontmatter mapping, empty when it has none; None when the block does not parse or never closes."""
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None
    clean = text.removeprefix("\ufeff")
    try:
        return frontmatter.load(frontmatter.split(clean)[0])
    except ValueError:
        return None if frontmatter._FENCE.match(clean) else {}


def is_true(value: object) -> bool:
    """A YAML 1.1 true, such as `retired: true`; the frontmatter reader keeps every value as text."""
    return value in ("true", "True", "TRUE", "yes", "Yes", "YES", "on", "On", "ON")


def _escape_cell(value: object) -> str:
    return " ".join(str(value or "").split()).replace("|", r"\|")


def capability_rows(
    folder: Path, label: str, skip: set[str]
) -> tuple[dict[str, tuple[dict, str]], list[str], list[str]]:
    """Capability files in folder by `code`, rejected files, and duplicate-code warnings."""
    found, problems, warnings = {}, [], []
    paths = (
        sorted((p for p in folder.glob("*.md") if p.is_file()), key=lambda p: p.as_posix()) if folder.is_dir() else []
    )
    for path in paths:
        if path.name in skip:
            continue
        meta, source = read_frontmatter(path), f"{label}/{path.name}"
        if meta is None:
            problems.append(f"{source}: its frontmatter does not parse")
            continue
        raw_code = meta.get("code")
        code = raw_code.strip() if isinstance(raw_code, str) else ""
        has_name = isinstance(meta.get("name"), str) and bool(meta["name"].strip())
        if code and (has_name or is_true(meta.get("retired"))):
            if code in found:
                warnings.append(f"{source}: duplicate capability code `{code}` replaces {found[code][1]}")
            found[code] = (meta, source)
        elif code or has_name or raw_code is not None or meta.get("name") is not None:
            problems.append(f"{source}: its frontmatter needs both `name` and `code`")
    return found, problems, warnings


def emit_capabilities(sanctum: Path | None) -> None:
    built_in, built_in_problems, built_in_warnings = capability_rows(
        SKILL_ROOT / "references", "references", SKILL_ONLY_FILES
    )
    learned, learned_problems, learned_warnings = (
        capability_rows(sanctum / "capabilities", "capabilities", set()) if sanctum else ({}, [], [])
    )
    rows = []
    for code, (meta, source) in {**built_in, **learned}.items():
        if is_true(meta.get("retired")):
            continue
        kind = "learned" if code in learned else "built-in"
        if code in learned and code in built_in:
            kind = "learned, replaces built-in"
        title = _escape_cell(meta.get("name", ""))
        desc = _escape_cell(meta.get("description", ""))
        rows.append(f"| [{_escape_cell(code)}] | {title} | {desc} | {kind} | `{_escape_cell(source)}` |")
    print("\n===== capabilities =====")
    print(f"references/ is in {SKILL_ROOT}; capabilities/ is in your sanctum.")
    print("| Code | Name | Description | Kind | Prompt |")
    print("|------|------|-------------|------|--------|")
    print("\n".join(rows) if rows else "| | (none) | | | |")
    problems = built_in_problems + learned_problems
    if problems:
        print("Not listed, and replacing or retiring nothing:")
        print("\n".join(f"  {problem}" for problem in problems))
    warnings = built_in_warnings + learned_warnings
    if warnings:
        print("Duplicate capability codes (later entry took effect):")
        print("\n".join(f"  {warning}" for warning in warnings))


def _is_under_any(candidate: Path, roots: set[Path]) -> bool:
    for root in roots:
        if candidate == root or candidate.is_relative_to(root):
            return True
    return False


def walk_area(root: Path, private: set[Path]) -> tuple[dict[str, int], list[Path]]:
    """File counts by top-level folder of an area ("." for its own files), and its newest dated files.

    A private area inside this one is left out: its own entry gives its count, and its names appear nowhere.
    """
    counts: dict[str, int] = {}
    dated: list[Path] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith((".", "_bmad")) and d not in SKIP_DIRS)
        if private:
            kept_dirs = []
            for d in dirs:
                try:
                    resolved = (Path(current) / d).resolve()
                except (OSError, RuntimeError):
                    continue
                if not _is_under_any(resolved, private):
                    kept_dirs.append(d)
            dirs[:] = kept_dirs
        rel = Path(current).relative_to(root)
        top = rel.parts[0] if rel.parts else "."
        visible = [f for f in files if not f.startswith(".")]
        counts[top] = counts.get(top, 0) + len(visible)
        dated.extend(Path(current) / f for f in visible if DATED_RE.match(f))
    dated.sort(key=lambda p: (DATED_RE.match(p.name).group(1), p.name, p.as_posix()), reverse=True)
    return counts, dated[:RECENT_COUNT]


def read_dominion(project_root: Path) -> tuple[list[dict], list[str]]:
    """The live `agent.dominion` areas from the merged customization, and what is wrong with the list."""
    resolver = project_root / "_bmad" / "scripts" / "resolve_customization.py"
    if not resolver.is_file():
        return [], [f"Dominion not read: {resolver} is missing"]
    cmd = [sys.executable, str(resolver), "--skill", str(SKILL_ROOT), "--project-root", str(project_root)]
    res = subprocess.run(
        [*cmd, "--key", "agent.dominion"], capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if res.returncode != 0:
        return [], [f"Dominion not read: {res.stderr.strip() or 'the resolver failed'}"]
    try:
        payload = json.loads(res.stdout)
    except json.JSONDecodeError:
        return [], ["Dominion not read: the resolver printed no JSON"]
    if not isinstance(payload, dict):
        return [], ["Dominion not read: the resolver did not print a JSON object"]
    entries = payload.get("agent.dominion", [])
    if not isinstance(entries, list):
        return [], ["Dominion not read: agent.dominion is not a list; write each area as its own [[agent.dominion]]"]
    areas, problems, seen = [], [], set()
    for entry in entries:
        if not isinstance(entry, dict):
            problems.append(f"{entry!r}: not an [[agent.dominion]] entry, skipped")
            continue
        raw_id = entry.get("id")
        raw_path = entry.get("path")
        id_str = raw_id.strip() if isinstance(raw_id, str) else ""
        path_str = raw_path.strip() if isinstance(raw_path, str) else ""
        label = id_str or path_str or "an entry"
        if "retired" in entry and not isinstance(entry["retired"], bool):
            problems.append(f"{label}: retired {entry['retired']!r} is not a boolean; treated as false")
        if entry.get("retired") is True:
            continue
        if "private" in entry and not isinstance(entry["private"], bool):
            problems.append(f"{label}: private {entry['private']!r} is not a boolean; treated as false")
        if not id_str:
            problems.append(f"{label}: no id, so overrides cannot replace it and ids across the list are not merged")
        elif id_str in seen:
            problems.append(f"{label}: listed twice")
        if id_str:
            seen.add(id_str)
        if not path_str:
            problems.append(f"{label}: no path, skipped; an override replaces the whole entry, so restate every key")
            continue
        if entry.get("access", "read") not in ("write", "read"):
            problems.append(f"{label}: access {entry['access']!r} is neither write nor read; treated as read")
        areas.append(entry)
    return areas, problems


def area_path(project_root: Path, raw: str) -> Path | None:
    if raw == "{project-root}":
        raw = str(project_root)
    elif raw.startswith(("{project-root}/", "{project-root}\\")):
        raw = str(project_root) + raw.removeprefix("{project-root}")
    try:
        path = Path(raw).expanduser()
        return (path if path.is_absolute() else project_root / path).resolve()
    except (OSError, RuntimeError):
        return None


def emit_dominion(project_root: Path) -> None:
    areas, problems = read_dominion(project_root)
    if not areas and not problems:
        return
    print("\n===== dominion =====")
    if problems:
        print("\n".join(problems))
    resolved_areas: list[tuple[dict, Path | None]] = []
    private_paths: set[Path] = set()
    for area in areas:
        resolved = area_path(project_root, str(area["path"]).strip())
        resolved_areas.append((area, resolved))
        if resolved is not None and area.get("private") is True:
            private_paths.add(resolved)
    resolved_project = project_root.resolve()
    for area, path in resolved_areas:
        access = "write" if area.get("access") == "write" else "read"
        private = area.get("private") is True or (path is not None and _is_under_any(path, private_paths))
        tags = [access] + (["private: other agents keep out"] if private else [])
        about = f": {area['about']}" if isinstance(area.get("about"), str) and area["about"] else ""
        label = area.get("id") if isinstance(area.get("id"), str) and area["id"].strip() else area["path"]
        if path is None:
            print(f"\n{label} → {area['path']} ({', '.join(tags)}){about}")
            print("  UNREADABLE: path could not be resolved")
            continue
        print(f"\n{label} → {path} ({', '.join(tags)}){about}")
        if not path.is_dir():
            print("  MISSING: the folder does not exist")
            continue
        # A whole-workspace area keeps its layout in the project's AGENTS.md; its README is the project's.
        if access == "write" and path != resolved_project and not (path / "README.md").is_file():
            print("  No README.md: the area's layout is written nowhere")
        counts, recent = walk_area(path, private_paths - {path})
        if private:
            print(f"  {sum(counts.values())} files; names not shown")
            continue
        lines = [f"{folder}/ ({count} files)" for folder, count in sorted(counts.items()) if folder != "." or count]
        print("\n".join(f"  {line}" for line in lines) if lines else "  (empty)")
        if recent:
            print("  Newest:")
            print("\n".join(f"    {p.relative_to(path).as_posix()}" for p in recent))


def emit_open_questions(sanctum: Path) -> None:
    """Template placeholders still in the identity files (and PULSE.md if present): what First Breath has not yet written."""
    lines = []
    names = list(IDENTITY_FILES)
    if (sanctum / "PULSE.md").is_file():
        names.append("PULSE.md")
    for name in names:
        try:
            text = (sanctum / name).read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            if PLACEHOLDER_RE.search(line):
                lines.append(f"  {name}: {line.strip()}")
    print("\n===== still open =====")
    print(
        "\n".join(lines) if lines else "  (no placeholders left; check every question in first-breath.md is answered)"
    )


def emit_lost_name(sanctum: Path, project_root: Path) -> None:
    """A name chosen at runtime need not be an invocation trigger."""
    skill_md = SKILL_ROOT / "SKILL.md"
    # A global install serves every project, so one project's name does not belong in it.
    if not skill_md.is_file() or not skill_md.is_relative_to(project_root):
        return
    try:
        persona = (sanctum / "PERSONA.md").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return
    named = PERSONA_NAME_RE.search(persona)
    if not named:
        return
    called = named[1].strip()
    meta = read_frontmatter(skill_md)
    if meta is None:
        print("\n===== description =====")
        print(f"Frontmatter in {skill_md} failed to parse; use the skill folder name for invocation.")
        return
    desc = str(meta.get("description", ""))
    if not re.search(rf"(?<!\w){re.escape(called)}(?!\w)", desc):
        print("\n===== description =====")
        print(f"Your name, {called}, is missing from the description. Use /{SKILL_NAME} to invoke this skill.")


def pulse_enabled(path: Path, now: datetime) -> bool:
    """Only a completed, explicitly enabled local schedule can start a Pulse."""
    try:
        header, body = frontmatter.split(path.read_text(encoding="utf-8-sig"))
        meta = frontmatter.load(header)
        if (
            meta.get("enabled") != "true"
            or not body.strip()
            or PLACEHOLDER_RE.search(body)
            or PULSE_FIELD_RE.search(body)
            or re.fullmatch(r"\{[\w-]+\}", body.strip())
        ):
            return False
        if "quiet_start" not in meta and "quiet_end" not in meta:
            return True
        hours = []
        for key in ("quiet_start", "quiet_end"):
            value = meta.get(key)
            if not isinstance(value, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
                return False
            hours.append(value)
        start, end = hours
        hour = now.strftime("%H:%M")
        return not (start <= hour < end if start < end else hour >= start or hour < end)
    except (OSError, ValueError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Wake the agent: print its self and maps, or route to First Breath.")
    parser.add_argument("project_root", type=Path, help="the folder holding _bmad/")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume-setup", action="store_true", help="show unfinished answers after owner consent")
    mode.add_argument("--pulse", action="store_true", help="woken on a schedule with no one at the keyboard")
    parser.add_argument("--raw-offset", type=int, default=0, help="skip this many undistilled files")
    parser.add_argument("--map-offset", type=int, default=0, help="skip this many folders in the memory map")
    args = parser.parse_args()
    if min(args.raw_offset, args.map_offset) < 0:
        parser.error("--raw-offset and --map-offset cannot be negative")
    pulse = args.pulse
    project_root = args.project_root.expanduser().resolve()
    if not project_root.is_dir():
        parser.error(f"not a directory: {args.project_root}")
    sanctum = project_root / "_bmad" / "memory" / SKILL_NAME

    missing = [name for name in IDENTITY_FILES if not (sanctum / name).is_file()]
    born = not missing and (sanctum / "memory" / ".born").is_file()
    if not born and pulse:
        print("MODE: UNBORN")
        print("First Breath is not finished, and it needs your owner. A Pulse does nothing until then: exit.")
        return 0
    if pulse and not pulse_enabled(sanctum / "PULSE.md", datetime.now(UTC)):
        print("MODE: DISABLED")
        return 0
    if args.resume_setup and (missing or born):
        parser.error("--resume-setup needs an initialized agent with unfinished setup")
    if not born and not args.resume_setup:
        print("MODE: FIRST_BREATH")
        if missing and sanctum.is_dir():
            print(f"INCOMPLETE SANCTUM at {sanctum}: missing {', '.join(missing)}")
        elif missing:
            print(f"NO SANCTUM at {sanctum}")
        else:
            print(f"UNFINISHED BIRTH at {sanctum}: your sanctum exists but memory/.born does not.")
        print(f"Follow {SKILL_ROOT / 'references' / 'first-breath.md'} starting with consent.")
        emit_capabilities(None)
        return 0

    try:
        identity_texts = [
            (name, (sanctum / name).read_text(encoding="utf-8-sig", errors="replace").rstrip())
            for name in IDENTITY_FILES
        ]
    except OSError as exc:
        print(f"Cannot read required identity file in {sanctum}: {exc}", file=sys.stderr)
        return 1
    mode_name = "FIRST_BREATH" if not born else "PULSE" if pulse else "WAKING"
    print(f"MODE: {mode_name}")
    print(f"Sanctum: {sanctum}")
    for name, text in identity_texts:
        print(f"\n===== {name} =====")
        print(text)
    emit_capabilities(sanctum)
    if (pulse or args.resume_setup) and (sanctum / "PULSE.md").is_file():
        emit(sanctum / "PULSE.md")
    if args.resume_setup:
        emit_open_questions(sanctum)
        return 0
    emit_map(sanctum, args.raw_offset, args.map_offset)
    emit_dominion(project_root)
    emit_lost_name(sanctum, project_root)
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
