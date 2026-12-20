# Edit

Change an existing skill, built by Smithy or not, as the user asked, and disturb nothing else. Bare paths resolve from `{skill-root}`.

## Read

Set `{target}` to the skill folder. Read `SKILL.md` and only the files the change touches; what stays unread stays unchanged.

## Agree the change

When fixing an annoying or unreliable skill whose failure has not been described yet, ask briefly for the concrete failure so the fix and any follow-up eval target it.

Present one Smithy execution plan in chat and wait for approval: what changes, what stays, and whether the description changes (call out any description edit as a trigger change). Note any shape change too (`plain-skill`, `agent`, `memory-agent`, `document-template`, or `rendered` on request).

When the edit adds a document a person talks through, load and read `shapes/document-template/shape.md` in full to build a `bmad-facilitate` template rather than a hand-coached capability.

## Rebuild instead

When the user wants to rethink the skill from its outcomes rather than adjust it, that is a build: say so, then load and read `discover.md` in full with the old skill as its input, not the starting point.

## Apply

Make the change to the standard of `canon.md` (plain literal prose per canon test 10) and cut any line the change makes dead. Fit the existing voice and structure, splitting or rewriting a dense paragraph rather than bolting clauses onto it.

When the change touches `description` or adds a capability, run `uv run "{skill-root}/scripts/prepass.py" "{target}"`; if its `triggers.path` exists, propose added positive and near-miss queries in chat and add them only on approval (otherwise leave trigger design to `ship.md`'s optional `bmad-eval` handoff).

For a rendered skill, edit the sources (`workflow.md`, `step-*.md`, `customize.toml`), never the rendered snapshot.

For an agent, a new capability is a `references/<capability>.md` or a named skill, added to the menu.

When `check_skill.py` (during `VALIDATE` or `ship.md`) reports `memory-script-stale` in `init_findings`, diff the helper before recommending a refresh. Preserve intentional differences and confirm replacement.

## Then

Load and read `ship.md` in full, passing the edited files and any captured failure notes so the lean craft check covers what changed and handoff carries context to `bmad-eval`.
