#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""lint-modernization-roadmap — the mechanical half of roadmap integrity, done deterministically.

LLMs write a cutover graph in one place and a wave table in another, then miss that the
two disagree; a graph walk does not. This linter owns the checks a script does better
than a prompt, and leaves the semantic half (is this wave order justified? is the
rollback real?) to bmad-facilitate's rubric and reviewer lenses.

Invoked as the `modernization-roadmap` template's `lint:` hook (see `bmad-facilitate`'s
Finalize step 1 and 6), it reads the rendered document and reports, as compact JSON on
stdout:

  - placeholder            literal TBD / TODO / unfilled {template-token}
  - retire_no_criteria     a component marked Retire with no Decommission Criteria row
  - ramp_no_criteria       a progressive ramp with no advance/rollback thresholds, or
                           thresholds identical to each other
  - wave_cycle             a dependency cycle in the cutover graph — no wave can go first
  - empty_graph            a mermaid block that declares no edges
  - orphan_component       a component that falls between Inventory, Gap Analysis, and Strategy

Fenced code blocks are blanked (replaced with equal-count blank lines) before scanning, so
mermaid graphs don't trip false positives AND reported line numbers still line up with the
real file. Reported lines are absolute file lines (frontmatter offset added). Exit code is
0 whenever a document was checked, findings or not — they travel in the JSON for the caller
to act on. Exit code is non-zero only when no document could be checked at all (missing file).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import frontmatter  # noqa: E402

HEADING = re.compile(r"^#{1,6}\s", re.MULTILINE)
FENCE = re.compile(r"```.*?```", re.DOTALL)
PLACEHOLDER_WORD = re.compile(r"\b(TBD|TODO|FIXME|XXX)\b")
TEMPLATE_TOKEN = re.compile(r"\{[a-z_][a-z0-9_ /.-]*\}")
STRATEGY_HEADING = re.compile(r"^###\s+(.+?)\s+—\s+(Rehost|Replatform|Refactor|Rebuild|Replace|Retire)\s*$", re.M)
ROLLOUT_LINE = re.compile(r"rollout mechanism\W*(.+)", re.I)
# Edge parsing survives realistic mermaid: longest-arrow-first alternation, optional node
# shapes on the source (`a[Label] --> b`), optional edge labels (`a -->|shares data| b`),
# and a chained (`a --> b --> a`) or semicolon-separated (`a --> b; c --> d`) statement
# sharing one line. A naive `id --> id` regex anchored once per line silently drops every
# edge after the first on either form — missing cycles and falsely reporting an empty graph.
ARROW = r"(?:-\.->|-->>|==>|-->|---|->>|=>|->)"
# `-` and `.` only between name characters, so an unspaced `a-->b` leaves the arrow's
# dashes to ARROW instead of swallowing them into the node name.
NODE = r"[A-Za-z0-9_]+(?:[.\-][A-Za-z0-9_]+)*"
SHAPE = r"(?:\[[^\]]*\]|\([^)]*\)|\{[^}]*\})?"
# One arrow plus its optional edge label. Mandatory within the group so a match's group(2)
# is None exactly when no arrow followed — the signal `mermaid_edges` uses to tell a chain
# step from a statement's final node.
ARROW_LABEL = ARROW + r"\s*(?:\|[^|]*\|)?"
MERMAID_STEP = re.compile(r"(" + NODE + r")\s*" + SHAPE + r"\s*(?:(" + ARROW_LABEL + r"))?")
SECTION_BUILD_GRAPH = "Build graph"
SECTION_CUTOVER = "Cutover graph"
SECTION_WAVES = "Wave sequencing"
SECTION_RAMP_CRITERIA = "Wave advance and rollback criteria"
SECTION_DECOMMISSION = "Decommission criteria"
SECTION_INVENTORY = "Component inventory"
SECTION_GAPS = "Gap analysis"


def _bare(cell: str) -> str:
    """Strip markdown emphasis, code ticks, and link syntax from a name cell."""
    cell = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell)
    return cell.replace("`", "").replace("*", "").replace("_", " ").strip()


