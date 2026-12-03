---
tracker_id: ""   # with remote (url): set at publish on a tracker; cut on the repo store
type: epic
title: "[Outcome of this epic]"
parent: ""   # parent initiative folder name; cut on a standalone epic
covers: []   # parent CAP-N, E01.., or legacy R<n> IDs this epic owns; cut on a standalone epic
okrs: []   # OKR-N IDs this epic moves
invariants: []   # binding INV-N IDs from parent or local invariants
sources: []   # every input SPEC derived from, paths from {project-root}; re-read on update; never the memlog
companions: []   # files downstream reads beside this epic (`prd-epic`, `DESIGN.md`, `EXPERIENCE.md`, `arch-epic`, `contract.yaml`)
after: []   # sibling epic folders this whole epic waits on; story order lives in tickets.toml
# status: in-progress | done | dropped  (added when the first ticket starts)
refined: false   # false while unrefined (thin from slicing or standalone intake); true or cut once Requirements settle
risk: [low|medium|high; best guess until sliced, then stories' highest]
---

<!-- Unrefined epic (`refined: false`): holds Description, Outcome, OKRs, Invariants, Boundaries, known `Done when`, parent `References`, `covers`, `okrs`, `invariants`, and `after`. Refined epic: adds verbatim EARS `Requirements` and `Story Coverage Matrix`. Keep full PRD journeys and mockups backlinked in `sources:` or `companions:`. -->

# [Title]

## Description

[One short paragraph: what works when this epic ships and why, linking inputs or parent.]

## Outcome

[One active-voice sentence: who benefits, what changes for them, and the target measure when stated.]

## OKRs

<!-- Target `OKR-N` rows copied verbatim from parent PRD or settled for a standalone epic. -->

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | [Measure] | [Baseline] | [Floor] | [Target] | [Stretch] | [Signal and cadence] | [S1] |

## Invariants

<!-- Binary rules in EARS Ubiquitous or Unwanted syntax (`INV-N` preserved verbatim). Active voice, named subject, <= 25 words, zero vague qualifiers. -->

- **INV-1 — [Short handle]:** [Subject] shall [always-true rule].
- **INV-2 — [Failure handle]:** IF [unwanted condition], THEN [Subject] shall [response].

## Requirements

<!-- Preserve `E0X-REQ-xx` or standalone `REQ-NN` IDs verbatim (legacy `E0X-FR-xx` / `R<n>` accepted when updating older trees). Include happy-path behavior, `IF ... THEN` failure paths, and `(OKR-N)` measurement clauses. One `shall` per line, active voice, named subject, <= 25 words, zero vague qualifiers. -->

- **E01-REQ-01 — [Short handle]:** WHEN [trigger], [the system] shall [observable response].
- **E01-REQ-02 — [Failure handle]:** IF [unwanted condition], THEN [the system] shall [observable recovery].
- **E01-REQ-03 (OKR-1) — [Measurement handle]:** WHEN [event finishes], [telemetry] shall record [metric payload].

## Story Coverage Matrix

<!-- Map 100% of active `E0X-REQ-xx` / `REQ-NN` clauses, `(OKR-N)` measurement clauses, and binding `INV-N` invariants to owning stories (or `Parked:` in Notes). -->

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **S1** | [End-to-end slice summary] | [E01-REQ-01, E01-REQ-02, E01-REQ-03] | [INV-1, INV-2] | [OKR-1] |

## Done when

<!-- Three to six verifiable end checks tied to target `OKR-N` band, instrumentation, and integrated capability delivery. -->

- [Measurable end check referencing `OKR-N` and `INV-N`.]

## Boundaries

<!-- Sibling epic boundaries, local non-goals, and touch points (`- Touch point: [unit] — [usage]; owner: epic-[slug]`). -->

- Non-goal: [Excluded scope.]

## References

<!-- `type — location, section`, using `{project-root}`-relative paths or URLs. -->

- [parent — path/to/initiative.md, section Capabilities]
- [prd — path/to/prd-epic.md, section Requirements]

## Notes

<!-- Unsettled items only (`Assumption:`, `Open question:`, `Unknown:`, `Parked:`, `Decision:`, `Source conflict:`, `Waits on ... because:`, `Dropped:`). Cut if empty. -->

- Assumption: [Unconfirmed choice; once confirmed, move to a dated Decision.]
- Open question: [Unsettled question and owner.]
