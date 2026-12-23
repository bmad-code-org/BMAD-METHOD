#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Set a distilled note's metadata without rewriting its Markdown body."""

import argparse
import os
import stat
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402


def one_line(value: str) -> str:
    value = " ".join(value.split())
    if not value:
        raise argparse.ArgumentTypeError("expected nonempty text")
    return value


def relative(path: Path, note: Path) -> str:
    if not (path.is_file() or path.is_dir()) or path.samefile(note):
        raise ValueError(f"expected a file or directory distinct from the output note: {path}")
    return Path(os.path.relpath(path, note.parent)).as_posix()


def source_ref(source: str, base: Path, note: Path) -> str:
    if source.lower().startswith(("https://", "http://")):
        return source
    return relative(base / source, note)


def metadata(args: argparse.Namespace) -> dict:
    fields = {"title": args.title, "description": args.description, "distilled": date.today().isoformat()}
    if args.source is not None:
        sources = [source_ref(source, Path.cwd(), args.note) for source in args.source]
        if len(sources) > 1:
            if args.source_date:
                raise ValueError("--source-date requires a single source")
            return {**fields, "sources": sources}
        fields["source"] = sources[0]
        if args.source_date:
            fields["source_date"] = args.source_date.isoformat()
        return fields

    if args.source_date or len(args.source_note) < 2:
        raise ValueError("a combined note requires at least two --source-note paths and no --source-date")
    sources, notes = [], []
    for path in args.source_note:
        notes.append(relative(path, args.note))
        header, _ = frontmatter.split(path.read_text(encoding="utf-8"))
        child = frontmatter.load(header)
        refs = [child["source"]] if "source" in child else child.get("sources")
        if not isinstance(refs, list) or not refs or any(not isinstance(s, str) or not s.strip() for s in refs):
            raise ValueError(f"missing or invalid source or sources in {path}")
        sources.extend(source_ref(s, path.parent, args.note) for s in refs)
    return {**fields, "sources": list(dict.fromkeys(sources)), "notes": notes}


def update(note: Path, fields: dict) -> None:
    # The shared serializer writes tuples as block sequences, keeping long lists readable.
    fields = {k: tuple(v) if isinstance(v, list) and len(v) > 5 else v for k, v in fields.items()}
    original = note.read_bytes().decode("utf-8")
    bom = "\ufeff" if original.startswith("\ufeff") else ""
    body = original.removeprefix(bom)
    first = body.partition("\n")[0]
    newline = "\r\n" if first.endswith("\r") else "\n"
    if first.rstrip() == "---":
        header, body = frontmatter.split(body)
        frontmatter.load(header)
        remove = tuple(key for key in ("source", "source_date", "sources", "notes") if key not in fields)
        header = frontmatter.set_fields(header.replace("\r\n", "\n"), fields, remove)
        block = f"---\n{header}---\n"
    else:
        block = frontmatter.dump(fields, flow_lists=True)
    updated = bom + block.replace("\n", newline) + body
    if updated == original:
        return

    mode = stat.S_IMODE(note.stat().st_mode)
    fd, name = tempfile.mkstemp(dir=note.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(updated.encode("utf-8"))
        tmp.chmod(mode)
        tmp.replace(note)
    finally:
        tmp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("note", type=Path, help="existing Markdown note")
    parser.add_argument("--title", required=True, type=one_line)
    parser.add_argument("--description", required=True, type=one_line)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--source", action="append", help="repeat for each source file, directory or URL")
    inputs.add_argument("--source-note", action="append", type=Path, help="repeat for each note being combined")
    parser.add_argument("--source-date", type=date.fromisoformat, help="date of a single source (YYYY-MM-DD)")
    args = parser.parse_args()
    try:
        update(args.note, metadata(args))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    main()
