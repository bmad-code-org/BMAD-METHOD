#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""check_diagram — the mechanical half of diagram integrity, done deterministically.

A diagram and the prose table beside it are two encodings of the same claim, and nothing
checks that they agree. An LLM reads both and sees two plausible passages; a set
comparison sees that `payments` is a node in the graph and absent from the table. This
script owns the checks a script does better than a prompt and leaves the semantic half
(is this the right decomposition? is the boundary sound?) to the lens.

It reads a markdown artifact and reports, as compact JSON on stdout:

  - unparsed_diagram   a fenced diagram block whose body declares no nodes or edges
  - undeclared_node    a node in the graph with no row in any table in the document
  - self_edge          a node that depends on itself
  - duplicate_edge     the same directed edge declared twice
  - orphan_node        a declared node with no edges at all

Mermaid `graph`/`flowchart`, `sequenceDiagram`, and `stateDiagram` bodies are recognized;
`classDiagram`/`erDiagram` blocks are skipped, neither parsed nor reported.
Reported lines are absolute file lines. Exit code is 0 whenever a document was checked,
findings or not — they travel in the JSON for the caller to act on. Exit code is non-zero
only when no document could be checked at all (missing file, unreadable file).

Renderer-level validity (does this compile, does it lay out) is not this script's job:
the lens delegates that to a renderer when one is available.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

# Up to three spaces of indent, CommonMark's ceiling for a fence: a mermaid block nested in a
# list item is still a block, while four or more spaces is an indented code sample.
FENCE = re.compile(r"^ {0,3}(```|~~~)(\w+)[^\n]*\n(.*?)^ {0,3}\1", re.DOTALL | re.MULTILINE)
DIAGRAM_LANGS = {"mermaid"}
# Arrow alternation is longest-first: `->` placed before `-->` would match the first two
# characters and leave `-` as the target node.
ARROW = r"(?:<-->|-\.->|-->>|==>|-->|---|->>|=>|->)"
# The closing arrow of an open-edge-with-text (`A -- charges --> B`).
_CLOSE = r"(?:-\.->|-->>|==>|-->|->>|=>|->|---|\.->)"
# A label word is any run of non-space characters (hyphens allowed: `top-up`) that is not
# itself the closing arrow, so the label ends at the first standalone arrow token.
_LABEL_WORD = r"(?!" + _CLOSE + r"(?:\s|$))[^\s|]+"
# The open-edge-with-text form. The opener must be followed by whitespace, so a plain
# `-->`/`---` (no text) never matches here and falls through to ARROW unchanged.
OPEN_ARROW_LABEL = r"(?:--|-\.|==)\s+" + _LABEL_WORD + r"(?:\s+" + _LABEL_WORD + r")*\s+" + _CLOSE
# A node is an identifier, or `[*]` — mermaid's pseudo-state marking a state diagram's
# initial/final transition (`[*] --> Ready`, `Ready --> [*]`). `-` and `.` are allowed only
# between name characters, so an unspaced `A-->B` leaves the arrow's dashes to ARROW.
NODE = r"(?:\[\*\]|[A-Za-z0-9_]+(?:[.\-][A-Za-z0-9_]+)*)"
# Nested shapes (`((circle))`, `{{hexagon}}`, `[(cylinder)]`, `>flag]`) and quoted labels
# containing brackets are consumed whole, so the arrow after them is still seen.
_SHAPE = r'(?:\[(?:"[^"]*"|[^\]"])*\]+|\((?:"[^"]*"|[^)"])*\)+|\{(?:"[^"]*"|[^}"])*\}+|>(?:"[^"]*"|[^\]"])*\])'
SHAPE = _SHAPE + "?"
# One arrow plus its optional edge label. Mandatory within the group so a match's group(2)
# is None exactly when no arrow followed — the signal `find_edges` uses to tell a chain
# step from a line's final node. OPEN_ARROW_LABEL is tried first so the label text of
# `A -- charges --> B` is consumed as part of the arrow, never mistaken for node `charges`.
ARROW_LABEL = r"(?:" + OPEN_ARROW_LABEL + r"|" + ARROW + r"\s*(?:\|[^|]*\|)?)"
STEP = re.compile(r"(" + NODE + r")\s*" + SHAPE + r"\s*(?:(" + ARROW_LABEL + r"))?")
NODE_DECL = re.compile(r"^\s*([A-Za-z0-9_.\-]+)\s*" + _SHAPE + r"\s*$", re.MULTILINE)
# A sequence message: solid/dotted arrows ending `>`, `>>`, `x` (lost), or `)` (async),
# optionally bidirectional and with a `+`/`-` activation marker on the target.
SEQ_MSG = re.compile(r"^\s*([A-Za-z0-9_]+)\s*(?:<<)?--?(?:>>|>|x|\))\s*[+-]?\s*([A-Za-z0-9_]+)\s*:", re.MULTILINE)
SEPARATOR = re.compile(r"^\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?$")
PARTICIPANT = re.compile(r"^\s*(?:participant|actor)\s+([A-Za-z0-9_.\-]+)", re.MULTILINE)
# `%%` starts a mermaid comment that runs to end of line; stripped before any parsing so a
# commented-out edge is never read as a live one.
COMMENT = re.compile(r"%%.*$", re.MULTILINE)
# `nodeId:::className` applies a CSS class to a node — not a node of its own. Stripped
# before parsing so the class name is never mistaken for a node (`orders:::hot --> billing`
# must not surface `hot`).
CLASS_SHORTHAND = re.compile(r":::[A-Za-z0-9_-]+")
# A node drawn as a decision diamond `id{...}` or hexagon `id{{...}}` is flow control, not a
# component — captured anywhere it appears, even inline on an edge line.
GATEWAY_DECL = re.compile(r"([A-Za-z0-9_.\-]+)\{\{?[^}]*\}\}?")
# Only the kinds the parser understands. A classDiagram/erDiagram block matches nothing here,
# so it is neither parsed nor reported as unparsed.
DIRECTIVE = re.compile(r"^\s*(graph|flowchart|sequenceDiagram|stateDiagram(?:-v2)?)\b")
# Mermaid keywords and layout directions that are never entity names.
RESERVED = {
    "graph",
    "flowchart",
    "subgraph",
    "end",
    "sequencediagram",
    "statediagram",
    "statediagram-v2",
    "classdiagram",
    "erdiagram",
    "participant",
    "actor",
    "note",
    "loop",
    "alt",
    "else",
    "opt",
    "par",
    "and",
    "rect",
    "activate",
    "deactivate",
    "lr",
    "rl",
    "tb",
    "bt",
    "td",
    "direction",
    "class",
    "click",
    "style",
    "linkstyle",
    "classdef",
    "state",
    "title",
    "accdescr",
    "acctitle",
}


