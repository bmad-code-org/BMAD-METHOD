# Replanning

Leave remaining tickets true and never rewrite already-built plans. No proposal file.

{{ workflow.replan_before }}

1. **Map the blast radius.** Read the active ticket, its `.memlog.md`, breakdown, finished/in-progress children, and all linked companions (`prd*`, `ux*`/`DESIGN.md`/`EXPERIENCE.md`, `arch*`). When the change can ripple beyond one epic, inspect the parent initiative/program and sibling epics too; ask only what the tree cannot answer.
2. **Triage impact and pick the path.** Summarize affected epics/stories, any `in-progress` build to pause (never edit its plan), any `done` code needing a follow-up story or rollback, and which companions are invalidated; the user decides scope:
   - *Contained or settled change:* continue through Steps 3–6 in one pass.
   - *Upstream companions need updating first:* list an ordered fresh-chat handoff with ready-to-paste briefs only for impacted specialists (**John** `bmad-agent-pm` if product rules shifted, then **Sally** `bmad-agent-ux-designer` if UX/screens shifted and/or **Winston** `bmad-agent-architect` if technical seams shifted; never edit companions directly). Stop until those land, then run one `REPLAN` pass through Steps 3–6 to adopt and re-slice.
3. **Update requirements.** When the change alters what a touched container requires, run `spec.md` with the updated inputs: requirements re-render with IDs kept, naming stale entries whose `covers` cite a changed ID.
4. **Re-slice.** Revise unstarted entries and tickets per Re-slicing in `slice.md` across each affected epic (adding follow-up stories where finished code is impacted). Update the initiative breakdown per Initiative into epics when an epic is added, split, or retired.
5. **Drop.** Drop obsolete entries per Close, drop, move in `board.md`, clearing any `after` waiters on dropped items.
6. **Record the reason.** Add a dated `Decision:` line in the Notes of each touched container, then report what changed, was dropped, needs specialist follow-up, and is ready.

{{ workflow.replan_after }}