def _norm(name: str) -> str:
    """Compare names ignoring case and separator style, so `notify-svc`, notify_svc, and
    'Notify Svc' all match."""
    return re.sub(r"[\s_.\-]+", "", _bare(name)).lower()


def mermaid_edges(body: str) -> list[tuple[str, str]]:
    """Every directed edge in a mermaid body, including chained (`a --> b --> a`) and
    semicolon-separated (`a --> b; c --> d`) statements sharing one line."""
    edges: list[tuple[str, str]] = []
    for line in body.splitlines():
        steps = [(m.group(1), m.group(2) is not None) for m in MERMAID_STEP.finditer(line)]
        for (node, had_arrow), (nxt, _) in zip(steps, steps[1:]):
            if had_arrow:
                edges.append((node, nxt))
    return edges


def split_frontmatter(text: str) -> tuple[str, int]:
    """Return `(body, offset)`: body with any leading YAML frontmatter stripped, and the
    number of lines consumed before it, added to in-body line numbers for absolute ones."""
    try:
        _, body = frontmatter.split(text)
    except ValueError:
        return text, 0
    return body, text[: len(text) - len(body)].count("\n")


def blank_fences(text: str) -> str:
    return FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def _cells(row: str) -> list[str]:
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def section_rows(body: str, name: str) -> list[list[str]]:
    """Data rows of the first markdown table under `## name` (fences blanked)."""
    scan = blank_fences(body)
    rows, in_sec, header_seen = [], False, False
    for raw in scan.splitlines():
        if HEADING.match(raw):
            if in_sec and rows:
                break
            in_sec = re.match(rf"^##\s+{re.escape(name)}\b", raw) is not None
            header_seen = False
            continue
        if not in_sec or not raw.lstrip().startswith("|"):
            continue
        if set(raw.strip()) <= set("|-: "):
            continue
        c = _cells(raw)
        if not header_seen:
            header_seen = True
            continue
        rows.append(c)
    return rows


def fenced_blocks(body: str, lang: str) -> list[tuple[str, int]]:
    out = []
    for m in re.finditer(rf"```{lang}\s*(.*?)```", body, re.DOTALL):
        out.append((m.group(1), line_of(body, m.start())))
    return out


def find_placeholders(body: str, offset: int) -> list[dict]:
    findings = []
    scan = blank_fences(body)
    for rx, label, sev in ((PLACEHOLDER_WORD, "placeholder marker", "high"),
                           (TEMPLATE_TOKEN, "possible unfilled template token (verify)", "low")):
        for m in rx.finditer(scan):
            findings.append({"category": "placeholder", "severity": sev,
                             "detail": f"{label}: {m.group(0)!r}",
                             "location": f"line {offset + line_of(scan, m.start())}"})
    return findings


def find_retire_without_criteria(body: str, offset: int) -> list[dict]:
    """Every component marked Retire needs a Decommission Criteria row with every required
    cell filled in. 'A retirement with no criteria is not yet a decision.'"""
    findings = []
    decommissioned = {
        _norm(r[0]) for r in section_rows(body, SECTION_DECOMMISSION)
        if r and r[0] and len(r) >= 5 and all(c.strip() for c in r[1:5])
    }
    for m in STRATEGY_HEADING.finditer(blank_fences(body)):
        comp, strat = m.group(1).strip(), m.group(2)
        if strat == "Retire" and _norm(comp) not in decommissioned:
            findings.append({"category": "retire_no_criteria", "severity": "high",
                             "detail": f"{_bare(comp)!r} is strategy Retire but has no Decommission Criteria row",
                             "location": f"line {offset + line_of(blank_fences(body), m.start())}"})
    return findings