def line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def find_edges(body: str) -> list[tuple[str, str]]:
    """Every directed edge in a mermaid body, including chained (`a --> b --> c`) and
    semicolon-separated (`a --> b; c --> d`) statements sharing one line. A regex anchored
    once per line catches only the first edge of either form and silently drops the rest."""
    edges: list[tuple[str, str]] = []
    for line in body.splitlines():
        if "&" in line:
            edges.extend(_group_edges(line))
            continue
        steps = [(m.group(1), m.group(2) is not None) for m in STEP.finditer(line)]
        for (node, had_arrow), (nxt, _) in zip(steps, steps[1:], strict=False):
            if had_arrow:
                edges.append((node, nxt))
    return edges


def _group_edges(line: str) -> list[tuple[str, str]]:
    """Edges of a line using `&` groups (`a & b --> c --> d & e`): every node of one group
    connects to every node of the next."""
    parts = re.split(r"\s*(?:" + ARROW_LABEL + r")\s*", line)
    groups = [[m.group(0) for p in part.split("&") if (m := re.match(NODE, p.strip()))] for part in parts]
    return [(a, b) for left, right in zip(groups, groups[1:], strict=False) for a in left for b in right]


def diagram_kind(body: str) -> str | None:
    """The mermaid diagram type (`graph`, `flowchart`, `sequencediagram`, ...), or None."""
    m = DIRECTIVE.search(body)
    return m.group(1).lower() if m else None


