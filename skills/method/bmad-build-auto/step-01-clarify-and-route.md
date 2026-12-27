---
plan_file: '' # set at runtime once a route resolves it; some HALT branches exit before it is set
ticket_args: '' # set at runtime to the arguments `tickets.py find` resolved the ticket with (its folder, when one was passed, then the ref); HALT passes them to `mark`
followup_pass: '' # set at runtime when a `built` or `done` plan is re-dispatched for a follow-up review pass; empty on a first pass
---

# Step 1: Clarify and Route

## RULES

- Treat the invocation intent as workflow input, not as a substitute for step-02 investigation and plan generation.
- **EARLY EXIT** means: stop this step immediately, then read and follow the target file. Return here only if a later step explicitly says to loop back.

## Intent check (do this first)

Use the invocation prompt as the intent.

The invocation prompt names a ticket from the tree when it calls a reference a ticket (such as `ticket 1.2`, a ticket file's name, or a ticket's title), or points to a file whose frontmatter `type` is `story`, `spike`, or `bug`, whatever its `status`. A ref or title it does not present as a ticket is not one. Resolve a named ticket's plan, entry, and prerequisites with `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" find <ref>`; for a ticket file, pass its folder before its file name. Non-zero exit → HALT with status `blocked` and blocking condition `ticket not resolved`, with find's error. Otherwise follow **Ticket resolution** (below).

Only plans with a nonempty `ticket` need a lookup.
- `draft`, `ready-for-dev` or `in-progress` → run `find "<plan folder>" "<ticket>"` and finish **Ticket resolution**, including the folder search, before routing by status.
- `in-review`, `built` or `done` → use the same `find` to identify the store before review. Keep its folder and ticket in `ticket_args` for HALT.

If the invocation prompt explicitly points to an existing plan file with recognized `status` frontmatter, set `plan_file`, then **EARLY EXIT** to the appropriate step:
- `draft` → `{{ rendered("step-02-plan.md") }}`
- `ready-for-dev` or `in-progress` → `{{ rendered("step-03-implement.md") }}`
- `in-review` → `{{ rendered("step-04-review.md") }}`
- `blocked` → HALT with status `blocked` and blocking condition `blocked plan supplied`.
- `dropped` → HALT with status `blocked` and blocking condition `dropped plan supplied`.
- `built` or `done` → set `review_loop_iteration` to `0` in the frontmatter and set `followup_pass` to `true`, then **EARLY EXIT** to `{{ rendered("step-04-review.md") }}` for a fresh review pass.

Otherwise, treat the invocation prompt as starting intent. This may be a story ID, ticket ID, a ticket file whose `type` is `initiative` or `epic` (read it in full), another file path, short description, or longer free-form intent. Do not infer workflow state from non-plan files.
If the invocation prompt does not contain enough intent to identify what to implement, HALT with status `blocked` and blocking condition `unclear intent`.

One ticket per invocation: never read another entry, and never advance to a different ticket regardless of outcome.

### Ticket resolution

This runs on the output of `tickets.py find` for one ticket. Set `ticket_args` to the arguments find resolved it with. Read `story_file` in full when it is not null, else take find's `description`, `verify`, `covers`, `okrs`, `invariants`, `context`, `references`, `notes`, and `unknown`; then read `epic_file` in full when it is not null. That is the intent.

Read the ticket's `context:` and the relevant `References` and `companions:`, even if also listed in `sources:`. Leave background sources closed. Follow a parent or linked source when the ticket defers a rule to it. Use the configured tools for external evidence. If a required contract is unavailable, HALT as `blocked` before resuming any plan. Name the missing contract.

Before routing, list or search the epic folder and `{{ initiative_folder }}` for test runs and research. Open notes matching the ticket or feature. When resuming implementation, add missing ticket context and contract paths to the plan’s frontmatter `context:`. Carry named checks into `## Verification` and run them before completion.

Never run `pull` or edit the ticket directly. On repo stores, if a later ticket in the same epic must act on this work, add one line naming it with `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" note <find's folder> <entry id> "<note>"`, and record it in `## Implementation Notes`.

- If find's `plan` exists, set `plan_file` and **EARLY EXIT** by its status as above.
- Otherwise set `plan_file` to find's `plan`; the plan's frontmatter carries `ticket` set to find's `id`, or to the stem of find's `story_file` when `id` is null, never its `ref`. Continue to INSTRUCTIONS, skipping item 5.

## INSTRUCTIONS

1. Load context.
   - **Ticket:** Read relevant same-epic prerequisite plans or results.
   - **Other input:** Read the named intent. Look for a matching ticket in `{{ initiative_folder }}` or `{{ config.core.output_folder }}` and use its context as above. Without a ticket, follow the project's layout and read only relevant planning material. A run often keeps its primary document at `<folder>/<folder>.md`.
2. Resolve intent from the invocation prompt and loaded artifacts. Do not fantasize or leave open questions. If the intent cannot be resolved, HALT with status `blocked` and the unresolved questions as blocking condition.
3. Version control sanity check. If version control is unavailable, skip this check. Otherwise require a clean working tree, a branch that fits the intent, and writable repository metadata. For Git, run `git add --refresh -- .`, then confirm the tree is still clean; on failure or change, HALT with status `blocked` and blocking condition `version-control metadata not writable`. For a ticket from the tree, judge the branch against the epic, not the story. HALT on a dirty tree or obvious branch mismatch.
4. Multi-goal warning. If the intent appears to contain multiple independently shippable goals, carry `multiple-goals` forward so step-02 can add it to `{plan_file}` frontmatter `warnings`. Do not split or block. A story from the tree is one goal however large: its slices are the plan's tasks, the first usually a tracer bullet, the thinnest path through every layer the story touches, working end to end, and they never become tickets.
5. Set the plan file.

   Derive a valid kebab-case slug from the clarified intent. If the intent references a tracking identifier (story number, issue number, ticket ID), lead the slug with it (e.g. `3-2-digest-delivery`, `gh-47-fix-auth`). If `{{ initiative_folder }}/plan-{slug}.md` already exists: if its status is `draft`, treat it as the same work and resume it (set `plan_file` to that path, **EARLY EXIT** → `{{ rendered("step-02-plan.md") }}`); otherwise append `-2`, `-3`, etc. Set `plan_file` = `{{ initiative_folder }}/plan-{slug}.md`.

## NEXT

Read fully and follow `{{ rendered("step-02-plan.md") }}`
