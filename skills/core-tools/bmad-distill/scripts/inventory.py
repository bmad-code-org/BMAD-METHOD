#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Inventory selected originals. Patterns match a basename or a root-relative path (fnmatch)."""

import argparse
import hashlib
import json
import os
import sys
from fnmatch import fnmatchcase
from pathlib import Path

INTERNAL = {".git", ".distill", ".source", "__pycache__", "node_modules", ".venv", "_bmad"}
EXTRACT = {".pdf", ".doc", ".docx", ".pptx", ".odt", ".epub", ".html", ".htm", ".rtf", ".xlsx"}
MEDIA = {".mp3", ".wav", ".m4a", ".mp4", ".mov", ".jpg", ".jpeg", ".gif", ".png", ".webp", ".zip", ".gz"}


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def matches(relative: Path, patterns: list[str]) -> bool:
    return any(fnmatchcase(relative.as_posix() if "/" in pattern else relative.name, pattern) for pattern in patterns)


def inspect(path: Path, text: Path | None) -> dict:
    if text is None and path.suffix.lower() in EXTRACT:
        return {"kind": "extract"}
    if text is None and path.suffix.lower() in MEDIA:
        return {"kind": "attachment"}
    data = (text or path).read_bytes()
    if b"\0" in data:
        if text:
            raise ValueError("binary extraction")
        return {"kind": "attachment"}
    decoded = data.decode("utf-8-sig")
    if not decoded.strip():
        raise ValueError("empty text")
    entry = {
        "kind": "text",
        "bytes": len(data),
        "lines": len(decoded.splitlines()),
        "digest": hashlib.sha256(data).hexdigest(),
    }
    if text:
        entry.update(original_digest=digest(path), extracted=str(text))
    return entry


def inventory(roots, include, exclude, outputs, extracts):
    sources, skipped, excluded, attachments = [], [], [], []
    seen = set()

    def error(exc):
        skipped.append({"path": str(exc.filename), "reason": str(exc)})

    def add(path, root):
        try:
            real = path.resolve(strict=True)
            rel = path.relative_to(root) if root != path else Path(path.name)
            if (include and not matches(rel, include)) or matches(rel, exclude) or real in outputs:
                excluded.append(str(path))
                return
            if real in seen:
                return
            seen.add(real)
            if not real.is_file():
                raise ValueError("not a regular file")
            info = inspect(real, extracts.get(real))
            if info["kind"] == "attachment":
                attachments.append(str(real))
            else:
                sources.append({"path": str(real), "root": str(root), **info})
        except (OSError, ValueError, RuntimeError) as exc:
            skipped.append({"path": str(path), "reason": str(exc)})

    for root in roots:
        if not root.is_dir():
            add(root, root)
            continue
        for directory, dirs, files in os.walk(root, onerror=error):
            base = Path(directory)
            dirs[:] = sorted(
                d
                for d in dirs
                if d not in INTERNAL and base / d not in outputs and not matches((base / d).relative_to(root), exclude)
            )
            for name in sorted(files):
                if not name.startswith("."):
                    add(base / name, root)
    return {
        "roots": list(map(str, roots)),
        "include": include,
        "exclude": exclude,
        "outputs": list(map(str, sorted(outputs))),
        "sources": sources,
        "skipped": skipped,
        "excluded": excluded,
        "attachments": attachments,
        "text_bytes": sum(s.get("bytes", 0) for s in sources),
        "pending_extraction": sum(s["kind"] == "extract" for s in sources),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    for name in ("include", "exclude", "output"):
        parser.add_argument("--" + name, action="append", default=[])
    parser.add_argument("--text", nargs=2, action="append", default=[], type=Path, metavar=("ORIGINAL", "EXTRACTION"))
    parser.add_argument(
        "--origin",
        nargs=2,
        action="append",
        default=[],
        metavar=("COPY", "ORIGINAL"),
        help="remember an external original or URL for a local copy",
    )
    parser.add_argument("--resume", type=Path, help="exclude current and former note paths from a collection")
    parser.add_argument("--reset-filters", action="store_true", help="discard saved include and exclude patterns")
    parser.add_argument("--save", type=Path, help="write full inventory to a new scratch file and print totals")
    args = parser.parse_args()
    try:
        origins = {}
        if args.resume:
            state = json.loads(args.resume.read_text(encoding="utf-8-sig"))
            selection = state["selection"]
            args.output.extend(selection["outputs"])
            if not args.reset_filters:
                args.include = args.include or selection["include"]
                args.exclude = args.exclude or selection["exclude"]
            origins.update(selection["origins"])
        result = inventory(
            [p.resolve() for p in args.paths],
            args.include,
            args.exclude,
            {Path(p).resolve() for p in args.output},
            {p.resolve(): t.resolve() for p, t in args.text},
        )
        origins.update({str(Path(copy).resolve()): original for copy, original in args.origin})
        result["origins"] = {k: v for k, v in origins.items() if k in result["roots"]}
        if args.save:
            with args.save.open("x", encoding="utf-8", newline="\n") as file:
                json.dump(result, file, ensure_ascii=False)
            files = result.pop("sources")
            result["source_count"] = len(files)
            result["needs_extraction"] = [s["path"] for s in files if s["kind"] == "extract"]
        print(json.dumps(result))
        if not result["text_bytes"] and not result["pending_extraction"]:
            parser.error("no readable sources")
    except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors=sys.stdout.errors)
    sys.stderr.reconfigure(encoding="utf-8", errors=sys.stderr.errors)
    sys.exit(main())
