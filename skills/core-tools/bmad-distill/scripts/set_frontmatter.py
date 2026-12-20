#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Set a distilled note's metadata without rewriting its Markdown body."""

import argparse
import os
import re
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


def references(fields: dict, key: str, path: Path) -> list[str]:
    values = fields[key]
    if key == "source":
        values = [values]
    if not isinstance(values, list) or not values or any(not isinstance(x, str) or not x.strip() for x in values):
        raise ValueError(f"missing or invalid {key} in {path}")
    return values


def read_note(path: Path) -> tuple[dict, str]:
    header, body = frontmatter.split(path.read_text(encoding="utf-8"))
    fields = frontmatter.load(header)
    if not all(isinstance(fields.get(k), str) and fields[k].strip() for k in ("title", "description", "distilled")):
        raise ValueError(f"missing or invalid title, description or distilled date in {path}")
    date.fromisoformat(fields["distilled"])
    if ("source" in fields) == ("sources" in fields or "notes" in fields):
        raise ValueError(f"expected source or combined provenance in {path}")
    return fields, body


def provenance(path: Path, active: set[Path], seen: dict[Path, dict]) -> dict:
    path = path.resolve()
    if path in active:
        raise ValueError(f"circular note reference: {path}")
    if path in seen:
        return seen[path]
    fields, _ = read_note(path)
    for key in ("source", "sources"):
        if key in fields:
            for value in references(fields, key, path):
                if value.lower().startswith(("https://", "http://")):
                    continue
                if Path(value).is_absolute():
                    raise ValueError(f"expected a relative source in {path}")
                source_ref(value, path.parent, path)
                if (path.parent / value).resolve() in active:
                    raise ValueError(f"source would be overwritten: {value}")
    if "notes" in fields:
        names = references(fields, "notes", path)
        if any(Path(name).is_absolute() for name in names):
            raise ValueError(f"expected relative child notes in {path}")
        children = {(path.parent / item).resolve() for item in names}
        if len(children) < 2:
            raise ValueError(f"expected distinct child notes in {path}")
        for child in children:
            provenance(child, active | {path}, seen)
    seen[path] = fields
    return fields


def metadata(args: argparse.Namespace) -> dict:
    fields = {"title": args.title, "description": args.description, "distilled": date.today().isoformat()}
    if args.source is not None:
        sources = list(dict.fromkeys(source_ref(source, Path.cwd(), args.note) for source in args.source))
        if len(sources) > 1:
            if args.source_date:
                raise ValueError("--source-date requires a single source")
            return {**fields, "sources": sources}
        fields["source"] = sources[0]
        if args.source_date:
            fields["source_date"] = args.source_date.isoformat()
        return fields

    children = list(dict.fromkeys(p.resolve() for p in args.source_note))
    if args.source_date or len(children) < 2:
        raise ValueError("a combined note requires at least two distinct --source-note paths and no --source-date")
    seen = {}
    notes = [relative(path, args.note) for path in children]
    headers = [provenance(path, {args.note.resolve()}, seen) for path in children]
    # Keep the existing flat format at the first level. A higher level links only its immediate children.
    if all("source" in header for header in headers):
        sources = (
            source_ref(header["source"], path.parent, args.note) for path, header in zip(children, headers, strict=True)
        )
        fields["sources"] = list(dict.fromkeys(sources))
    return {**fields, "notes": notes}


def defaults(items: list[str]) -> dict:
    extra = {}
    for item in items:
        key, sep, value = item.partition("=")
        if (
            not sep
            or not re.fullmatch(r"[a-zA-Z_][\w-]*", key)
            or key in {"title", "description", "distilled", "source", "source_date", "sources", "notes"}
        ):
            raise ValueError(f"expected a non-reserved field=value: {item}")
        extra[key] = value
    return extra


def update(note: Path, fields: dict, extra: dict | None = None) -> None:
    # Only lists get the shared serializer's inline style. Tuples emit ordinary block sequences.
    fields = {k: tuple(v) if isinstance(v, list) and len(v) > 5 else v for k, v in fields.items()}
    original = note.read_bytes().decode("utf-8")
    bom = "\ufeff" if original.startswith("\ufeff") else ""
    body = original.removeprefix(bom)
    first = body.partition("\n")[0]
    newline = "\r\n" if first.endswith("\r") else "\n"
    if first.rstrip() == "---":
        header, body = frontmatter.split(body)
        existing = frontmatter.load(header)
        fields.update({k: v for k, v in (extra or {}).items() if k not in existing})
        remove = tuple(key for key in ("source", "source_date", "sources", "notes") if key not in fields)
        header = frontmatter.set_fields(header.replace("\r\n", "\n"), fields, remove)
        block = f"---\n{header}---\n"
    else:
        block = frontmatter.dump({**fields, **(extra or {})}, flow_lists=True)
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
    parser.add_argument("--default", action="append", default=[], help="add KEY=VALUE only if missing")
    args = parser.parse_args()
    try:
        update(args.note, metadata(args), defaults(args.default))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    main()
