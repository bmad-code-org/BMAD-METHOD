---
tracker_id: ""   # with remote (url): set by `tickets.py mirror`; cut on the repo store
id: 0   # tickets.toml entry id, or the folder's next_id if none
type: story
title: "[What works when done]"
parent: ""   # epic folder name, or initiative folder when there are no epics; cut on standalone backlog/ story
covers: []   # parent epic E0X-REQ-xx / REQ-NN IDs, initiative CAP-N IDs when no epics exist, or legacy R<n>; cut on standalone backlog/ story
okrs: []   # OKR-N IDs this story advances or measures
invariants: []   # binding INV-N IDs enforced by this story
context: []   # governing material the builder must read, as project-relative paths or durable external links
after: []   # prerequisites only: sibling id, "<epic id>.<entry id>", or epic-<slug>
assignee: ""   # tracker assignee via `tickets.py mirror`; cut on the repo store
# status, assignee, blocked_at, blocked_reason live in the plan beside this file, not here
refined: false   # true once the user approves Requirements and Verification
hitl: false   # true when a person executes part of the work
risk: [low|medium|high]
---

<!-- Refined Story: flat atomic EARS clauses citing verbatim parent `E0X-REQ-xx` / `REQ-NN` and `(OKR-N)` measurement IDs, binding `INV-N`, and compact verification. Standalone `backlog/` stories use local `REQ-01..` IDs. Leave done or dropped tickets unchanged. -->

# [Title]

## Description

[What changes and where in the product, by the pyramid principle: lead with the main point, then group the supporting points under it, each group labelled. The reader has not read the epic and knows nothing about the project yet. Try to keep it under 300 tokens, for the reader's attention and the context window.]

## Requirements

<!-- Flat atomic EARS clauses (one `shall` per item, active voice, named subject, zero vague qualifiers). Cite parent `E0X-REQ-xx` / `REQ-NN` verbatim and tag OKR measurement lines with `(OKR-N)`. Include `IF ... THEN` failure paths. Pulled unrefined stories hold `Verify:` until refined. -->

- **E01-REQ-01 — [Short handle]:** WHEN [trigger], [the system] shall [observable response].
- **E01-REQ-02 — [Failure handle]:** IF [unwanted condition], THEN [the system] shall [observable error or fallback].
- **E01-REQ-03 (OKR-1) — [Measurement handle]:** WHEN [flow finishes], [telemetry] shall record [metric event].

## Invariants & Boundaries

<!-- Binding `INV-N` IDs inherited from the epic plus adjacent behavior this story must not alter. Cut local lines if none beyond the epic. -->

- Binding invariants: `INV-1` ([short handle])
- Must not change: [Adjacent behavior or contract.]

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| [E01-REQ-01] | [Valid input] | [Expected output/state] | [Automated test at public seam / live app UI or API check] |
| [E01-REQ-02] | [Invalid/failure input] | [Error response / unchanged state] | [Negative test] |

Verify: [One concrete runtime check a non-builder or agent can run against the live app, HTTP API, CLI, or library's public API with demo or seeded data.]

## References

<!-- `type — location, section`, using project-relative paths or external locations verified open. -->

- parent — [path/to/epic.md, section Requirements]
- [design — path/to/DESIGN.md, path/to/EXPERIENCE.md#section]
- [architecture — path/to/arch-epic.md (AD-n), path/to/contract.yaml]

## Notes

<!-- Local unsettled items only (`Assumption:`, `Open question:`, `Unknown:`, `Decision:`, `Dropped:`). Cut if empty. -->

- Assumption: [Unconfirmed local choice; once confirmed, move to a dated Decision.]
