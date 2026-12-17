#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Advisory linter for BMad specifications and tickets checking EARS patterns and pragmatic ASD-STE100 compliance."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
_HERE = Path(__file__).resolve()
sys.path.insert(0, str(_HERE.parent))
if len(_HERE.parents) > 2:
    sys.path.append(str(_HERE.parents[2] / "scripts"))

import frontmatter  # noqa: E402

SKIP_NAMES = {".memlog.md", "plan.md"}
SKIP_SUFFIXES = ("-plan.md", "-retrospective.md")
SKIP_PREFIXES = ("plan-", "review-")
TICKET_TYPES = {"story", "bug", "spike", "epic"}
RECEIPT_KEYS = ("ticket", "baseline_revision", "review", "interactive", "mode")
SKIP_TEMPLATES = {"prfaq", "pitch", "narrative", "brief", "brand-identity"}

FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
FENCE_CLOSE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})[ \t]*$")
FM_OPEN_RE = re.compile(r"^---[ \t]*(?:\r?\n|\Z)")
HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*$")
LIST_ITEM_RE = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(.+)$")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MD_LINK_TARGET_RE = re.compile(r"(\[[^\]\n]+\])\([^)\n]+\)")
URL_RE = re.compile(r"https?://\S+")
TABLE_SEP_RE = re.compile(r"^\|[\s:\-|]+\|?$")

SPEC_SECTIONS = {
    "requirements",
    "invariants",
    "functional requirements",
    "interface requirements",
    "quality requirements",
    "compliance requirements",
}
SKIP_PROSE_SECTIONS = {"references", "microcopy", "microcopy and accessibility"}
NOTES_META_RE = re.compile(
    r"^(?:Assumption|Open[ \t]+question|Unknown|Parked|Decision|Source[ \t]+conflict|Waits[ \t]+on\b|Dropped)\s*:",
    re.I,
)

ID_TOKEN_PATTERN = r"(?:[A-Z][A-Z0-9]{0,5}(?:-[A-Z0-9]+)+|R[0-9]+[A-Za-z]?|(?!E2E\b)E[0-9]+[A-Za-z]?)(?:\.[0-9]+)?"
ID_PREFIX_RE = re.compile(
    rf"^(?:`|\*\*)*{ID_TOKEN_PATTERN}(?:`|\*\*)*"
    r"(?:[ \t]*\([^)]*\))?"
    r"(?:[ \t]*(?:—|--|-)[ \t]*(?:\*\*[^*\n`]+?\*\*:|\*\*[^*\n`]+?:[ \t]*\*\*|[^:\n`]+?:(?:\*\*)*)"
    r"|[ \t]*:[ \t]*(?:\*\*[^*\n`]+?:\*\*|[^:\n`]{1,50}:\*\*)"
    r"|[ \t]*:"
    r"|[ \t]+)(?:\*\*)*"
)
BARE_ID_LINE_RE = re.compile(
    rf"^(?:`|\*\*)*{ID_TOKEN_PATTERN}(?:`|\*\*)*(?:[ \t]*\([^)]*\))?(?:[ \t]*(?:—|--|-)|[ \t]*:)"
)
TABLE_ID_RE = re.compile(rf"^{ID_TOKEN_PATTERN}$")

SHALL_RE = re.compile(r"\bshall\b", re.I)
IF_BEFORE_SHALL_RE = re.compile(r"(?:^|[,;][ \t]*)\bif\b", re.I)
THEN_RE = re.compile(r"\bthen\b", re.I)

VAGUE_QUALIFIER_RE = re.compile(
    r"(?:(?<![-\w])fast(?![-\w])|\b(?:seamlessly|seamless|robust|appropriately|gracefully|user-friendly|intuitively|intuitive|etc|and\s+so\s+on|as\s+needed|as\s+appropriate)\b)",
    re.I,
)
PASSIVE_SHALL_RE = re.compile(
    r"\bshall\s+be\s+(?:created|updated|deleted|removed|saved|sent|displayed|shown|logged|validated|checked|processed|handled|stored|returned|rejected|blocked|notified|triggered|executed|run|written|read|parsed|computed|calculated|rendered|applied|enforced|verified|recorded|persisted)\b",
    re.I,
)


