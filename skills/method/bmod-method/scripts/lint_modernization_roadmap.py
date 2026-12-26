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
  - wave_order             a cutover dependency whose component is unscheduled, or is not
                           in a strictly earlier wave than the component that depends on it
  - empty_graph            a mermaid block that declares no nodes and no edges
  - orphan_component       a component that falls between Inventory, Gap Analysis, and Strategy

Fenced code blocks are blanked (replaced with equal-count blank lines) before scanning, so
mermaid graphs don't trip false positives AND reported line numbers still line up with the
real file. Reported lines are absolute file lines (frontmatter offset added). Findings travel
in the JSON and do not change the exit code (the caller decides what to do with them); a
missing input document exits 1.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

HEADING = re.compile(r"^#{1,6}\s", re.MULTILINE)
SECTION_HEADING = re.compile(r"^#{1,2}\s", re.MULTILINE)
FENCE = re.compile(r"```.*?```", re.DOTALL)
PLACEHOLDER_WORD = re.compile(r"\b(TBD|TODO|FIXME|XXX)\b")
TEMPLATE_TOKEN = re.compile(r"\{[a-z_][a-z0-9_ /.-]*\}")
STRATEGY_HEADING = re.compile(r"^###\s+(.+?)\s+—\s+(Rehost|Replatform|Refactor|Rebuild|Replace|Retire)\s*$", re.M)
ROLLOUT_MECHANISM = re.compile(r"^-\s*\*\*Rollout mechanism:\*\*\s*(.+)$", re.MULTILINE)
# Edge parsing survives realistic mermaid: chained statements (`a --> b --> c`), unspaced
# arrows (`a-->b-->c`), semicolon-separated statements on one line, node shapes on the
# source (`a[Label] --> b`), edge labels (`a -->|shares data| b`), and lengthened arrows
# (`a ---> b`, `a ====> b` — mermaid lets authors add dashes/equals to make room for a
# label). A naive per-line `id --> id` regex only ever finds the first edge on a line and
# can swallow a following arrow's dashes as part of a greedy node name — missing cycles
# and falsely reporting an empty graph. Each branch below uses a quantifier rather than a
# fixed dash/equals count, and is ordered so a head (`>`/`>>`) is matched greedily before
# falling back to a headless line (`---`) — otherwise alternation's first-match-wins order
# lets `---` consume the first three dashes of a longer `-->`-style arrow and strand the
# trailing `>` as unparseable, which used to make `a ---> b` read as a graph with no edges.
ARROW = r"(?:-\.-+>|-{2,}>>|={2,}>|-{2,}>|-{3,}|->>|=>|->)"
ARROW_RE = re.compile(ARROW)
EDGE_LABEL_PREFIX = re.compile(r"^\s*\|[^|]*\|\s*")
NODE_ID = re.compile(r"[A-Za-z0-9_.\-]+")
_FRONTMATTER_PATH = Path(__file__).with_name("frontmatter.py")
_FRONTMATTER_SPEC = importlib.util.spec_from_file_location("bmad_frontmatter", _FRONTMATTER_PATH)
assert _FRONTMATTER_SPEC is not None and _FRONTMATTER_SPEC.loader is not None
frontmatter = importlib.util.module_from_spec(_FRONTMATTER_SPEC)
_FRONTMATTER_SPEC.loader.exec_module(frontmatter)

MERMAID_KEYWORDS = {
    "graph",
    "flowchart",
    "subgraph",
    "end",
    "direction",
    "style",
    "classdef",
    "class",
    "click",
    "linkstyle",
}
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


def split_frontmatter(text: str) -> tuple[str, str, int]:
    """Frontmatter text, body, and the number of file lines the frontmatter block occupies.
    Delegates to the shared reader so fences and byte-order marks are judged the same way
    everywhere."""
    try:
        fm, body = frontmatter.split(text)
    except ValueError:
        return "", text.removeprefix("\ufeff"), 0
    return fm, body, text.removeprefix("\ufeff").count("\n", 0, len(text.removeprefix("\ufeff")) - len(body))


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
    """Data rows of the first markdown table under `## name` (fences blanked).

    Only a level-1/2 heading opens or closes a section: a deeper subheading (`###` and
    below) placed ahead of the table — a `### Notes` aside, say — is section content, not
    a boundary, and must not drop the table that follows it."""
    scan = blank_fences(body)
    rows, in_sec, header_seen = [], False, False
    for raw in scan.splitlines():
        if SECTION_HEADING.match(raw):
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


