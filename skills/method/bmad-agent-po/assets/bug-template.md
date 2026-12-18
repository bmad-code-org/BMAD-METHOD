---
id: [the entry's id in tickets.toml; the folder's `next_id` if no entry]   # publish to a tracker writes tracker_id and remote
type: bug
title: "[What is wrong, from the user's view]"
parent: [folder name of the epic, or of the initiative when there are no epics; none for a standalone bug in backlog/]
covers: []
invariants: []   # optional: binding INV-N IDs this fix must preserve
context: []   # optional: {project-root}-relative paths to relevant design, contract, or log files
after: []   # prerequisites only: a sibling's id; "<epic id>.<entry id>" in another epic; epic-<slug> for that whole epic
assignee: ""   # written by `tickets.py mirror` from a tracker; otherwise assignee, blocked_at, blocked_reason live in the plan
# status lives in the plan beside this file; tracker_status by a tracker sync
refined: false   # true once the user approves its criteria
hitl: false
risk: [low|medium|high]
severity: [P0|P1|P2|P3]   # P0 outage, data loss, security exposure; P1 core function broken, no workaround; P2 impaired, workaround exists; P3 cosmetic
---

<!-- Refined bug shape in pragmatic ASD-STE100. Leave a done or dropped ticket as written. -->

# [Title]

## Description

[State the observed defect and the required behavior in 2–4 plain sentences using exact system terms.]

## Reproduction

[Exact steps at the real symptom seam (failing test, API/CLI call, or local app/UI with demo or seeded data), environment, actual output, expected output, and verbatim logs or errors.]

## Cause Hypothesis

[Name where the defect likely lives and why. Never prescribe an implementation fix.]

## Acceptance Criteria

<!-- Atomic EARS clauses in pragmatic ASD-STE100: active voice, named subject, one `shall` per line, zero vague qualifiers. -->

- **BUG-01 — Expected behavior:** WHEN [reproduction condition occurs], [the system] shall [observable expected behavior].
- **BUG-02 — Regression tests:** WHEN the test suite runs, new regression tests shall fail without the fix and pass across affected cases.
- **BUG-03 — No-change proof:** IF the reproduction passes on current code, THEN the implementer shall record proof in `<slug>-result.md` (or via `tickets.py note`) without editing this ticket file (superseding `BUG-01` and `BUG-02`).

## References

- parent — [path or url, or none]
- [type — path, section]
- [logs, screenshots, or sample data — location]

## Notes

[Only what is not in the repo or the source. Cut if empty.]

- Decision: [a choice the user made, dated]
- Assumption: [a choice made while drafting that the user has not confirmed]
- Open question: [what is not settled]