class LintError(Exception):
    pass


def _is_result_receipt(path: Path) -> bool:
    """Return True when a *-result.md file is a build receipt rather than a ticket whose title ends in 'result'."""
    fm = _read_plan_frontmatter(path, strict=False)
    if any(k in fm for k in RECEIPT_KEYS):
        return True
    if str(fm.get("type", "")).strip().lower() in TICKET_TYPES or "covers" in fm or "refined" in fm:
        return False
    stem_source = path.with_name(path.name[: -len("-result.md")] + ".md")
    if stem_source.is_file():
        return True
    return "status" in fm or not fm


def _should_skip_scan_file(path: Path) -> bool:
    name = path.name
    if name in SKIP_NAMES or name.startswith("."):
        return True
    if name.endswith(SKIP_SUFFIXES) or name.startswith(SKIP_PREFIXES):
        return True
    if name.endswith("-result.md") and _is_result_receipt(path):
        return True
    return False


def _collect_files(inputs: list[str]) -> list[Path]:
    """Collect deduplicated Markdown file paths from files and directories."""
    files: list[Path] = []
    seen: set[Path] = set()
    for raw in inputs:
        p = Path(raw)
        if not p.exists():
            raise LintError(f"path does not exist: {raw}")
        if p.is_file():
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                files.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*.md")):
                rel_parts = child.relative_to(p).parts
                if any(part.startswith(".") for part in rel_parts[:-1]) or _should_skip_scan_file(child):
                    continue
                rp = child.resolve()
                if rp not in seen:
                    seen.add(rp)
                    files.append(child)
        else:
            raise LintError(f"unsupported path type: {raw}")
    return files


def _read_plan_frontmatter(plan_path: Path, *, strict: bool) -> dict:
    """Read and parse YAML frontmatter from a sibling plan file."""
    try:
        raw_plan = plan_path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError) as exc:
        if strict:
            raise LintError(f"cannot read {plan_path}: {exc}") from exc
        return {}
    try:
        block, _ = frontmatter.split(raw_plan)
    except ValueError as exc:
        if strict and FM_OPEN_RE.match(raw_plan):
            raise LintError(f"{plan_path}: {exc}") from exc
        return {}
    try:
        return frontmatter.load(block, typed=True)
    except ValueError as exc:
        if strict:
            raise LintError(f"{plan_path}: invalid YAML frontmatter: {exc}") from exc
        return {}


def _plan_status(path: Path, fm: dict) -> str:
    """Return lowercased status from sibling `<stem>-result.md`, `<stem>-plan.md`, or a sibling receipt/plan matching `ticket:`."""
    for suffix in ("-result.md", "-plan.md"):
        receipt_path = path.with_name(f"{path.stem}{suffix}")
        if receipt_path.is_file():
            pfm = _read_plan_frontmatter(receipt_path, strict=True)
            return str(pfm.get("status", "") or "").strip().lower()

    doc_type = str(fm.get("type", "") or "").strip().lower()
    if doc_type in ("story", "spike", "bug") or path.name.startswith(("story-", "spike-", "bug-")):
        match_keys: set[str] = {path.stem}
        raw_id = fm.get("id")
        if raw_id is not None and not isinstance(raw_id, bool) and str(raw_id).strip():
            match_keys.add(str(raw_id).strip())
        for cand in sorted(path.parent.iterdir()):
            if (
                not cand.is_file()
                or cand == path
                or cand.suffix != ".md"
                or not (
                    cand.name.endswith(("-result.md", "-plan.md"))
                    or cand.name.startswith("plan-")
                    or cand.name == "plan.md"
                )
            ):
                continue
            pfm = _read_plan_frontmatter(cand, strict=False)
            raw_ticket = pfm.get("ticket")
            if raw_ticket is not None and not isinstance(raw_ticket, bool) and str(raw_ticket).strip() in match_keys:
                return str(pfm.get("status", "") or "").strip().lower()
    return ""


