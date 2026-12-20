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
from functools import lru_cache
from itertools import islice
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import EXTRACT, MEDIA  # noqa: E402
from set_frontmatter import provenance, read_note  # noqa: E402

MARKDOWN = MarkdownIt("commonmark")
BLOCKS = MarkdownIt("commonmark").disable("inline")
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


def source_lines(path, start=1, end=None):
    with path.open(encoding="utf-8-sig") as stream:
        return [line.rstrip("\n") for line in islice(stream, start - 1, end)]


LAYOUT = re.compile(r"[-=*_`~]{3,}|\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?")


def read_source(path):
    lines = source_lines(path)
    headings = None
    if path.suffix.lower() in {".md", ".mdx", ".markdown"}:
        # Parse the original so a citation can start or end inside a heading or fenced block.
        headings = set()
        for token in BLOCKS.parse("\n".join(lines)):
            if token.type == "heading_open":
                headings.update(range(*token.map))
    return lines, headings


def check_target(note, href, read_original, forbidden):
    url = urlsplit(href)
    if url.scheme in ("http", "https", "mailto"):
        return None, None
    path = Path(unquote(url.path))
    if url.scheme or url.netloc or path.is_absolute():
        raise ValueError("non_relative_path")
    if not url.path:
        return None, None
    target = permanent((note.parent / path).resolve(strict=True), forbidden)
    passage = None
    if url.fragment.startswith("L") and re.match(r"L(?:\d|$|[-+])", url.fragment):
        match = LINES.fullmatch(url.fragment)
        if not match:
            raise ValueError("invalid_line_anchor")
        start, end = int(match[1]), int(match[2] or match[1])
        if start < 1 or end < start:
            raise ValueError("invalid_line_range")
        if target.suffix.lower() in EXTRACT | MEDIA:
            raise ValueError("non_text_line_anchor")
        lines, headings = read_original(target)
        if end > len(lines):
            raise ValueError(f"line_out_of_range (available {len(lines)})")
        passage = lines[start - 1 : end]
        if not any(line.strip() for line in passage):
            raise ValueError("empty_passage")
        if headings is not None and all(
            index in headings or LAYOUT.fullmatch(line.strip())
            for index, line in enumerate(passage, start - 1)
            if line.strip()
        ):
            raise ValueError("layout_only")
    return (target if target.is_file() else None), passage


def verify(note: Path, forbidden=(), seen=None, selected=None, evidence=False):
    errors = []
    result = {"note": str(note), "citations": 0, "points": 0, "unsettled": 0, "errors": errors}
    read_original = lru_cache(maxsize=4)(read_source)
    if evidence:
        result["evidence"] = []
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
            is_point = POINT.match(token.content)
            citations = []
            visible = ""
            for child in token.children or []:
                if child.type in ("text", "html_inline"):
                    visible += child.content
                if child.type not in ("link_open", "image"):
                    continue
                href = child.attrs["href" if child.type == "link_open" else "src"]
                try:
                    target, passage = check_target(note, href, read_original, forbidden)
                    if not target or child.type != "link_open":
                        continue
                    if selected is not None:
                        supported = str(target) in selected
                    else:
                        supported = remote or target in sources or any(target.is_relative_to(p) for p in folders)
                    if not supported:
                        continue
                    if passage is None and target.suffix.lower() not in EXTRACT | MEDIA:
                        if is_point:
                            raise ValueError("missing_line_anchor")
                        continue
                    result["citations"] += 1
                    citations.append({"target": href, "passage": passage})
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
            if is_point:
                result["points"] += 1
                if evidence:
                    result["evidence"].append({"line": line, "point": token.content, "citations": citations})
                if not citations:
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--numbered", action="store_true", help="show original line numbers for a text file")
    mode.add_argument("--evidence", action="store_true", help="show each point with its cited source lines")
    parser.add_argument("--lines", type=int, nargs=2, metavar=("FIRST", "LAST"), help="inclusive slice for --numbered")
    args = parser.parse_args()
    if args.numbered:
        start, end = args.lines or (1, None)
        if len(args.notes) != 1 or start < 1 or (end is not None and end < start):
            parser.error("expected one source and a valid line range")
        try:
            lines = source_lines(args.notes[0], start, end)
        except (OSError, ValueError, OverflowError) as exc:
            parser.error(str(exc))
        print(json.dumps({f"L{i}": line for i, line in enumerate(lines, start)}, ensure_ascii=False))
        return 0
    if args.lines:
        parser.error("--lines requires --numbered")
    paths = dict.fromkeys(p for item in args.notes for p in (sorted(item.rglob("*.md")) if item.is_dir() else [item]))
    if not paths:
        parser.error("no notes found")
    seen = {}
    results = [verify(p, args.temporary, seen, evidence=args.evidence) for p in paths]
    ok = all(not r["errors"] for r in results)
    totals = {k: sum(r.get(k, 0) for r in results) for k in ("body_bytes", "points", "citations", "unsettled")}
    print(json.dumps({"ok": ok, **totals, "notes": results}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors=sys.stdout.errors)
    sys.stderr.reconfigure(encoding="utf-8", errors=sys.stderr.errors)
    sys.exit(main())