def diagram_blocks(text: str) -> list[dict]:
    """Every fenced diagram block: its body, language, and absolute start line."""
    blocks = []
    for m in FENCE.finditer(text):
        lang = m.group(2).lower()
        if lang not in DIAGRAM_LANGS:
            continue
        blocks.append({"lang": lang, "body": m.group(3), "line": line_of(text, m.start())})
    return blocks


def graph_entities(body: str) -> tuple[set[str], list[tuple[str, str]], set[str]]:
    """Nodes, directed edges, and gateway ids declared in one diagram body.

    A gateway is a node drawn as a decision diamond (`id{...}`) or hexagon (`id{{...}}`) —
    mermaid flow control, not a system component. A state diagram's `[*]` pseudo-state is
    the same kind of non-component. Both are real nodes for cycle, self-edge, and orphan
    purposes, but must not be cross-checked against a component table: a
    `decision{approve?}` diamond legitimately has no table row, and flagging it would train
    reviewers to ignore the category that also catches a genuinely missing component."""
    body = CLASS_SHORTHAND.sub("", COMMENT.sub("", body))
    raw = SEQ_MSG.findall(body) if diagram_kind(body) == "sequencediagram" else find_edges(body)
    edges = [(a, b) for a, b in raw if a.lower() not in RESERVED and b.lower() not in RESERVED]
    nodes = {n for edge in edges for n in edge}
    for rx in (NODE_DECL, PARTICIPANT):
        for name in rx.findall(body):
            if name.lower() not in RESERVED:
                nodes.add(name)
    gateways = {g for g in GATEWAY_DECL.findall(body) if g.lower() not in RESERVED}
    if "[*]" in nodes:
        gateways.add("[*]")
    return nodes, edges, gateways


def table_entities(text: str) -> set[str]:
    """First-column values of every markdown table that plausibly names entities.

    Fenced blocks are removed first so a pipe inside a code sample is never read as a
    table row. Header and separator rows are skipped. Two kinds of table are excluded
    because their first column is prose, not an entity name: a table whose header names a
    non-entity column (Assumption, Question, Risk, Wave, Step), and any row whose first
    cell reads as a sentence rather than an identifier. Without those exclusions an
    Assumptions table turns every assumption into a phantom "entity missing from the
    diagram" — noise that trains reviewers to skim the category."""
    stripped = FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    entities: set[str] = set()
    lines = [raw.strip() for raw in stripped.splitlines()]
    header: list[str] | None = None
    for i, line in enumerate(lines):
        if header is not None and "|" in line:
            if SEPARATOR.match(line):
                continue
            cells = _cells(line)
            if header[0] in _NON_ENTITY_COLUMNS or not cells[0]:
                continue
            name = _bare(cells[0])
            if name and _is_identifier_like(name):
                entities.add(name)
            continue
        header = None
        # GFM: a header row is any piped line followed by a delimiter row; the outer pipes
        # are optional, so `Component | Owner` / `---|---` is a table too.
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if "|" in line and "|" in nxt and SEPARATOR.match(nxt):
            header = [_bare(c).lower() for c in _cells(line)]
    return entities


# First-column headers whose values are prose or labels, never diagram nodes.
_NON_ENTITY_COLUMNS = {
    "assumption",
    "question",
    "open question",
    "risk",
    "wave",
    "wave / step",
    "step",
    "wave / phase",
    "phase",
    "term",
    "rule",
    "finding",
    "criterion",
    "criteria",
}


def _is_identifier_like(name: str) -> bool:
    """Whether a cell reads as an entity name rather than a sentence.

    Diagram nodes are short identifiers. A cell with sentence punctuation or more than
    four words is prose that happens to sit in a first column."""
    if name.endswith("?") or name.endswith("."):
        return False
    return len(name.split()) <= 4


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _bare(cell: str) -> str:
    """Strip markdown emphasis, code ticks, and link syntax from a table cell."""
    cell = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell)
    return cell.replace("`", "").replace("*", "").replace("_", " ").strip()


def _norm(name: str) -> str:
    """Compare entity names ignoring case and separator style."""
    return re.sub(r"[\s_.\-]+", "", name).lower()


