#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Report Markdown structure, including open work outside the expected outline.

The report measures the file only. It never advances a conversation or starts a review.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402

SECTION = re.compile(r"^ {0,3}##[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
ATX = re.compile(r"^ {0,3}#{1,6}(?:[ \t]|$)")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
OPEN = re.compile(r"<!--[ \t]*open(?:[ \t]*:([^\n]*?))?[ \t]*-->")
OMITTED = re.compile(r"<!--\s*settled out\s*:[^\n]*?-->")
TOC = "table-of-contents"


def markdown(text: str, source: str) -> tuple[dict, str]:
    """Accept plain Markdown. Once a frontmatter fence opens, require valid metadata."""
    text = text.removeprefix("\ufeff")
    if not re.match(r"^---[ \t]*(?:\r?\n|$)", text):
        return {}, text
    try:
        header, body = frontmatter.split(text)
        return frontmatter.load(header), body
    except ValueError as exc:
        raise ValueError(f"{source}: fix frontmatter: {exc}") from exc


def names(meta: dict, key: str) -> list[str]:
    values = meta.get(key, [])
    if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError(f"{key} must be a list of nonempty names")
    return [v.strip() for v in values]


def section_id(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def structure(body: str, order: list[str], *, authoring: bool = False) -> dict:
    """Keep extra headings, merge repeated IDs and count markers even before the first H2."""
    headings, opened, omissions = {}, set(), []
    current, fence, comment = "", "", False
    markers, content = [], False
    for line in body.splitlines():
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and line.strip() == marker[1]:
                fence = ""
            elif line.strip() and current != TOC:
                content = True
            continue
        if comment:
            comment = "-->" not in line
            continue
        if marker:
            fence = marker[1]
            continue
        if "<!--" in line and "`" in line:
            line = CODE_SPAN.sub(lambda span: span[0].replace("<!--", "&lt;!--"), line)
        heading = SECTION.match(line)
        if heading:
            title = OMITTED.sub("", OPEN.sub("", heading[1])).strip()
            current = section_id(title)
            if current != TOC:
                headings.setdefault(current, title)
        if found := OPEN.findall(line):
            markers.extend(label.strip() for label in found)
            if current in headings:
                opened.add(current)
        if OMITTED.search(line):
            omissions.append(headings.get(current, current))
        if heading:
            continue
        if line.lstrip().startswith("<!--"):
            comment = "-->" not in line
        if current != TOC and not ATX.match(line) and not line.lstrip().startswith("<!--") and line.strip():
            content = True

    if authoring:
        # Headings belong to the future participant's experience, not the author.
        return {
            "open": [label for label in markers if label],
            "unnamed": markers.count(""),
            "open_markers": len(markers),
            "omissions": omissions,
        }
    order = [name for name in order if name != TOC] or list(headings)
    extra = [i for i in headings if i not in order]
    missing = [i for i in order if i not in headings]
    sequence = order + extra
    pending = [i for i in sequence if i in opened or i in missing]
    return {
        "content": "empty" if not content else "sections" if headings else "unsectioned",
        "total": len(sequence),
        "settled": len(sequence) - len(pending),
        "open": [headings.get(i, i) for i in pending],
        "place": sequence.index(pending[0]) + 1 if pending else None,
        "open_markers": len(markers),
        "omissions": omissions,
        "missing": missing,
        "extra": [headings[i] for i in extra],
    }


def companion_names(meta: dict, primary: str) -> list[str]:
    tid = meta.get("template", "")
    if not isinstance(tid, str):
        raise ValueError("template must be an ID")
    slug = Path(primary).stem.removeprefix(tid + "-") if tid else Path(primary).stem
    return [name.replace("{id}", tid).replace("{slug}", slug) for name in names(meta, "companions")]


def progress(document: str, template: str = "", doc_path: Path | None = None, *, authoring: bool = False) -> dict:
    _, body = markdown(document, str(doc_path or "document"))
    if authoring:
        return structure(body, [], authoring=True)
    fields, _ = markdown(template, "template")
    order = names(fields, "facilitation_order")
    if "facilitation_order" in fields and (not order or len(order) != len(set(order))):
        raise ValueError("facilitation_order needs distinct section IDs")
    report = structure(body, order)
    if doc_path and "companions" in fields:
        expected = companion_names(fields, doc_path.name)
        if any(not (doc_path.parent / n).resolve().is_relative_to(doc_path.parent.resolve()) for n in expected):
            raise ValueError("companions must stay in the document folder")
        present = [n for n in expected if (doc_path.parent / n).is_file()]
        report["companions"] = {
            "expected": expected,
            "present": present,
            "missing": [n for n in expected if n not in present],
        }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, help="optional project folder")
    parser.add_argument(
        "--authoring", action="store_true", help="report unfinished author decisions, ignoring the future outline"
    )
    parser.add_argument("document", type=Path)
    parser.add_argument("template", type=Path, nargs="?", help="effective Markdown outline, if applicable")
    args = parser.parse_args(argv)
    try:
        texts = []
        for path in (args.document, args.template):
            if path:
                try:
                    texts.append(path.read_text(encoding="utf-8-sig"))
                except UnicodeError as exc:
                    raise ValueError(f"{path}: expected UTF-8: {exc}") from exc
        print(
            json.dumps(progress(*texts, doc_path=args.document, authoring=args.authoring), indent=2, ensure_ascii=False)
        )
        return 0
    except (ValueError, OSError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.exit(main())
