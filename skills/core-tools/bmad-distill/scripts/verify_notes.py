#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7", "markdown-it-py>=3,<5"]
# ///
"""Check saved Distill notes, their metadata and their local Markdown citations."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import EXTRACT, MEDIA  # noqa: E402
from set_frontmatter import provenance, read_note  # noqa: E402

MARKDOWN = MarkdownIt("commonmark")
POINT = re.compile(r"^\*\*\d+\.\d+\*\*(?:\s|$)")
LINES = re.compile(r"L(\d+)(?:-L(\d+))?")
BROKEN = re.compile(r"\]\(<[^>\n]+>#L\d+")


def permanent(path, forbidden):
    if any(path.is_relative_to(root) for root in forbidden):
        raise ValueError(f"temporary_path {path}")
    return path


def originals(note, seen, forbidden):
    fields = seen[note]
    if "notes" in fields:
        for child in fields["notes"]:
            yield from originals(permanent((note.parent / child).resolve(), forbidden), seen, forbidden)
    else:
        for source in fields.get("sources", [fields.get("source")]):
            if source.lower().startswith(("https://", "http://")):
                yield source
            else:
                yield permanent((note.parent / source).resolve(), forbidden)


def check_target(note, href, counts, forbidden):
    url = urlsplit(href)
    if url.scheme in ("http", "https", "mailto"):
        return None
    path = Path(unquote(url.path))
    if url.scheme or url.netloc or path.is_absolute():
        raise ValueError("non_relative_path")
    if not url.path:
        return None
    target = permanent((note.parent / path).resolve(strict=True), forbidden)
    if url.fragment.startswith("L") and re.match(r"L(?:\d|$|[-+])", url.fragment):
        match = LINES.fullmatch(url.fragment)
        if not match:
            raise ValueError("invalid_line_anchor")
        start, end = int(match[1]), int(match[2] or match[1])
        if start < 1 or end < start:
            raise ValueError("invalid_line_range")
        if target.suffix.lower() in EXTRACT | MEDIA:
            raise ValueError("non_text_line_anchor")
        if target not in counts:
            with target.open(encoding="utf-8-sig") as file:
                counts[target] = sum(1 for _ in file)
        if end > counts[target]:
            raise ValueError(f"line_out_of_range (available {counts[target]})")
    return target if target.is_file() else None


def verify(note: Path, forbidden=(), seen=None, counts=None, selected=None):
    errors = []
    result = {"note": str(note), "citations": 0, "points": 0, "unsettled": 0, "errors": errors}
    if counts is None:
        counts = {}
    try:
        if seen is None:
            seen = {}
        forbidden = tuple(p.resolve() for p in forbidden)
        provenance(note, set(), seen)
        sources = set(originals(note.resolve(), seen, forbidden))
        folders = [p for p in sources if isinstance(p, Path) and p.is_dir()]
        remote = any(isinstance(p, str) for p in sources)
        _, body = read_note(note)
        text = note.read_text(encoding="utf-8-sig")
        offset = text.count("\n") - body.count("\n")
        result["body_bytes"] = len(body.encode())
        for path in forbidden:
            if any(spelling in unquote(text) for spelling in (str(path), path.as_posix())):
                errors.append({"code": "temporary_path", "target": str(path)})
        lines = body.splitlines()
        for token in MARKDOWN.parse(body):
            if not token.map:
                continue
            first, after = token.map
            line = offset + first + 1
            if token.type == "fence":
                closing = lines[after - 1].strip()
                if after == first + 1 or len(closing) < len(token.markup) or closing.strip(token.markup[0]):
                    errors.append({"line": line, "code": "unclosed_fence"})
            if token.type != "inline":
                continue
            cited = False
            visible = ""
            for child in token.children or []:
                if child.type in ("text", "html_inline"):
                    visible += child.content
                if child.type not in ("link_open", "image"):
                    continue
                href = child.attrs["href" if child.type == "link_open" else "src"]
                try:
                    target = check_target(note, href, counts, forbidden)
                    if not target or child.type != "link_open":
                        continue
                    if selected is not None:
                        supported = str(target) in selected
                    else:
                        supported = remote or target in sources or any(target.is_relative_to(p) for p in folders)
                    if supported:
                        result["citations"] += 1
                        cited = True
                except (OSError, ValueError, RuntimeError) as exc:
                    errors.append(
                        {
                            "line": line,
                            "code": "missing_target" if isinstance(exc, FileNotFoundError) else str(exc),
                            "target": href,
                        }
                    )
            result["unsettled"] += visible.count("Unsettled:")
            if BROKEN.search(visible):
                errors.append({"line": line, "code": "malformed_citation"})
            if POINT.match(token.content):
                result["points"] += 1
                if not cited:
                    errors.append({"line": line, "code": "uncited_point"})
        if not result["points"]:
            errors.append({"code": "no_numbered_points"})
    except (OSError, ValueError, RuntimeError) as exc:
        errors.append({"code": "invalid_note", "detail": str(exc)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notes", type=Path, nargs="+", help="Markdown notes or folders containing only notes")
    parser.add_argument(
        "--temporary", type=Path, action="append", default=[], help="forbidden extraction path or folder"
    )
    args = parser.parse_args()
    paths = dict.fromkeys(p for item in args.notes for p in (sorted(item.rglob("*.md")) if item.is_dir() else [item]))
    if not paths:
        parser.error("no notes found")
    seen, counts = {}, {}
    results = [verify(p, args.temporary, seen, counts) for p in paths]
    ok = all(not r["errors"] for r in results)
    totals = {k: sum(r.get(k, 0) for r in results) for k in ("body_bytes", "points", "citations", "unsettled")}
    print(json.dumps({"ok": ok, **totals, "notes": results}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors=sys.stdout.errors)
    sys.stderr.reconfigure(encoding="utf-8", errors=sys.stderr.errors)
    sys.exit(main())