def check(text: str) -> dict:
    findings: list[dict] = []
    blocks = diagram_blocks(text)
    table_names = table_entities(text)
    table_norm = {_norm(t) for t in table_names}
    all_graph_norm: set[str] = set()

    for block in blocks:
        nodes, edges, gateways = graph_entities(block["body"])
        all_graph_norm |= {_norm(n) for n in nodes}
        gateway_norm = {_norm(g) for g in gateways}
        loc = f"line {block['line']}"

        if not nodes and not edges:
            if DIRECTIVE.search(block["body"]) or not block["body"].strip():
                findings.append(
                    {
                        "category": "unparsed_diagram",
                        "location": loc,
                        "detail": "diagram block declares no nodes or edges",
                    }
                )
            continue

        # Self-edges and duplicate edges are dependency-graph concepts, checked only for
        # `graph`/`flowchart` bodies — exactly, never normalized, since `api-v1` and
        # `api_v1` are distinct mermaid ids and normalizing them would connect two
        # different nodes. A sequence diagram's messages are temporal events, not static
        # dependency declarations: a self-call (`api ->> api: validate`) and two distinct
        # messages between the same participants are both normal, not defects.
        if diagram_kind(block["body"]) in ("graph", "flowchart"):
            for a, b in edges:
                if a == b:
                    findings.append(
                        {
                            "category": "self_edge",
                            "location": loc,
                            "detail": f"{a!r} depends on itself",
                        }
                    )
            seen: set[tuple[str, str]] = set()
            for a, b in edges:
                key = (a, b)
                if key in seen:
                    findings.append(
                        {
                            "category": "duplicate_edge",
                            "location": loc,
                            "detail": f"edge {a} -> {b} declared more than once",
                        }
                    )
                seen.add(key)

        connected = {n for edge in edges for n in edge}
        for n in sorted(nodes - connected):
            findings.append(
                {
                    "category": "orphan_node",
                    "location": loc,
                    "detail": f"{n!r} is declared but has no edges",
                }
            )

        # Cross-check names against tables only when this graph overlaps them at all. A
        # graph whose nodes are entirely absent from every table is describing a different
        # layer on purpose — a build graph naming generated artifacts, a state machine
        # naming states — and flagging every node would be noise, not signal. A graph that
        # overlaps partially is the interesting case: those are real omissions.
        if table_norm:
            node_norms = {_norm(n) for n in nodes}
            if node_norms & table_norm:
                for n in sorted(nodes):
                    # Gateways are flow control, not components — never cross-checked.
                    if _norm(n) not in table_norm and _norm(n) not in gateway_norm:
                        findings.append(
                            {
                                "category": "undeclared_node",
                                "location": loc,
                                "detail": f"{n!r} appears in the diagram but in no table row",
                            }
                        )

    # Deliberately not checked: a table row naming something no diagram draws. On real
    # documents that fires constantly and almost always wrongly — a page with one
    # illustrative diagram and several unrelated reference tables is normal, and no rule in
    # this framework says every table row must be drawn. Whether the diagram omits
    # something that matters is a judgment call, so the lens's semantic pass owns it
    # (completeness against the prose) rather than a set difference here.

    counts: dict[str, int] = {}
    for f in findings:
        counts[f["category"]] = counts.get(f["category"], 0) + 1
    return {
        "ok": len(findings) == 0,
        "diagram_blocks": len(blocks),
        "total_findings": len(findings),
        "by_category": counts,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check diagram/table agreement in a markdown artifact.")
    ap.add_argument("path", help="markdown file containing one or more fenced diagram blocks")
    ap.add_argument("-o", "--output", help="write JSON here instead of stdout")
    args = ap.parse_args(argv)

    path = Path(args.path)
    checked = True
    if not path.exists():
        result = {"ok": False, "error": f"{path} not found", "findings": [], "total_findings": 0}
        checked = False
    else:
        try:
            result = check(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as error:
            result = {"ok": False, "error": f"could not read {path}: {error}", "findings": [], "total_findings": 0}
            checked = False

    out = json.dumps(result, indent=2)
    if args.output:
        Path(args.output).write_text(out + "\n", encoding="utf-8", newline="\n")
    else:
        print(out)
    return 0 if checked else 1


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