def _split_fanout(chunk: str) -> list[str]:
    """Split on `&` only where it is a fan-out separator — not inside a node label's
    brackets or quotes (`a["API & b"]`)."""
    parts, depth, quote, start = [], 0, False, 0
    for i, ch in enumerate(chunk):
        if ch == '"':
            quote = not quote
        elif quote:
            continue
        elif ch in "[({":
            depth += 1
        elif ch in "])}":
            depth = max(0, depth - 1)
        elif ch == "&" and depth == 0:
            parts.append(chunk[start:i])
            start = i + 1
    parts.append(chunk[start:])
    return parts


def _node_ids(chunk: str) -> list[str]:
    """Pull the node id(s) out of a chunk between arrows, dropping a leading edge label
    (`|...|`) and any trailing shape (`[...]`, `(...)`, `{...}`) per id. A chunk can name
    more than one node via mermaid's fan-out/fan-in `&` (`a --> b & c`, `b & c --> d`) —
    each `&`-separated part is resolved on its own so none of them is lost."""
    chunk = EDGE_LABEL_PREFIX.sub("", chunk).strip()
    ids = []
    for part in _split_fanout(chunk):
        m = NODE_ID.match(part.strip())
        if m:
            ids.append(m.group(0))
    return ids


def _mermaid_statements(content: str) -> list[str]:
    """Mermaid statements in a block: one per line, further split on `;`, with `%%`
    comments stripped. `graph LR` and bare declarations yield no arrow and drop out."""
    stmts = []
    for line in content.splitlines():
        line = line.split("%%", 1)[0]
        for part in line.split(";"):
            part = part.strip()
            if part:
                stmts.append(part)
    return stmts


def parse_mermaid_edges(content: str) -> list[tuple[str, str]]:
    """Directed edges from mermaid content, chaining `a --> b --> c` into (a, b), (b, c),
    parsing unspaced arrows (`a-->b-->c`) without one edge's node id swallowing the next
    edge's arrow, and expanding fan-out/fan-in (`a --> b & c`, `b & c --> d`) into an edge
    per pair rather than losing every id after the first."""
    edges = []
    for stmt in _mermaid_statements(content):
        chunks = ARROW_RE.split(stmt)
        if len(chunks) < 2:
            continue
        groups = [_node_ids(c) for c in chunks]
        for left, right in zip(groups, groups[1:], strict=False):
            for a in left:
                for b in right:
                    edges.append((a, b))
    return edges


def parse_mermaid_nodes(content: str) -> set[str]:
    """Every node a mermaid block names, with or without edges — a lone declaration
    (`a[Claims DB]`) counts, directive lines (`graph LR`, `style ...`) do not."""
    nodes: set[str] = set()
    for stmt in _mermaid_statements(content):
        first = stmt.split(None, 1)[0].lower()
        if first in MERMAID_KEYWORDS:
            continue
        for chunk in ARROW_RE.split(stmt):
            nodes.update(_node_ids(chunk))
    return nodes


def find_placeholders(body: str, offset: int) -> list[dict]:
    findings = []
    scan = blank_fences(body)
    for rx, label, sev in (
        (PLACEHOLDER_WORD, "placeholder marker", "high"),
        (TEMPLATE_TOKEN, "possible unfilled template token (verify)", "low"),
    ):
        for m in rx.finditer(scan):
            findings.append(
                {
                    "category": "placeholder",
                    "severity": sev,
                    "detail": f"{label}: {m.group(0)!r}",
                    "location": f"line {offset + line_of(scan, m.start())}",
                }
            )
    return findings