def find_ramp_without_criteria(body: str, offset: int) -> list[dict]:
    """Progressive-ramp components need advance criteria AND distinct rollback triggers.

    Coverage is checked per component, not just "does the table exist": a ramp component
    whose wave has no criteria row is flagged even when other waves are covered. The
    component→wave link comes from Wave sequencing, and the wave→criteria link from the
    criteria table's `wave / step` first column, both matched with the shared normalizer.
    A component whose wave cannot be located is not flagged — silence beats a false
    positive from an incomplete Wave sequencing table."""
    findings = []
    scan = blank_fences(body)
    criteria_rows = section_rows(body, SECTION_RAMP_CRITERIA)
    # Wave labels that have at least one criteria row with both thresholds actually filled
    # in (prefix before the "/ step"). A row naming a wave but leaving both cells blank
    # (`| wave-2 / 10% | | |`) is not coverage — it is the same defect as no row at all.
    covered_waves = {
        _norm(r[0].split("/")[0]) for r in criteria_rows
        if r and r[0] and len(r) >= 3 and r[1] and r[2]
    }
    # component -> set of wave labels it belongs to, from Wave sequencing.
    comp_waves: dict[str, set[str]] = {}
    for r in section_rows(body, SECTION_WAVES):
        if len(r) < 2 or not r[0] or not r[1]:
            continue
        wave = _norm(r[0])
        for part in re.split(r"[,;]", r[1]):
            c = _norm(part)
            if c:
                comp_waves.setdefault(c, set()).add(wave)

    for m in STRATEGY_HEADING.finditer(scan):
        comp = m.group(1).strip()
        nxt = HEADING.search(scan, m.end())
        block = scan[m.end():nxt.start()] if nxt else scan[m.end():]
        # Only the chosen mechanism counts: "Alternatives considered" may name a rejected ramp.
        rollout = ROLLOUT_LINE.search(block)
        if not rollout or "progressive ramp" not in rollout.group(1).lower():
            continue
        loc = f"line {offset + line_of(scan, m.start())}"
        if not criteria_rows:
            findings.append({"category": "ramp_no_criteria", "severity": "high",
                             "detail": f"{_bare(comp)!r} uses a progressive ramp but no Wave advance and rollback criteria rows exist",
                             "location": loc})
            continue
        waves = comp_waves.get(_norm(comp))
        if waves and not (waves & covered_waves):
            findings.append({"category": "ramp_no_criteria", "severity": "high",
                             "detail": f"{_bare(comp)!r} uses a progressive ramp but its wave has no advance & rollback criteria row",
                             "location": loc})
    for r in criteria_rows:
        if len(r) < 3 or not r[0]:
            continue
        if not r[1] or not r[2]:
            findings.append({"category": "ramp_no_criteria", "severity": "high",
                             "detail": f"step {r[0]!r} is missing an advance criteria or rollback trigger value",
                             "location": f"{SECTION_RAMP_CRITERIA}"})
        elif r[1] == r[2]:
            findings.append({"category": "ramp_no_criteria", "severity": "medium",
                             "detail": f"step {r[0]!r} advance criteria and rollback trigger are identical; they fire at different times and must differ",
                             "location": f"{SECTION_RAMP_CRITERIA}"})
    return findings


def find_graph_issues(body: str, offset: int) -> list[dict]:
    """Empty graphs, and a dependency cycle in the cutover graph."""
    findings = []
    for label, section in ((SECTION_BUILD_GRAPH, SECTION_BUILD_GRAPH), (SECTION_CUTOVER, SECTION_CUTOVER)):
        idx = body.find(f"## {section}")
        if idx < 0:
            continue
        nxt = body.find("\n## ", idx + 1)
        chunk = body[idx: nxt if nxt > 0 else len(body)]
        blocks = fenced_blocks(chunk, "mermaid")
        if not blocks:
            continue
        for content, rel in blocks:
            edges = mermaid_edges(content)
            line = offset + line_of(body, idx) + rel
            if not edges:
                findings.append({"category": "empty_graph", "severity": "high",
                                 "detail": f"{label} mermaid block declares no edges",
                                 "location": f"line ~{line}"})
                continue
            if section == SECTION_CUTOVER:
                adj: dict[str, list[str]] = {}
                for a, b in edges:
                    adj.setdefault(a, []).append(b)
                cycle = _find_cycle(adj)
                if cycle:
                    findings.append({"category": "wave_cycle", "severity": "high",
                                     "detail": f"cutover graph has a dependency cycle: {' -> '.join(cycle)}",
                                     "location": f"line ~{line}"})
    return findings


