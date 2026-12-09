#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Verify that diagram visual edits keep their plain-text `.txt` sidecars in sync.

Catches PR/commit diffs that:
- Add a diagram under `docs-site/src/diagrams/<name>.svg` without adding `<name>.txt`
- Change semantic text (`<title>`, `<desc>`, or `<text>` elements) in an existing
  `docs-site/src/diagrams/<name>.svg` without updating `<name>.txt`
- Replace an informative raster image in `docs/images/` or `docs-site/public/img/`
  that has a matching `<name>.txt` sidecar (and is not an export of a `src/diagrams/` SVG)
  without updating `<name>.txt`

Pure layout, coordinate, or styling tweaks inside an SVG whose `<title>`, `<desc>`, and
`<text>` labels are unchanged do not trigger this check.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)
from _common import reconfigure_stdio  # noqa: E402
from check_help_freshness import (  # noqa: E402
    _git_name_status,
    _parse_file_specs,
    _resolve_diff_refs,
)

DIAGRAMS_PREFIX = "docs-site/src/diagrams/"
IMAGE_SIDECAR_PREFIXES = ("docs/images/", "docs-site/public/img/")
RASTER_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
SEMANTIC_SVG_TAGS = {"title", "desc", "text"}


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def extract_svg_semantic_tokens(svg_text: str) -> list[tuple[str, str]] | None:
    """Return normalized `(tag, text)` pairs for `<title>`, `<desc>`, and `<text>` elements.

    Returns `None` if the SVG cannot be parsed as XML so callers fail safe.
    """
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return None

    tokens: list[tuple[str, str]] = []
    for elem in root.iter():
        tag = _local_tag(elem.tag)
        if tag in SEMANTIC_SVG_TAGS:
            text = " ".join("".join(elem.itertext()).split())
            if text:
                tokens.append((tag, text))
    return tokens


def _read_text_snapshot(repo_root: Path, rel_path: str, ref: str | None) -> str | None:
    if ref is None:
        target = repo_root / rel_path
        if not target.is_file():
            return None
        try:
            return target.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            return None
    spec = f":{rel_path}" if ref == ":0" else f"{ref}:{rel_path}"
    res = subprocess.run(
        ["git", "show", spec], cwd=repo_root, capture_output=True, text=True, encoding="utf-8-sig", check=False
    )
    if res.returncode != 0:
        return None
    return res.stdout


def svg_semantics_changed(repo_root: Path, rel_path: str, base_snapshot: str | None, head_snapshot: str | None) -> bool:
    """Return True when an SVG's `<title>`, `<desc>`, or `<text>` labels changed."""
    base_svg = _read_text_snapshot(repo_root, rel_path, base_snapshot)
    head_svg = _read_text_snapshot(repo_root, rel_path, head_snapshot)
    if base_svg is None or head_svg is None:
        return True
    base_tokens = extract_svg_semantic_tokens(base_svg)
    head_tokens = extract_svg_semantic_tokens(head_svg)
    if base_tokens is None or head_tokens is None:
        return True
    return base_tokens != head_tokens


def check_diagram_freshness(
    repo_root: Path,
    entries: list[tuple[str, str]],
    *,
    svg_change_checker=None,
) -> list[str]:
    """Return human-readable violation strings for stale diagram/image `.txt` sidecars."""
    changed_by_path: dict[str, str] = {}
    for status, path in entries:
        changed_by_path[path] = status

    problems: list[str] = []

    for status, path in entries:
        if status not in {"A", "M"}:
            continue

        # 1. Hand-authored SVG diagrams under docs-site/src/diagrams/
        if path.startswith(DIAGRAMS_PREFIX) and path.endswith(".svg"):
            sidecar = f"{path[:-4]}.txt"
            if changed_by_path.get(sidecar) in {"A", "M"}:
                continue
            if status == "A" or svg_change_checker is None or svg_change_checker(path, status):
                problems.append(
                    f"Diagram `{path}` changed semantic text without updating `{sidecar}` "
                    f"(keep the plain-text sidecar in sync for AI agents and screen readers)."
                )
            continue

        # 2. Standalone raster images with an existing `.txt` sidecar (not exported from src/diagrams/)
        if any(path.startswith(prefix) for prefix in IMAGE_SIDECAR_PREFIXES):
            p = Path(path)
            if p.suffix.lower() not in RASTER_SUFFIXES:
                continue
            sidecar = str(p.with_suffix(".txt")).replace("\\", "/")
            if not (repo_root / sidecar).is_file():
                continue
            # If a matching source SVG exists in docs-site/src/diagrams/, that SVG owns the sidecar.
            if (repo_root / f"{DIAGRAMS_PREFIX}{p.stem}.svg").is_file():
                continue
            if changed_by_path.get(sidecar) not in {"A", "M"}:
                problems.append(
                    f"Image `{path}` changed without updating its sidecar `{sidecar}` "
                    f"(verify the plain-text description still matches the image)."
                )

    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", default=None, help="Repository root (defaults to script's repo root)")
    parser.add_argument("--base-ref", default=None, help="Git base ref for diff (e.g. origin/dev)")
    parser.add_argument("--staged", action="store_true", help="Inspect staged changes (`git diff --cached`)")
    parser.add_argument(
        "--working-tree",
        action="store_true",
        help="With `--base-ref`, diff merge-base against the working tree instead of `...HEAD`",
    )
    parser.add_argument("--files", nargs="*", help="Explicit changed files (optionally prefixed with A:/M:/D:)")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON result")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[1]

    if args.files is not None:
        entries = _parse_file_specs(args.files)
        svg_change_checker = lambda _path, _status: True  # noqa: E731
    else:
        try:
            entries = _git_name_status(
                repo_root, base_ref=args.base_ref, staged=args.staged, working_tree=args.working_tree
            )
            base_snapshot, head_snapshot = _resolve_diff_refs(
                repo_root, base_ref=args.base_ref, staged=args.staged, working_tree=args.working_tree
            )
        except RuntimeError as exc:
            print(f"check_diagram_freshness error: {exc}", file=sys.stderr)
            return 2

        def svg_change_checker(path: str, status: str) -> bool:
            if status == "A":
                return True
            return svg_semantics_changed(repo_root, path, base_snapshot, head_snapshot)

    problems = check_diagram_freshness(repo_root, entries, svg_change_checker=svg_change_checker)
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
    elif problems:
        print("Diagram sidecar freshness check failed:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
    else:
        print("Diagram sidecar freshness check passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    reconfigure_stdio()
    raise SystemExit(main())