def _split_table_cells(stripped: str) -> list[str]:
    """Split one Markdown table row on unescaped `|` separators."""
    inner = stripped[1:] if stripped.startswith("|") else stripped
    inner = re.sub(r"(?<!\\)\|$", "", inner)
    return [cell.replace(r"\|", "|").strip() for cell in re.split(r"(?<!\\)\|", inner)]


def _is_continuation_line(nxt: str | None) -> bool:
    """Return True if `nxt` continues the preceding requirement paragraph."""
    if nxt is None:
        return False
    ns = nxt.strip()
    if not ns:
        return False
    is_indented = nxt.startswith("\t") or (len(nxt) - len(nxt.lstrip(" "))) >= 2
    if HEADING_RE.match(ns) or LIST_ITEM_RE.match(nxt) or (not is_indented and BARE_ID_LINE_RE.match(ns)):
        return False
    if ns.startswith(("|", ">", "Verify:")):
        return False
    if ns.startswith("*(") and ns.endswith(")*"):
        return False
    if NOTES_META_RE.match(ns):
        return False
    return True


def _strip_comments_from_line(line: str, in_comment: bool) -> tuple[str, bool]:
    """Strip HTML comment segments from one line while tracking multi-line comment state."""
    out: list[str] = []
    pos = 0
    n = len(line)
    while pos < n:
        if in_comment:
            end = line.find("-->", pos)
            if end == -1:
                return "".join(out), True
            pos = end + 3
            in_comment = False
        else:
            start = line.find("<!--", pos)
            if start == -1:
                out.append(line[pos:])
                break
            out.append(line[pos:start])
            pos = start + 4
            in_comment = True
    return "".join(out), in_comment


def _mask_non_prose_lines(lines: list[str], fm_end_line: int) -> list[str | None]:
    """Return per-line strings with frontmatter, HTML comments, and fenced code blocks masked out,
    preserving exact 0-based indices for 1-based line reporting."""
    masked: list[str | None] = []
    fence_char: str | None = None
    fence_len = 0
    in_comment = False

    for idx, line in enumerate(lines):
        if idx < fm_end_line:
            masked.append(None)
            continue
        if fence_char is not None:
            masked.append(None)
            cm = FENCE_CLOSE_RE.match(line)
            if cm and cm.group(1)[0] == fence_char and len(cm.group(1)) >= fence_len:
                fence_char = None
                fence_len = 0
            continue

        cleaned, in_comment = _strip_comments_from_line(line, in_comment)
        om = FENCE_OPEN_RE.match(cleaned)
        if om:
            tok = om.group(1)
            # Backtick info strings cannot contain backticks in CommonMark.
            if tok[0] != "`" or "`" not in om.group(2):
                fence_char = tok[0]
                fence_len = len(tok)
                masked.append(None)
                continue

        if not cleaned.strip():
            masked.append("")
        else:
            masked.append(cleaned)

    return masked


def _sanitize_for_prose_checks(text: str) -> str:
    """Replace markdown link targets, inline code spans, and URLs so identifiers/filenames do not skew checks."""
    text = MD_LINK_TARGET_RE.sub(r"\1(LINK)", text)
    text = URL_RE.sub("URL", text)
    return INLINE_CODE_RE.sub("CODE", text)


def _strip_req_prefix(line: str) -> str:
    m = LIST_ITEM_RE.match(line)
    inner = m.group(1).strip() if m else line.strip()
    stripped = ID_PREFIX_RE.sub("", inner, count=1).strip()
    stripped = re.sub(r"^(?:\*\*)+[ \t]*", "", stripped).strip()
    return stripped or inner