def _find_cycle(adj: dict[str, list[str]]) -> list[str] | None:
    WHITE, GREY, BLACK = 0, 1, 2
    color: dict[str, int] = {}
    stack: list[str] = []

    def dfs(n: str) -> list[str] | None:
        color[n] = GREY
        stack.append(n)
        for m in adj.get(n, []):
            c = color.get(m, WHITE)
            if c == GREY:
                return stack[stack.index(m):] + [m]
            if c == WHITE:
                r = dfs(m)
                if r:
                    return r
        stack.pop()
        color[n] = BLACK
        return None

    for node in list(adj):
        if color.get(node, WHITE) == WHITE:
            r = dfs(node)
            if r:
                return r
    return None


def find_orphan_components(body: str, offset: int) -> list[dict]:
    """Gap analysis components must appear in Strategy; Strategy components must come from Inventory.

    One component yields at most one finding. A component missing from Inventory is reported
    once — not again for each later section it also falls out of — so a single defect never
    reads as several and trains reviewers to skim the category."""
    findings = []
    inventory = {_norm(r[0]) for r in section_rows(body, SECTION_INVENTORY) if r and r[0]}
    # Referenced names keyed by normalized form, valued by a readable display form, so a
    # finding says 'notify-svc' rather than the comparison key 'notifysvc'.
    referenced: dict[str, str] = {}
    gaps: set[str] = set()
    strategies: set[str] = set()
    for r in section_rows(body, SECTION_GAPS):
        if r and r[0]:
            k = _norm(r[0]); gaps.add(k); referenced.setdefault(k, _bare(r[0]))
    for m in STRATEGY_HEADING.finditer(blank_fences(body)):
        k = _norm(m.group(1)); strategies.add(k); referenced.setdefault(k, _bare(m.group(1)))
    reported: set[str] = set()

    def report(key: str, severity: str, make_detail, section: str) -> None:
        if key in reported:
            return
        reported.add(key)
        findings.append({"category": "orphan_component", "severity": severity,
                         "detail": make_detail(referenced.get(key, key)), "location": section})

    # Not in Inventory is the root defect — report it before the downstream consequences.
    for c in sorted((gaps | strategies) - inventory):
        report(c, "high", lambda n: f"{n!r} is referenced but is not in Component inventory", SECTION_GAPS)
    for g in sorted(gaps - strategies):
        report(g, "high", lambda n: f"{n!r} has a gap but no strategy block", SECTION_GAPS)
    # Deliberately not checked: a strategy with no Gap Analysis row. The template requires
    # "for every unit with a gap, assign a strategy" — not the converse — so flagging it
    # would enforce a rule the roadmap never states.
    return findings


def lint(text: str, document: str = "") -> dict:
    body, offset = split_frontmatter(text)
    findings: list[dict] = []
    findings += find_placeholders(body, offset)
    findings += find_retire_without_criteria(body, offset)
    findings += find_ramp_without_criteria(body, offset)
    findings += find_graph_issues(body, offset)
    findings += find_orphan_components(body, offset)
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    return {"ok": len(findings) == 0, "document": document,
            "total_findings": len(findings), "by_severity": counts, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lint a modernization-roadmap document for mechanical integrity.")
    ap.add_argument("document")
    ap.add_argument("-o", "--output")
    args = ap.parse_args(argv)
    p = Path(args.document)
    checked = True
    if not p.exists():
        result = {"ok": False, "error": f"{p} not found", "findings": [], "total_findings": 0}
        checked = False
    else:
        result = lint(p.read_text(encoding="utf-8"), document=str(p))
    out = json.dumps(result, indent=2)
    if args.output:
        Path(args.output).write_text(out + "\n", encoding="utf-8", newline="\n")
    else:
        print(out)
    return 0 if checked else 1


if __name__ == "__main__":
    sys.exit(main())
