"""Tests for lint_modernization_roadmap.py.

Run: uv run --frozen python -B -m pytest tests/method/bmod-method/test_lint_modernization_roadmap.py

The roadmap under test: a clean roadmap lints empty; the linter catches exactly the
mechanical defects a prompt is unreliable at — a cutover cycle, a Retire with no
decommission criteria, a ramp with no thresholds, components that fall between
sections, and literal placeholders that survived into the final document.
"""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "skills/method/bmod-method/scripts/lint_modernization_roadmap.py"

_SPEC = importlib.util.spec_from_file_location("lint_modernization_roadmap", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
lint_modernization_roadmap = importlib.util.module_from_spec(_SPEC)
sys.modules["lint_modernization_roadmap"] = lint_modernization_roadmap
_SPEC.loader.exec_module(lint_modernization_roadmap)

lint = lint_modernization_roadmap.lint
main = lint_modernization_roadmap.main

CLEAN = """---
title: 'Demo Modernization'
template: modernization-roadmap
status: final
---

## Component inventory

| Component | Current stack/version | Driver | Coupling |
| --- | --- | --- | --- |
| claims-intake | WebLogic 12c | EOL 2027-03 | claims-db |
| claims-db | Oracle 11g | EOL | — |
| notify-svc | Java 8 / Quartz | velocity | claims-intake |

## Gap analysis

| Component | Gap | Violates | Load-bearing because |
| --- | --- | --- | --- |
| claims-intake | No horizontal scale | AD-3 | Blocks peak-load capability |
| claims-db | No logical replication | AD-7 | Blocks zero-downtime cutover |
| notify-svc | Unsupported scheduler | AD-9 | Target has native eventing |

## Strategy per component

### claims-intake — Refactor

- **Rollout mechanism:** Progressive ramp with rollback steps
- **Risk tier:** High

### claims-db — Replatform

- **Rollout mechanism:** Direct cutover
- **Risk tier:** Medium

### notify-svc — Retire

- **Rollout mechanism:** Direct cutover
- **Risk tier:** Low

## Build graph

```mermaid
graph LR
  shared-lib --> claims-intake-v2
```

## Cutover graph

```mermaid
graph LR
  claims-db --> claims-intake
  claims-intake --> notify-svc
```

## Wave sequencing

| Wave | Components | Blocked by | Can run in parallel with |
| --- | --- | --- | --- |
| wave-1 | claims-db | none | none |
| wave-2 | claims-intake | wave-1 | none |
| wave-3 | notify-svc | wave-2 | none |

## Wave advance and rollback criteria

| Wave / Step | Advance criteria (checked before next step) | Rollback triggers (monitored during the step) |
| --- | --- | --- |
| wave-2 / 10% | Error rate <= baseline + 0.1% | Error rate > baseline + 0.5% |

## Decommission criteria

| Component | Traffic drained | Data migrated & verified | Rollback window elapsed | Downstream consumers migrated |
| --- | --- | --- | --- | --- |
| notify-svc | 0 jobs for 7d | Schedules ported, parity verified | 14d elapsed | claims-intake on native eventing |
"""

DECOMMISSION_ROW = (
    "| notify-svc | 0 jobs for 7d | Schedules ported, parity verified"
    " | 14d elapsed | claims-intake on native eventing |\n"
)
RAMP_ROW = "| wave-2 / 10% | Error rate <= baseline + 0.1% | Error rate > baseline + 0.5% |"


def cats(result):
    return sorted(f["category"] for f in result["findings"])


class LintModernizationRoadmapTest(unittest.TestCase):
    def test_clean_roadmap_passes(self):
        result = lint(CLEAN)
        self.assertTrue(result["ok"], result["findings"])
        self.assertEqual(result["total_findings"], 0)

    def test_cutover_cycle_caught(self):
        text = CLEAN.replace(
            "  claims-intake --> notify-svc",
            "  claims-intake --> notify-svc\n  notify-svc --> claims-db",
        )
        self.assertIn("wave_cycle", cats(lint(text)))

    def test_chained_cutover_cycle_caught(self):
        # `a --> b --> a` on one line is a cycle too; a regex that matches once per line
        # would see only the first edge and miss it
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db --> claims-intake --> claims-db",
        )
        self.assertIn("wave_cycle", cats(lint(text)))

    def test_unspaced_cutover_cycle_caught(self):
        # `a-->b-->a` is valid mermaid; a node pattern that admits `-` swallows the arrow's
        # dashes, sees no edges, and reports an empty graph instead of the cycle
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db-->claims-intake-->claims-db",
        )
        result = lint(text)
        self.assertIn("wave_cycle", cats(result))
        self.assertNotIn("empty_graph", cats(result))

    def test_unspaced_acyclic_cutover_passes(self):
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db-->claims-intake-->notify-svc",
        )
        self.assertTrue(lint(text)["ok"], lint(text)["findings"])

    def test_semicolon_separated_edges_both_parsed(self):
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db --> claims-intake; claims-intake --> notify-svc",
        )
        result = lint(text)
        self.assertNotIn("empty_graph", cats(result))
        self.assertNotIn("wave_cycle", cats(result))

    def test_lengthened_arrow_cycle_caught(self):
        # mermaid lets authors add extra dashes to make room for a label (`--->`,
        # `---->`); a fixed-length arrow pattern reads the extra dashes as a headless
        # `---` plus a stray `>`, finds no edges, and reports an empty graph instead of
        # parsing the arrow — which also hides a real cycle behind it
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db ---> claims-intake\n  claims-intake ----> notify-svc\n  notify-svc --> claims-db",
        )
        result = lint(text)
        self.assertNotIn("empty_graph", cats(result))
        self.assertIn("wave_cycle", cats(result))

    def test_dotted_and_thick_arrow_cycle_caught(self):
        # `-.->` (dotted, optionally labeled) and `==>`/`====>` (thick) are edges too
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db -.->|soft| claims-intake\n  claims-intake ====> notify-svc\n  notify-svc ==> claims-db",
        )
        result = lint(text)
        self.assertNotIn("empty_graph", cats(result))
        self.assertIn("wave_cycle", cats(result))

    def test_fan_out_edge_not_lost(self):
        # `a --> b & c` fans out to two edges; a parser that only reads the node id
        # immediately after the arrow drops the edge to `c` (here, the fan-out edge back
        # to claims-db is what closes the cycle, so losing it would hide the cycle)
        text = CLEAN.replace(
            "  claims-intake --> notify-svc",
            "  claims-intake --> notify-svc & claims-db",
        )
        self.assertIn("wave_cycle", cats(lint(text)))

    def test_retire_without_decommission_criteria_caught(self):
        text = CLEAN.replace(DECOMMISSION_ROW, "")
        self.assertIn("retire_no_criteria", cats(lint(text)))

    def test_retire_with_name_only_decommission_row_caught(self):
        # a row that names the component but leaves every required cell blank is not a
        # decommission decision
        text = CLEAN.replace(
            DECOMMISSION_ROW,
            "| notify-svc | | | | |\n",
        )
        self.assertIn("retire_no_criteria", cats(lint(text)))

    def test_progressive_ramp_without_criteria_caught(self):
        text = CLEAN.replace(RAMP_ROW + "\n", "")
        self.assertIn("ramp_no_criteria", cats(lint(text)))

    def test_ramp_row_present_but_empty_caught(self):
        # a row naming the wave but leaving both threshold cells blank must not count as
        # coverage — it is the same defect as no row at all
        text = CLEAN.replace(RAMP_ROW, "| wave-2 / 10% | | |")
        self.assertIn("ramp_no_criteria", cats(lint(text)))

    def test_identical_advance_and_rollback_thresholds_caught(self):
        # advance and rollback fire at different times; identical values mean one is wrong
        text = CLEAN.replace(
            RAMP_ROW,
            "| wave-2 / 10% | Error rate <= baseline + 0.1% | Error rate <= baseline + 0.1% |",
        )
        self.assertIn("ramp_no_criteria", cats(lint(text)))

    def test_gap_without_strategy_caught(self):
        text = CLEAN.replace(
            "### claims-db — Replatform\n\n- **Rollout mechanism:** Direct cutover\n- **Risk tier:** Medium\n\n",
            "",
        )
        self.assertIn("orphan_component", cats(lint(text)))

    def test_unknown_component_reported_once(self):
        # a component in Gap Analysis but in neither Inventory nor Strategy is one defect,
        # not two — a linter that double-reports trains reviewers to skim it
        text = CLEAN.replace(
            "| notify-svc | Unsupported scheduler | AD-9 | Target has native eventing |",
            "| notify-svc | Unsupported scheduler | AD-9 | Target has native eventing |\n"
            "| ghost-svc | Unsupported runtime | AD-9 | Blocks the wave |",
        )
        ghost = [f for f in lint(text)["findings"] if "ghost-svc" in f["detail"]]
        self.assertEqual(len(ghost), 1, ghost)

    def test_strategy_without_gap_not_flagged(self):
        # the template requires a strategy for every unit WITH a gap, not the converse —
        # flagging the reverse would enforce a rule the roadmap never states
        text = CLEAN.replace(
            "| notify-svc | Unsupported scheduler | AD-9 | Target has native eventing |\n",
            "",
        )
        self.assertNotIn("orphan_component", cats(lint(text)))

    def test_empty_cutover_graph_caught(self):
        text = CLEAN.replace("  claims-db --> claims-intake\n  claims-intake --> notify-svc\n", "")
        self.assertIn("empty_graph", cats(lint(text)))

    def test_reversed_waves_caught(self):
        text = CLEAN.replace(
            "| wave-1 | claims-db | none | none |\n| wave-2 | claims-intake | wave-1 | none |",
            "| wave-1 | claims-intake | none | none |\n| wave-2 | claims-db | wave-1 | none |",
        )
        self.assertIn("wave_order", cats(lint(text)))

    def test_dependency_in_same_wave_caught(self):
        text = CLEAN.replace("| wave-2 | claims-intake |", "| wave-1 | claims-intake |")
        self.assertIn("wave_order", cats(lint(text)))

    def test_unscheduled_graph_component_caught(self):
        text = CLEAN.replace("| wave-3 | notify-svc | wave-2 | none |\n", "")
        self.assertIn("wave_order", cats(lint(text)))

    def test_ampersand_in_label_not_a_fanout(self):
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            '  claims-db["API & claims-intake"] --> claims-intake\n  claims-intake --> notify-svc',
        )
        self.assertNotIn("wave_cycle", cats(lint(text)))

    def test_fanout_still_expands(self):
        edges = lint_modernization_roadmap.parse_mermaid_edges("a --> b & c")
        self.assertEqual(sorted(edges), [("a", "b"), ("a", "c")])

    def test_nodes_without_edges_not_empty(self):
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db[Claims DB]\n  claims-intake",
        )
        self.assertNotIn("empty_graph", cats(lint(text)))

    def test_inventory_component_missing_everywhere_caught(self):
        text = CLEAN.replace(
            "| notify-svc | Java 8 / Quartz | velocity | claims-intake |",
            "| notify-svc | Java 8 / Quartz | velocity | claims-intake |\n| forgotten-svc | Java 6 | EOL | — |",
        )
        findings = lint(text)["findings"]
        self.assertTrue([f for f in findings if "forgotten-svc" in f["detail"]])

    def test_frontmatter_with_bom_and_trailing_space_fence(self):
        text = "\ufeff" + CLEAN.replace("---\ntitle", "---  \ntitle", 1)
        self.assertTrue(lint(text)["ok"], lint(text)["findings"])

    def test_placeholder_marker_caught(self):
        text = CLEAN.replace("Blocks peak-load capability", "TBD")
        self.assertIn("placeholder", cats(lint(text)))

    def test_mermaid_node_names_not_read_as_components(self):
        # graph node ids live in a fenced block; they must not surface as orphan components
        findings = lint(CLEAN)["findings"]
        self.assertEqual([f for f in findings if "shared-lib" in f["detail"]], [])

    def test_cycle_detected_through_labeled_edges(self):
        # a labeled edge (`a -->|why| b`) must still parse — otherwise the cycle is missed
        # and the block is falsely reported empty
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db -->|shares data| claims-intake\n  claims-intake -->|calls| claims-db",
        )
        result = lint(text)
        self.assertIn("wave_cycle", cats(result))
        self.assertNotIn("empty_graph", cats(result))

    def test_cycle_detected_through_node_shapes(self):
        # a node shape on the source (`a[Label] --> b`) must not defeat edge parsing
        text = CLEAN.replace(
            "  claims-db --> claims-intake\n  claims-intake --> notify-svc",
            "  claims-db[Claims DB] --> claims-intake\n  claims-intake --> claims-db",
        )
        self.assertIn("wave_cycle", cats(lint(text)))

    def test_backticked_names_match_plain_table_rows(self):
        # `notify-svc` in a heading is the same component as notify-svc in a table;
        # normalization must prevent false retire_no_criteria / orphan findings
        text = CLEAN.replace("### notify-svc — Retire", "### `notify-svc` — Retire")
        result = lint(text)
        self.assertNotIn("retire_no_criteria", cats(result))
        self.assertNotIn("orphan_component", cats(result))

    def test_ramp_component_in_uncovered_wave_is_flagged(self):
        # claims-intake (progressive ramp) sits in wave-2, which has a criteria row.
        # Move it to a wave with none: the ramp must be flagged even though wave-2 is covered.
        text = CLEAN.replace(
            "| wave-2 | claims-intake | wave-1 | none |",
            "| wave-3 | claims-intake | wave-1 | none |",
        )
        self.assertIn("ramp_no_criteria", cats(lint(text)))

    def test_rejected_ramp_in_alternatives_not_flagged(self):
        # only the chosen rollout mechanism makes a component a ramp; naming a rejected
        # ramp under "Alternatives considered" must not demand ramp criteria for it
        text = CLEAN.replace(
            "- **Rollout mechanism:** Direct cutover\n- **Risk tier:** Medium",
            "- **Rollout mechanism:** Direct cutover\n- **Risk tier:** Medium\n"
            "- **Alternatives considered:** Progressive ramp — rejected, the store cannot split writes",
        )
        result = lint(text)
        self.assertTrue(result["ok"], result["findings"])

    def test_missing_document_reports_error_not_crash(self):
        # a missing input is a failure: exit non-zero, and still report it in the JSON
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "out.json"
            self.assertEqual(main(["/nonexistent-roadmap.md", "-o", str(report)]), 1)
            payload = json.loads(report.read_text())
        self.assertFalse(payload["ok"])
        self.assertIn("not found", payload["error"])


if __name__ == "__main__":
    unittest.main()