def find_retire_without_criteria(body: str, offset: int) -> list[dict]:
    """Every component marked Retire needs a Decommission Criteria row.
    'A retirement with no criteria is not yet a decision.'"""
    findings = []
    # A row naming the component but leaving every criteria cell blank is not a decision —
    # require at least one filled cell beyond the name.
    decommissioned = {_norm(r[0]) for r in section_rows(body, SECTION_DECOMMISSION) if r and r[0] and any(r[1:])}
    for m in STRATEGY_HEADING.finditer(blank_fences(body)):
        comp, strat = m.group(1).strip(), m.group(2)
        if strat == "Retire" and _norm(comp) not in decommissioned:
            findings.append(
                {
                    "category": "retire_no_criteria",
                    "severity": "high",
                    "detail": f"{_bare(comp)!r} is strategy Retire but has no Decommission Criteria row",
                    "location": f"line {offset + line_of(blank_fences(body), m.start())}",
                }
            )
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
    # Wave labels with at least one criteria row that actually fills both threshold cells
    # (prefix before the "/ step") — a row naming the wave but leaving both cells blank is
    # the same defect as no row at all.
    covered_waves = {_norm(r[0].split("/")[0]) for r in criteria_rows if r and r[0] and len(r) >= 3 and r[1] and r[2]}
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
        block = scan[m.end() : nxt.start()] if nxt else scan[m.end() :]
        # Only the chosen rollout mechanism counts — a rejected ramp mentioned under
        # "Alternatives considered" must not demand ramp criteria for this component.
        rollout = ROLLOUT_MECHANISM.search(block)
        if not rollout or "progressive ramp" not in rollout.group(1).lower():
            continue
        loc = f"line {offset + line_of(scan, m.start())}"
        if not criteria_rows:
            findings.append(
                {
                    "category": "ramp_no_criteria",
                    "severity": "high",
                    "detail": f"{_bare(comp)!r} uses a progressive ramp but no Wave advance and rollback criteria rows exist",
                    "location": loc,
                }
            )
            continue
        waves = comp_waves.get(_norm(comp))
        if waves and not (waves & covered_waves):
            findings.append(
                {
                    "category": "ramp_no_criteria",
                    "severity": "high",
                    "detail": f"{_bare(comp)!r} uses a progressive ramp but its wave has no advance & rollback criteria row",
                    "location": loc,
                }
            )
    for r in criteria_rows:
        if len(r) >= 3 and r[1] and r[1] == r[2]:
            findings.append(
                {
                    "category": "ramp_no_criteria",
                    "severity": "medium",
                    "detail": f"step {r[0]!r} advance criteria and rollback trigger are identical; they fire at different times and must differ",
                    "location": f"{SECTION_RAMP_CRITERIA}",
                }
            )
    return findings


def find_graph_issues(body: str, offset: int) -> list[dict]:
    """Empty graphs, and a dependency cycle in the cutover graph."""
    findings = []
    for label, section in ((SECTION_BUILD_GRAPH, SECTION_BUILD_GRAPH), (SECTION_CUTOVER, SECTION_CUTOVER)):
        idx = body.find(f"## {section}")
        if idx < 0:
            continue
        nxt = body.find("\n## ", idx + 1)
        chunk = body[idx : nxt if nxt > 0 else len(body)]
        blocks = fenced_blocks(chunk, "mermaid")
        if not blocks:
            continue
        for content, rel in blocks:
            edges = parse_mermaid_edges(content)
            # `rel` is already 1-based relative to the chunk's own first line (the heading
            # itself), so the heading's absolute line only adds `rel - 1` more lines.
            line = offset + line_of(body, idx) + rel - 1
            if not edges and not parse_mermaid_nodes(content):
                findings.append(
                    {
                        "category": "empty_graph",
                        "severity": "high",
                        "detail": f"{label} mermaid block declares no nodes or edges",
                        "location": f"line ~{line}",
                    }
                )
                continue
            if section == SECTION_CUTOVER and edges:
                adj: dict[str, list[str]] = {}
                for a, b in edges:
                    adj.setdefault(a, []).append(b)
                cycle = _find_cycle(adj)
                if cycle:
                    findings.append(
                        {
                            "category": "wave_cycle",
                            "severity": "high",
                            "detail": f"cutover graph has a dependency cycle: {' -> '.join(cycle)}",
                            "location": f"line ~{line}",
                        }
                    )
                else:
                    findings += _wave_order_findings(body, edges, f"line ~{line}")
    return findings


