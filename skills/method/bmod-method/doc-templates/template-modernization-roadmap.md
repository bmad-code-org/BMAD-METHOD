---
title: ""
template: modernization-roadmap
version: 1.0.0
category: risk-and-ops
description: "Phased, risk-tiered roadmap for moving a legacy system's components to their target architecture — per-component strategy, wave sequencing, and decommission criteria."
not_for: "A single system's data/platform/API migration mechanics (`migration-plan`); greenfield system architecture (`arch-spine`)."
agents: [bmad-agent-architect]
facilitation_order: [scope-and-drivers, component-inventory, gap-analysis, strategy-per-component, validation-channels, build-graph, cutover-graph, wave-sequencing, wave-advance-and-rollback-criteria, decommission-criteria, assumptions, open-questions, summary]
guidance: guidance-method.md
rubric: rubric-architecture.md
lint: uv run "{project-root}/_bmad/method/scripts/lint_modernization_roadmap.py" "{doc}"
status: draft
created: ""
updated: ""
---

<!-- purpose: Teams moving from current-state to target architecture need a repeatable way to sequence that work — per-component migration strategy, rollout mechanism, and decommission criteria — rather than ad hoc planning for each modernization effort. -->

<!-- stance:
  - Decisions, not rationale (rationale lives in the memlog).
  - Strategy and rollout mechanism are separate axes; decide both.
  - A retirement with no Decommission Criteria row is not yet a decision.
-->

<!-- opening: Read the current-state source (project context / scan this diffs from) and the target-state source (ARCHITECTURE-SPINE.md or equivalent this diffs against) first; ask what system or component set this roadmap governs. -->

<!-- inputs: Current-state source (project-context / scan this diffs from) and target-state source (path to ARCHITECTURE-SPINE.md or equivalent this diffs against). -->

<!-- writing:
  - This is a shape, not a script: keep only the sections this roadmap needs. A single-component migration may be just Inventory + one Wave; a platform-wide modernization earns the full shape.
  - Build Graph and Cutover Graph are authored as valid mermaid; the cutover graph is never an empty or placeholder graph. Wave Advance & Rollback Criteria thresholds are numeric and falsifiable, never "make sure it's working."
-->

<!-- done when: Every in-scope component has a strategy, rollout mechanism, and risk tier; the cutover graph has no cycle and matches the wave table; every Retire has a decommission row; every progressive ramp has concrete advance/rollback thresholds; and legacy teardown has a clean gate instead of lingering forever. -->

# {title}

## Table of Contents

## Summary
<!-- built: from the completed roadmap below.
  - Done when an operator or release lead sees the shape and risk controls at a glance.
-->

## Scope and drivers
<!-- One paragraph: what's in scope, and the drivers pulling it toward modernization (EOL, compliance, cost, velocity, incident history). A component with no driver here doesn't belong in the inventory below. -->

## Component inventory
<!-- Every unit in scope. Cut rows for anything with no gap against the target — this table is not a full asset registry. -->

