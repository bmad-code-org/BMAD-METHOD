---
tracker_id: ""   # with remote (url): set at publish on a tracker; cut on the repo store
type: [program | initiative]
title: "[Outcome of this program or initiative]"
parent: ""   # parent program or initiative folder name; cut on a top-level container
covers: []   # child initiative: parent INIT-01.. or legacy R<n> IDs it owns; cut on a top-level container
okrs: []   # OKR-N IDs owned or moved at this altitude
sources: []   # every input SPEC derived from, paths from {project-root}; re-read on update; never the memlog
companions: []   # files downstream reads beside this container, paths from {project-root}
after: []   # child initiative: sibling folders it waits on; build order lives in tickets.toml
# status: in-progress | done | dropped  (added when the first child starts)
risk: [low|medium|high; best guess until sliced, then children's highest]
---

<!-- Container contract: hold only the reconciled contract — Outcome, OKRs, verbatim Capabilities (`INIT-01..`, `CAP-N`, `E01..`), EARS Invariants, `Done when`, Boundaries, typed `References`, and `Notes`. Keep full PRD prose, journeys, and architecture backlinked in `sources:` or `companions:`. -->

# [Title]

## Description

[One short paragraph: what is true when this program or initiative completes and why, linking inputs or parent.]

## Outcome

[One active-voice sentence: who benefits, what changes for them, and the target measure when stated.]

## OKRs

<!-- Preserve `OKR-N` IDs, Passable/Good/Excellent bounds, and measurement rules verbatim from the parent PRD or source. -->

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Children |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | [Measure] | [Baseline] | [Floor] | [Target] | [Stretch] | [Signal and cadence] | [INIT-01 / E01] |

## Capabilities

<!-- Preserve upstream `INIT-01..` (program), `CAP-N` / `E01..` (initiative), or `BR-N` / `R<n>` (non-PRD/legacy) IDs verbatim without renumbering. -->

| ID | Capability / Workstream | Owning Children | OKRs Moved |
| --- | --- | --- | --- |
| [CAP-1 / INIT-01 / E01] | [Short handle and outcome summary] | [E01 / initiative-slug] | [OKR-1] |

## Invariants

<!-- Binary rules in EARS Ubiquitous or Unwanted syntax (`INV-N` / `RULE-N` preserved verbatim). Active voice, named subject, <= 25 words, zero vague qualifiers. -->

- **INV-1 — [Short handle]:** [Subject] shall [always-true rule].
- **INV-2 — [Failure handle]:** IF [unwanted condition], THEN [Subject] shall [response].

## Done when

<!-- Three to six verifiable end checks tied to `OKR-N` Passable/Good bounds, rollout gates, and production measurement. -->

- [Measurable completion check referencing `OKR-N` and `INV-N`.]

## Boundaries

<!-- Explicit non-goals, cross-domain limits, and consumed touch points (`- Touch point: [unit] — [usage]; owner: [child]`). -->

- Non-goal: [Explicitly excluded scope.]

## References

<!-- `type — location, section`, using `{project-root}`-relative paths or URLs. -->

- [prd — path/to/prd.md, section Capabilities Matrix]
- [companion — path/to/companion.md]

## Notes

<!-- Unsettled items only (`Assumption:`, `Open question:`, `Unknown:`, `Parked:`, `Decision:`, `Source conflict:`, `Waits on ... because:`, `Dropped:`). Cut if empty. -->

- Assumption: [Unconfirmed choice; once confirmed, move to a dated Decision.]
- Open question: [Unsettled question and owner.]