def _word_count(text: str) -> int:
    tokens = [tok for tok in text.split() if any(ch.isalnum() for ch in tok)]
    return len(tokens)


def _next_non_none_line(masked: list[str | None], start: int) -> str | None:
    for j in range(start, len(masked)):
        val = masked[j]
        if val is not None:
            return val.strip()
    return None


def lint_file(path: Path, max_words: int, *, skip_narrative_templates: bool = True) -> tuple[bool, list[dict]]:
    """Lint one Markdown spec or ticket file. Return (skipped, findings)."""
    try:
        raw = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError) as exc:
        raise LintError(f"cannot read {path}: {exc}") from exc

    fm_end_line = 0
    try:
        block, body = frontmatter.split(raw)
    except ValueError as exc:
        if FM_OPEN_RE.match(raw):
            raise LintError(f"{path}: {exc}") from exc
        fm: dict = {}
    else:
        try:
            fm = frontmatter.load(block, typed=True)
        except ValueError as exc:
            raise LintError(f"{path}: invalid YAML frontmatter: {exc}") from exc
        prefix_len = len(raw) - len(body)
        fm_end_line = len(raw[:prefix_len].splitlines())

    status = str(fm.get("status", "") or "").strip().lower()
    tracker_status = str(fm.get("tracker_status", "") or "").strip().lower()
    if (
        status in ("done", "dropped")
        or tracker_status in ("done", "dropped")
        or _plan_status(path, fm) in ("done", "dropped")
    ):
        return True, []
    doc_type = str(fm.get("type", "") or "").strip().lower()
    active_spec_sections = SPEC_SECTIONS | ({"acceptance criteria"} if doc_type == "bug" else set())
    template_id = str(fm.get("template", "") or "").strip().lower()
    if skip_narrative_templates and template_id in SKIP_TEMPLATES:
        return True, []

    lines = raw.splitlines()
    masked = _mask_non_prose_lines(lines, fm_end_line)
    findings: list[dict] = []
    section = ""
    file_label = path.as_posix()

    def _add(lineno: int, rule: str, message: str) -> None:
        findings.append(
            {
                "file": file_label,
                "line": lineno,
                "rule": rule,
                "severity": "warning",
                "message": message,
            }
        )

    def _check_clause(lineno: int, clause: str) -> None:
        sanitized_clause = _sanitize_for_prose_checks(clause)
        shall_hits = list(SHALL_RE.finditer(sanitized_clause))
        if not shall_hits:
            _add(lineno, "ears-missing-pattern", "requirement line misses EARS 'shall' response")
        else:
            before_shall = sanitized_clause[: shall_hits[0].start()]
            if IF_BEFORE_SHALL_RE.search(before_shall) and not THEN_RE.search(before_shall):
                _add(lineno, "ears-missing-pattern", "EARS IF clause misses THEN before 'shall'")
        if len(shall_hits) > 1:
            _add(lineno, "ears-multiple-shall", "sentence contains multiple 'shall' clauses; split into atomic lines")
        wc = _word_count(sanitized_clause)
        if wc > max_words:
            _add(lineno, "ste-sentence-length", f"requirement clause has {wc} words (max {max_words} under ASD-STE100)")

    def _check_prose(lineno: int, text: str) -> None:
        prose_target = _sanitize_for_prose_checks(text)
        vague = VAGUE_QUALIFIER_RE.search(prose_target)
        if vague:
            _add(lineno, "ste-vague-qualifier", f"vague qualifier '{vague.group(0)}' lacks measurable precision")
        passive = PASSIVE_SHALL_RE.search(prose_target)
        if passive:
            _add(
                lineno,
                "ste-passive-shall",
                f"actorless passive '{passive.group(0)}'; name the acting actor or service",
            )

    idx = 0
    while idx < len(masked):
        line = masked[idx]
        if line is None:
            idx += 1
            continue
        lineno = idx + 1
        stripped = line.strip()
        if not stripped:
            idx += 1
            continue

        hm = HEADING_RE.match(stripped)
        if hm:
            if len(hm.group(1)) <= 2:
                section = hm.group(2).strip().lower()
            idx += 1
            continue

        if section in SKIP_PROSE_SECTIONS:
            idx += 1
            continue
        if stripped.startswith(">") or stripped.startswith("Verify:"):
            idx += 1
            continue
        if stripped.startswith("*(") and stripped.endswith(")*"):
            idx += 1
            continue

        if stripped.startswith("|"):
            if section not in active_spec_sections or TABLE_SEP_RE.match(stripped):
                idx += 1
                continue
            nxt = _next_non_none_line(masked, idx + 1)
            if nxt is not None and TABLE_SEP_RE.match(nxt):
                idx += 1
                continue
            cells = _split_table_cells(stripped)
            if not cells:
                idx += 1
                continue
            tokens = re.sub(r"[`*]", "", cells[0]).strip().split()
            first_clean = tokens[0] if tokens else ""
            if first_clean and TABLE_ID_RE.match(first_clean) and len(cells) >= 2:
                _check_clause(lineno, cells[1])
                _check_prose(lineno, " ".join(cells[1:]))
            idx += 1
            continue

        list_match = LIST_ITEM_RE.match(line)
        is_req_line = section in active_spec_sections and (bool(list_match) or bool(BARE_ID_LINE_RE.match(stripped)))
        if is_req_line:
            parts = [_strip_req_prefix(line)]
            prose_parts = [stripped]
            j = idx + 1
            while j < len(masked) and _is_continuation_line(masked[j]):
                cont = masked[j].strip()
                parts.append(cont)
                prose_parts.append(cont)
                j += 1
            _check_clause(lineno, " ".join(parts).strip())
            _check_prose(lineno, " ".join(prose_parts))
            idx = j
            continue

        if section == "notes" and NOTES_META_RE.match(list_match.group(1).strip() if list_match else stripped):
            idx += 1
            continue

        _check_prose(lineno, stripped)
        idx += 1

    return False, findings