| Component | Current stack/version | Driver | Coupling |
| --- | --- | --- | --- |
| {component} | {stack + version} | {EOL / compliance / cost / velocity} | {what it's coupled to} |

## Gap analysis
<!-- One row per component with a real gap. Cite the target AD it violates when one applies. -->

| Component | Gap | Violates | Load-bearing because |
| --- | --- | --- | --- |
| {component} | {current vs target mismatch} | {AD-n or capability} | {why this blocks something, not just differs} |

## Strategy per component
<!-- One block per component in scope. Alternatives considered are shown, not silently decided — this is where the load-bearing calls live. Strategy and rollout mechanism are separate axes; decide both. -->

### {component} — {Rehost | Replatform | Refactor | Rebuild | Replace | Retire}

- **Rollout mechanism:** {Direct cutover | Parallel-run validation then cutover | Progressive ramp with rollback steps}
- **Risk tier:** {tier, from risk rubric below}
- **Alternatives considered:** {other strategies and mechanisms weighed and why they lost}
- **Rationale:** {why this strategy, this mechanism, this tier}

<!-- Risk-Tiering Rubric — used here to assign a risk tier to each modernization decision. Teams can extend or replace this template to add axes (e.g. regulatory exposure) or change weights — the shape is a starting point, not a fixed formula.

Axes:

| Axis | Low | Medium | High |
| --- | --- | --- | --- |
| **Business criticality** | Internal tool, low usage | Customer-facing, moderate volume | Revenue-critical or compliance-bound |
| **Blast radius** | Isolated component, few consumers | Several internal consumers | Widely depended-on, cross-team |
| **Rollback difficulty** | Feature-flaggable, instant revert | Requires redeploy, minutes of downtime | Data migration involved, rollback is lossy or slow |

Tiering: take the highest axis score, not the average — a component that's low-criticality but has a lossy-rollback data migration is High tier, not Medium. A single hard-to-reverse axis dominates the risk regardless of the others.

  - Low tier — all three axes Low. Safe to batch into a larger wave; parallel execution is fine.
  - Medium tier — any one axis Medium, none High. Sequence with a clear rollback plan; can run alongside other Medium/Low work in the same wave.
  - High tier — any one axis High. Gets its own wave or a clearly isolated slot within one, an explicit rollback plan logged before the wave starts, and — where the org's `persistent_facts` name a change-freeze window — scheduling outside it.

Using the tier: the tier feeds two things directly: how much isolation a wave needs (a High-tier component doesn't share a wave with unrelated risky work) and how much decommission rigor applies (a High-tier retirement needs every row in Decommission Criteria verified before close, not just asserted). -->

## Validation channels
<!-- optional. Present only for components whose rollout mechanism is parallel-run or progressive-ramp with a comparison step. The channel doing the comparing is itself a component with a failure mode — give it the same rigor as anything else in scope. Cut this section if no component needs it. -->

| Component | Compares | Correlation key | Correlation window | On dropped/unmatched event |
| --- | --- | --- | --- | --- |
| {component} | {old path output vs new path output} | {stable identity, never timestamp} | {bounded window} | {reconciliation rule — never silently discarded} |

## Build graph
<!-- optional. Tooling/artifact build order — what must exist before something else can be built. Distinct from the cutover graph below; do not use this to sequence waves. Author as valid mermaid; cut if the roadmap doesn't generate its own tooling. -->

```mermaid
graph LR
```

## Cutover graph
<!-- Real production dependencies only — each one is traceable to a memlog `dependency` entry tagged `cutover`. This graph, not the build graph, drives Wave Sequencing below. Author as valid mermaid; never an empty or placeholder graph. -->

```mermaid
graph LR
```

## Wave sequencing
<!-- Waves grounded in the cutover graph above. Note which waves can run in parallel. -->

| Wave | Components | Blocked by | Can run in parallel with |
| --- | --- | --- | --- |
| {wave-n} | {components} | {upstream wave or "none"} | {other wave or "none"} |

## Wave advance and rollback criteria
<!-- optional. Present only for waves using a progressive-ramp rollout mechanism. Advance criteria are checked once before moving to the next step; rollback triggers are monitored continuously during the step — keep them in separate columns, they fire at different times. Numeric and falsifiable, never "make sure it's working." -->

| Wave / Step | Advance criteria (checked before next step) | Rollback triggers (monitored during the step) |
| --- | --- | --- |
| {wave-n / step} | {numeric threshold} | {numeric threshold, distinct from advance criteria} |

## Decommission criteria
<!-- Every component marked Retire above gets a row. A retirement with no row here is not yet a decision. -->

| Component | Traffic drained | Data migrated & verified | Rollback window elapsed | Downstream consumers migrated |
| --- | --- | --- | --- | --- |
| {component} | {condition} | {condition} | {condition} | {condition} |

## Assumptions
<!-- Every assumption paired with its concrete consequence if false — never a bare list of things believed true. -->

| Assumption | If false |
| --- | --- |
| {assumption} | {concrete consequence, not "risk increases"} |

## Open questions
<!-- optional. Real gaps needing a human decision — never invented answers. -->
