---
id: [the entry's id in tickets.toml; the folder's `next_id` for a ticket with no entry]   # tracker_id and remote are written at publish on a tracker
type: spike
title: "[The question this answers]"
parent: [folder name of the epic, or of the initiative when there are no epics; none for a standalone ticket in backlog/]
covers: []
context: []   # optional: {project-root}-relative paths to background specs, contracts, or benchmarks
after: []   # prerequisites only: a sibling's id; "<epic id>.<entry id>" in another epic; epic-<slug> for that whole epic
assignee: ""   # a tracker's assignee, written by `tickets.py mirror`; otherwise assignee, blocked_at, and blocked_reason live in the plan
# status lives in the plan beside this file; tracker_status is written by a tracker sync
refined: false   # true once the user approves its full criteria; a pulled spike has this line only when its entry says `refine = true`
hitl: true
risk: [low|medium|high]
---

<!-- Refined spike shape in pragmatic ASD-STE100. Leave a done or dropped ticket as written. Fill each slot concretely: named people, file paths, numbers. -->

# [Title]

## Description

[State the open technical question, why it blocks work, and which tickets wait on the answer.]

## Approach

[Numbered active-voice steps (<= 20 words each): research scope, prototype target, sign-off owner, time box, and exit threshold.]

## Acceptance Criteria

1. **Candidate comparison:** Compare candidates against the deciding criteria.
   Verify: [Path where the comparison table is recorded.]
2. **Working prototype:** Prove the selected option handles all critical cases.
   Verify: [Path where the prototype and results live.]
3. **Recorded decision:** Write the decision and its consequences where waiting tickets can link it.
   Verify: [Path to the decision record or ticket Notes.]
4. **Owner sign-off:** Confirm acceptance with the named decision owner.
   Verify: [Named owner and sign-off location.]

## References

- parent — [path or url]
- [type — path, section]

## Notes

[Assumptions and open questions about the spike itself, each marked. Cut if empty.]
