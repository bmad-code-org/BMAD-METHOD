#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Shared rubric files: open a session grading, and complete a grader's grading.json.

A rubric file is YAML (or JSON) with a top-level `rubric` list. Each entry is a sentence, or a
mapping whose `text` is the sentence; its other fields are ignored.

Usage:
  uv run rubric.py open RUBRIC --output-dir DIR
      Make a new run folder holding case.json: the checks, with the rubric file's path and
      sha256. Prints {"run_dir", "grading_path", "rubric", "rubric_from"}.

  uv run rubric.py complete CASE_DIR
      Compare CASE_DIR/grading.json with the checks in CASE_DIR/case.json, rewrite its
      `summary`, record `rubric_from`, and print both. A check with no verdict is listed as
      ungraded.

Exit 0 on success, 1 when a check is ungraded, 2 on a missing or unreadable file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import frontmatter
from eval_common import make_run_dir, read_json, write_json


def reject_duplicates(checks: list[str], where: str) -> list[str]:
    """The checks as given. ValueError when two share a text, since a verdict is matched to its check by text."""
    repeated = sorted({c for c in checks if isinstance(c, str) and checks.count(c) > 1})
    if repeated:
        raise ValueError(f"{where}: the same check appears more than once: {'; '.join(repeated)}")
    return checks


def load_rubric(path: Path) -> tuple[list[str], dict[str, str]]:
    """The checks of a rubric file and its record, {path, sha256}. ValueError when it cannot be used."""
    try:
        raw = path.read_bytes()
        entries = frontmatter.load(raw.decode("utf-8-sig")).get("rubric")
    except (OSError, ValueError) as e:
        raise ValueError(f"cannot read rubric {path}: {e}") from e
    checks = [e.get("text") if isinstance(e, dict) else e for e in entries] if isinstance(entries, list) else []
    if not checks or not all(isinstance(c, str) and c.strip() for c in checks):
        raise ValueError(f"cannot read rubric {path}: it needs a `rubric` list of sentences, or of entries with `text`")
    checks = reject_duplicates([c.strip() for c in checks], f"cannot read rubric {path}")
    return checks, {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest()}


def open_session(rubric_file: Path, output_dir: Path) -> dict:
    checks, source = load_rubric(rubric_file.resolve())
    _, run_dir = make_run_dir(output_dir, "session")
    case = {"rubric": checks, "rubric_from": source}
    write_json(run_dir / "case.json", case)
    return {"run_dir": str(run_dir), "grading_path": str(run_dir / "grading.json"), **case}


def complete(case_dir: Path) -> dict:
    """Recount grading.json against the checks it was given; only an exact verdict counts."""
    case = read_json(case_dir / "case.json")
    grading = read_json(case_dir / "grading.json")
    expectations = grading.get("expectations") if isinstance(grading, dict) else None
    if not isinstance(expectations, list):
        raise ValueError(f"{case_dir / 'grading.json'} has no `expectations` list")
    verdicts = {
        str(e.get("text", "")).strip(): e["passed"]
        for e in expectations
        if isinstance(e, dict) and "passed" in e and (e["passed"] is None or isinstance(e["passed"], bool))
    }
    checks = [str(c).strip() for c in case.get("rubric", [])]
    graded = [verdicts[c] for c in checks if c in verdicts]
    passed, failed = graded.count(True), graded.count(False)
    grading["summary"] = {
        "passed": passed,
        "failed": failed,
        "not_applicable": graded.count(None),
        "ungraded": [c for c in checks if c not in verdicts],
        "total": len(checks),
        "pass_rate": round(passed / (passed + failed), 4) if passed + failed else None,
    }
    grading["rubric_from"] = case.get("rubric_from")
    write_json(case_dir / "grading.json", grading)
    return {"summary": grading["summary"], "rubric_from": grading["rubric_from"]}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="action", required=True)
    o = sub.add_parser("open", help="make a run folder for grading a finished session")
    o.add_argument("rubric", type=Path)
    o.add_argument("--output-dir", type=Path, required=True)
    c = sub.add_parser("complete", help="recount a grading.json against its checks")
    c.add_argument("case_dir", type=Path)
    args = p.parse_args(argv)
    try:
        out = open_session(args.rubric, args.output_dir) if args.action == "open" else complete(args.case_dir)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 1 if args.action == "complete" and out["summary"]["ungraded"] else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
