# Edit

Change an existing skill, built by Smithy or not, as the user asked, and disturb nothing else. Bare paths resolve from `{skill-root}`.

## Read

Set `{target}` to the skill folder. Read `SKILL.md` and only the files the change touches; what stays unread stays unchanged.

## Agree the change

Present one Smithy execution plan and wait for approval: what changes, what stays, whether the shape changes (plain skill, script-utility for deterministic work, agent for a persona with a menu, memory-agent for cross-session memory, document-template for coached documents, or rendered skill/agent on request), and whether the description changes (call out any description edit as a trigger change).

When the edit adds a document a person talks through, load `shapes/document-template/shape.md` to build a `bmad-facilitate` template rather than a hand-coached capability.

## Rebuild instead

When the user wants to rethink the skill from its outcomes rather than adjust it, that is a build: say so and load `discover.md` with the old skill as its input, not the starting point.

## Apply

Make the change to the standard of `canon.md` — plain literal mechanisms with no LLM slop, coined jargon, gratuitous metaphors, or hollow aphorisms — and cut any line the change makes dead. Fit the existing voice and structure, splitting or rewriting a dense paragraph rather than bolting clauses onto it.

When the change touches the description or adds a capability, write or extend `triggers.path` from `prepass.py` (or `<evals_dir>/triggers.json` when `evals_dir` is set, else `{target}/evals/triggers.json`) with queries for the new ground and near misses, so ship's trigger eval covers the change.

For a rendered skill, edit the sources (`workflow.md`, `step-*.md`, `customize.toml`), never the rendered snapshot.

For an agent, a new capability is a `references/<capability>.md` or a named skill, added to the menu.

When `check_skill.py` reports `memory-script-stale` in `init_findings`, tell the owner the agent's script predates Smithy's current template and apply the finding's fix.

## Then

Load `ship.md`, passing the list of files edited so Refine checks only those files (plus trigger if `SKILL.md` frontmatter changed).
