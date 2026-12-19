"""Tests for check_diagram.py.

Run: uv run --frozen python -B -m pytest tests/core-tools/bmad-review/test_check_diagram.py

The artifact under test: a document whose diagram and tables agree lints empty; the
checker catches exactly the mechanical disagreements a prompt is unreliable at — a node
that appears in the graph but no table, self-edges, duplicate edges, orphans, and an empty
diagram block.
"""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "skills/core-tools/bmad-review/scripts/check_diagram.py"

_SPEC = importlib.util.spec_from_file_location("check_diagram", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
check_diagram = importlib.util.module_from_spec(_SPEC)
sys.modules["check_diagram"] = check_diagram
_SPEC.loader.exec_module(check_diagram)

check = check_diagram.check
main = check_diagram.main

CLEAN = """# Payments Architecture

## Components

| Component | Owner |
| --- | --- |
| gateway | platform |
| ledger | payments |
| notifier | comms |

## Flow

```mermaid
graph LR
  gateway --> ledger
  ledger --> notifier
```
"""


class CheckDiagramTest(unittest.TestCase):
    def cats(self, result):
        return sorted(f["category"] for f in result["findings"])

    def test_agreeing_document_passes(self):
        result = check(CLEAN)
        self.assertTrue(result["ok"], result["findings"])
        self.assertEqual(result["total_findings"], 0)
        self.assertEqual(result["diagram_blocks"], 1)

    def test_node_missing_from_tables_caught(self):
        # `metrics` is in the graph but nobody declared it
        text = CLEAN.replace("  ledger --> notifier", "  ledger --> metrics")
        result = check(text)
        self.assertIn("undeclared_node", self.cats(result))
        self.assertTrue(any("metrics" in f["detail"] for f in result["findings"]))

    def test_table_row_missing_from_graph_is_not_flagged(self):
        # a table row no diagram draws is normal on real documents; whether the omission
        # matters is the lens's judgment call, not a set difference
        text = CLEAN.replace("| notifier | comms |\n", "| notifier | comms |\n| archiver | data |\n")
        result = check(text)
        self.assertNotIn("untraced_row", self.cats(result))

    def test_self_edge_caught(self):
        text = CLEAN.replace("  ledger --> notifier", "  ledger --> ledger")
        self.assertIn("self_edge", self.cats(check(text)))

    def test_duplicate_edge_caught(self):
        text = CLEAN.replace("  gateway --> ledger", "  gateway --> ledger\n  gateway --> ledger")
        self.assertIn("duplicate_edge", self.cats(check(text)))

    def test_distinct_ids_with_similar_names_not_self_edge(self):
        # `api-v1` and `api_v1` are distinct mermaid ids; normalizing them to compare
        # would wrongly connect two different nodes into a false self-edge
        text = CLEAN.replace("  gateway --> ledger", "  api-v1 --> api_v1")
        result = check(text)
        self.assertNotIn("self_edge", self.cats(result))

    def test_sequence_self_call_not_flagged(self):
        # `api ->> api: validate` is a normal sequence-diagram self-call, not a dependency
        # self-edge
        text = """# Seq

| Component | Owner |
| --- | --- |
| api | platform |

```mermaid
sequenceDiagram
  participant api
  api ->> api: validate
```
"""
        result = check(text)
        self.assertNotIn("self_edge", self.cats(result))

    def test_sequence_repeated_messages_not_duplicate(self):
        # two distinct messages between the same participants are normal in a sequence
        # diagram, not a duplicate dependency edge
        text = """# Seq

| Component | Owner |
| --- | --- |
| web | frontend |
| api | platform |

```mermaid
sequenceDiagram
  participant web
  participant api
  web ->> api: request one
  web ->> api: request two
```
"""
        result = check(text)
        self.assertNotIn("duplicate_edge", self.cats(result))

    def test_state_diagram_initial_final_transitions_recognized(self):
        # `[*]` is mermaid's pseudo-state for a state diagram's initial/final transition —
        # it must be recognized as a node, not leave the block unparsed
        text = """# State

```mermaid
stateDiagram-v2
  [*] --> Ready
  Ready --> [*]
```
"""
        result = check(text)
        self.assertNotIn("unparsed_diagram", self.cats(result))
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_chained_edge_fully_parsed(self):
        # `a --> b --> c` is two edges, not one; a regex that matches once per line drops
        # the second
        text = CLEAN.replace("  gateway --> ledger\n  ledger --> notifier", "  gateway --> ledger --> notifier")
        result = check(text)
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_unspaced_arrows_parsed(self):
        # `a-->b` is valid mermaid; a node pattern that admits `-` swallows the arrow's
        # dashes and the line yields no edge at all
        text = CLEAN.replace("  gateway --> ledger\n  ledger --> notifier", "  gateway-->ledger-->notifier")
        result = check(text)
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_unspaced_self_edge_caught(self):
        text = CLEAN.replace("  ledger --> notifier", "  ledger-->ledger")
        self.assertIn("self_edge", self.cats(check(text)))

    def test_hyphenated_id_with_unspaced_arrow(self):
        text = CLEAN.replace("| ledger | payments |", "| ledger-v2 | payments |").replace(
            "  gateway --> ledger\n  ledger --> notifier", "  gateway-->ledger-v2-.->notifier"
        )
        result = check(text)
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_unspaced_sequence_messages_parsed(self):
        text = """# Seq

| Component | Owner |
| --- | --- |
| web | frontend |
| api | platform |

```mermaid
sequenceDiagram
  web->>api: request
  api-->>web: response
```
"""
        result = check(text)
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_orphan_node_caught(self):
        text = CLEAN.replace("```mermaid\ngraph LR\n", "```mermaid\ngraph LR\n  notifier[Notifier]\n")
        text = text.replace("  ledger --> notifier\n", "")
        self.assertIn("orphan_node", self.cats(check(text)))

    def test_empty_diagram_block_caught(self):
        text = CLEAN.replace("  gateway --> ledger\n  ledger --> notifier\n", "")
        self.assertIn("unparsed_diagram", self.cats(check(text)))

    def test_naming_style_differences_are_not_findings(self):
        # a table saying "Gateway" and a graph saying "gateway" is the same entity
        text = CLEAN.replace("| gateway | platform |", "| Gateway | platform |")
        result = check(text)
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_mermaid_keywords_never_read_as_entities(self):
        text = CLEAN.replace(
            "```mermaid\ngraph LR\n",
            "```mermaid\nflowchart LR\n  subgraph core\n  end\n",
        )
        result = check(text)
        self.assertEqual([f for f in result["findings"] if "subgraph" in f["detail"].lower()], [])

    def test_pipes_inside_code_blocks_are_not_tables(self):
        text = CLEAN + "\n```bash\ncat x | grep y\n```\n"
        result = check(text)
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_document_with_no_diagram_is_silent(self):
        text = "# Doc\n\n| Component | Owner |\n| --- | --- |\n| gateway | platform |\n"
        result = check(text)
        self.assertTrue(result["ok"])
        self.assertEqual(result["diagram_blocks"], 0)

    def test_diagram_with_no_tables_still_checks_internals(self):
        # no tables to cross-check, but a self-edge is still a defect
        text = "# Doc\n\n```mermaid\ngraph LR\n  a --> a\n```\n"
        result = check(text)
        self.assertIn("self_edge", self.cats(result))
        self.assertNotIn("undeclared_node", self.cats(result))

    def test_sequence_participants_recognized(self):
        text = """# Seq

| Component | Owner |
| --- | --- |
| web | frontend |
| api | platform |

```mermaid
sequenceDiagram
  participant web
  participant api
  web ->> api: request
```
"""
        result = check(text)
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_prose_tables_are_not_entity_lists(self):
        # an Assumptions table's first column is prose; treating each row as an entity
        # would invent a phantom "missing from the diagram" finding per assumption
        text = (
            CLEAN
            + """
## Assumptions

| Assumption | If false |
| --- | --- |
| Reporting team owns the batch job | Scope grows by one component |

## Open Questions

| Question | Blocks |
| --- | --- |
| Does notifier have external subscribers? | notifier retirement |
"""
        )
        result = check(text)
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_graph_on_a_different_layer_is_not_cross_checked(self):
        # a build graph naming generated artifacts overlaps no table on purpose;
        # flagging every node would be noise
        text = (
            CLEAN
            + """
## Build Graph

```mermaid
graph LR
  shared-lib --> gateway-v2
```
"""
        )
        result = check(text)
        self.assertEqual([f for f in result["findings"] if f["category"] == "undeclared_node"], [])

    def test_partial_overlap_still_flags_the_omission(self):
        # a graph that names two known components and one unknown is the real case
        text = CLEAN.replace("  ledger --> notifier", "  ledger --> notifier\n  notifier --> metrics")
        result = check(text)
        self.assertIn("undeclared_node", self.cats(result))
        self.assertTrue(any("metrics" in f["detail"] for f in result["findings"]))

    def test_decision_diamond_is_not_a_missing_component(self):
        # `gate{ok?}` is a mermaid rhombus — flow control, not a system component — so it
        # has no table row on purpose and must not be flagged as an undeclared node
        text = CLEAN.replace(
            "  ledger --> notifier",
            "  ledger --> gate{ok?}\n  gate -->|yes| notifier",
        )
        result = check(text)
        self.assertEqual([f for f in result["findings"] if "gate" in f["detail"]], [])

    def test_edge_label_text_not_read_as_node(self):
        # `A -- charges --> B` is an edge labeled "charges", not three nodes; `charges`
        # must never surface as a node, let alone an undeclared one
        text = CLEAN.replace("  gateway --> ledger", "  gateway -- charges --> ledger")
        result = check(text)
        self.assertEqual([f for f in result["findings"] if "charges" in f["detail"]], [])

    def test_class_shorthand_not_read_as_node(self):
        # `orders:::hot` applies a CSS class named "hot" to node `orders` — `hot` is not
        # a node and must never surface as one, undeclared or otherwise
        text = CLEAN.replace("  gateway --> ledger", "  gateway:::hot --> ledger")
        result = check(text)
        self.assertEqual([f for f in result["findings"] if "hot" in f["detail"]], [])

    def test_commented_out_edge_not_parsed(self):
        # a `%%` comment runs to end of line; an edge inside one is not live and must not
        # be parsed, let alone flagged
        text = CLEAN.replace("```mermaid\ngraph LR\n", "```mermaid\ngraph LR\n  %% gateway --> missing\n")
        result = check(text)
        self.assertEqual([f for f in result["findings"] if "missing" in f["detail"]], [])

    def test_class_and_er_diagrams_are_not_flagged_unparsed(self):
        # the parser doesn't understand these kinds; silence beats a bogus finding
        for body in ("classDiagram\n  Animal <|-- Dog", "erDiagram\n  CUSTOMER ||--o{ ORDER : places"):
            result = check(f"# Doc\n\n```mermaid\n{body}\n```\n")
            self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_bidirectional_edge_parsed(self):
        text = CLEAN.replace("  gateway --> ledger", "  gateway <--> ledger")
        result = check(text)
        self.assertNotIn("unparsed_diagram", self.cats(result))
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_hyphenated_edge_label_not_read_as_node(self):
        for label in ("top-up", "read-only", "user visible", "fire-and-forget now"):
            text = CLEAN.replace("  gateway --> ledger", f"  gateway -- {label} --> ledger")
            result = check(text)
            self.assertEqual(result["total_findings"], 0, (label, result["findings"]))

    def test_chain_after_plain_arrow_not_swallowed_as_label(self):
        # `a --> b --> c` must stay two edges; a label regex must not eat `> b`
        result = check(
            CLEAN.replace("  gateway --> ledger\n  ledger --> notifier", "  gateway --> ledger --> notifier")
        )
        self.assertEqual(result["total_findings"], 0, result["findings"])

    def test_indented_fence_is_checked(self):
        text = "- item\n\n  ```mermaid\n  graph LR\n    a --> a\n  ```\n"
        result = check(text)
        self.assertEqual(result["diagram_blocks"], 1)
        self.assertIn("self_edge", self.cats(result))

    def test_fence_indented_four_spaces_is_a_code_sample(self):
        text = "    ```mermaid\n    graph LR\n      a --> a\n    ```\n"
        self.assertEqual(check(text)["diagram_blocks"], 0)

    def test_nested_shapes_keep_their_edges(self):
        for shape in ("((db))", "{{route}}", "[(store)]", ">flag]", '["a [b]"]'):
            result = check(f"```mermaid\ngraph LR\n  a{shape} --> a\n```\n")
            self.assertEqual(self.cats(result), ["self_edge"], (shape, result["findings"]))

    def test_sequence_async_and_lost_messages_are_edges(self):
        for arrow in ("-)", "--)", "-x", "--x", "->>+", "<<->>"):
            text = f"```mermaid\nsequenceDiagram\n  participant a\n  participant b\n  a{arrow}b: go\n```\n"
            result = check(text)
            self.assertEqual(result["total_findings"], 0, (arrow, result["findings"]))

    def test_ampersand_groups_expand_to_every_edge(self):
        for line in ("a & b --> c\n  a --> c", "c --> a & b\n  c --> b"):
            result = check(f"```mermaid\ngraph LR\n  {line}\n```\n")
            self.assertEqual(self.cats(result), ["duplicate_edge"], (line, result["findings"]))

    def test_tilde_fence_is_checked(self):
        result = check("~~~mermaid\ngraph LR\n  a --> a\n~~~\n")
        self.assertEqual(result["diagram_blocks"], 1)
        self.assertIn("self_edge", self.cats(result))

    def test_table_without_outer_pipes_is_read(self):
        text = "Component | Owner\n---|---\na | x\nb | y\n\n```mermaid\ngraph LR\n  a --> b\n  a --> z\n```\n"
        details = [f["detail"] for f in check(text)["findings"]]
        self.assertEqual(details, ["'z' appears in the diagram but in no table row"])

    def test_missing_file_reports_error_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "out.json"
            self.assertEqual(main(["/nonexistent-doc.md", "-o", str(report)]), 1)
            payload = json.loads(report.read_text())
        self.assertFalse(payload["ok"])
        self.assertIn("not found", payload["error"])


if __name__ == "__main__":
    unittest.main()