def lint_paths(inputs: list[str], *, max_words: int = 25, root: Path | None = None) -> dict:
    """Scan inputs and return the structured lint summary dict."""
    resolved_inputs = [
        str((root / item) if (root is not None and not Path(item).is_absolute()) else Path(item)) for item in inputs
    ]
    files = _collect_files(resolved_inputs)
    files_skipped: list[str] = []
    findings: list[dict] = []
    checked = 0
    for path in files:
        skipped, file_findings = lint_file(path, max_words)
        if skipped:
            files_skipped.append(path.as_posix())
        else:
            checked += 1
            findings.extend(file_findings)

    by_rule: dict[str, int] = {}
    for item in findings:
        by_rule[item["rule"]] = by_rule.get(item["rule"], 0) + 1

    return {
        "files_checked": checked,
        "files_skipped": files_skipped,
        "findings": findings,
        "finding_count": len(findings),
        "summary": {
            "total": len(findings),
            "by_rule": by_rule,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Advisory linter for BMad specifications and tickets checking EARS patterns and ASD-STE100 compliance."
    )
    parser.add_argument("paths", nargs="+", help="Markdown files or directories to scan")
    parser.add_argument("--max-words", type=int, default=25, help="Maximum words per requirement clause (default: 25)")
    parser.add_argument(
        "--fail-on-findings",
        action="store_true",
        help="Exit 1 when any lint findings are reported",
    )
    args = parser.parse_args()

    try:
        report = lint_paths(args.paths, max_words=args.max_words)
        report.pop("finding_count", None)
    except LintError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False))
    if args.fail_on_findings and report["findings"]:
        return 1
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