def _wave_order_findings(body: str, edges: list[tuple[str, str]], location: str) -> list[dict]:
    """`a --> b` means a is cut over before b. Each side must be scheduled in Wave
    sequencing, and a's wave must come strictly before b's. Wave order is the order each wave label first appears; one label is one wave."""
    wave_order: dict[str, int] = {}
    wave_of: dict[str, int] = {}
    for r in section_rows(body, SECTION_WAVES):
        if len(r) < 2 or not r[0]:
            continue
        label = _norm(r[0])
        order = wave_order.setdefault(label, len(wave_order))
        for part in re.split(r"[,;]", r[1]):
            c = _norm(part)
            if c:
                wave_of.setdefault(c, order)
    if not wave_of:
        return []
    findings, seen = [], set()

    def add(key, detail):
        if key not in seen:
            seen.add(key)
            findings.append({"category": "wave_order", "severity": "high", "detail": detail, "location": location})

    for a, b in edges:
        wa, wb = wave_of.get(_norm(a)), wave_of.get(_norm(b))
        for name, w in ((a, wa), (b, wb)):
            if w is None:
                add(
                    ("missing", _norm(name)),
                    f"{name!r} is in the cutover graph but is not scheduled in Wave sequencing",
                )
        if wa is not None and wb is not None and wa >= wb:
            add(
                (_norm(a), _norm(b)),
                f"cutover graph requires {a!r} before {b!r}, but Wave sequencing does not put {a!r} in an earlier wave",
            )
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
                return stack[stack.index(m) :] + [m]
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
    inventory: set[str] = set()
    # Referenced names keyed by normalized form, valued by a readable display form, so a
    # finding says 'notify-svc' rather than the comparison key 'notifysvc'.
    referenced: dict[str, str] = {}
    gaps: set[str] = set()
    strategies: set[str] = set()
    for r in section_rows(body, SECTION_GAPS):
        if r and r[0]:
            k = _norm(r[0])
            gaps.add(k)
            referenced.setdefault(k, _bare(r[0]))
    for m in STRATEGY_HEADING.finditer(blank_fences(body)):
        k = _norm(m.group(1))
        strategies.add(k)
        referenced.setdefault(k, _bare(m.group(1)))
    for r in section_rows(body, SECTION_INVENTORY):
        if r and r[0]:
            k = _norm(r[0])
            inventory.add(k)
            referenced.setdefault(k, _bare(r[0]))
    reported: set[str] = set()

    def report(key: str, severity: str, make_detail, section: str) -> None:
        if key in reported:
            return
        reported.add(key)
        findings.append(
            {
                "category": "orphan_component",
                "severity": severity,
                "detail": make_detail(referenced.get(key, key)),
                "location": section,
            }
        )

    # Not in Inventory is the root defect — report it before the downstream consequences.
    for c in sorted((gaps | strategies) - inventory):
        report(c, "high", lambda n: f"{n!r} is referenced but is not in Component inventory", SECTION_GAPS)
    for g in sorted(gaps - strategies):
        report(g, "high", lambda n: f"{n!r} has a gap but no strategy block", SECTION_GAPS)
    for c in sorted(inventory - strategies):
        report(c, "high", lambda n: f"{n!r} is in Component inventory but has no strategy block", SECTION_INVENTORY)
    # Deliberately not checked: a strategy with no Gap Analysis row. The template requires
    # "for every unit with a gap, assign a strategy" — not the converse — so flagging it
    # would enforce a rule the roadmap never states.
    return findings


def lint(text: str, document: str = "") -> dict:
    frontmatter, body, offset = split_frontmatter(text)
    findings: list[dict] = []
    findings += find_placeholders(body, offset)
    findings += find_retire_without_criteria(body, offset)
    findings += find_ramp_without_criteria(body, offset)
    findings += find_graph_issues(body, offset)
    findings += find_orphan_components(body, offset)
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    return {
        "ok": len(findings) == 0,
        "document": document,
        "total_findings": len(findings),
        "by_severity": counts,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lint a modernization-roadmap document for mechanical integrity.")
    ap.add_argument("document")
    ap.add_argument("-o", "--output")
    args = ap.parse_args(argv)
    p = Path(args.document)
    missing = not p.exists()
    if missing:
        result = {"ok": False, "error": f"{p} not found", "findings": [], "total_findings": 0}
    else:
        result = lint(p.read_text(encoding="utf-8"), document=str(p))
    out = json.dumps(result, indent=2)
    if args.output:
        Path(args.output).write_text(out + "\n", encoding="utf-8", newline="\n")
    else:
        print(out)
    return 1 if missing else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
