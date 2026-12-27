# Edit

Respect the requested scope. Bare paths resolve from `{skill-root}`.

## Read

Set `{target}` to the skill folder. Read `SKILL.md` and follow the affected paths. Keep a precise fix local. For improvement or optimization, reconsider how the skill achieves the outcome. Check consumers before proposing removal of a step, setting, artifact or helper. A working design may need no change.

For new domain capabilities or a substantial redesign, read `research.md` in full. Reuse relevant findings and investigate what is missing.

## Agree the change

When fixing an annoying or unreliable skill whose failure has not been described yet, ask briefly for the concrete failure so the fix and any follow-up eval target it.

Work from the brief. Resolve open decisions that would materially change the requested behavior.

When the edit adds a document a person talks through, load and read `shapes/document-template/shape.md` in full to build a `bmad-facilitate` template rather than a hand-coached capability.

## Rebuild instead

When the user wants to rethink the skill from its outcomes rather than adjust it, that is a build: say so, then load and read `discover.md` in full with the old skill as its input, not the starting point.

## Apply

Follow `canon.md`. Preserve intentional voice. Replace superseded instructions and remove what the change makes obsolete.

When changing `description` or adding a capability, use `uv run "{skill-root}/scripts/prepass.py" "{target}"` to locate existing trigger tests. For requested test updates, cover realistic matches and near misses with `bmad-eval`.

For a rendered skill, edit the sources (`workflow.md`, `step-*.md`, `customize.toml`), never the rendered snapshot.

Fit new capabilities to the agent’s dispatch. A sentence of intent may suffice. Delegate existing work or add a reference for distinct know-how.

When `check_skill.py` (during `VALIDATE` or `ship.md`) reports `memory-script-stale` in `init_findings`, diff the helper before recommending a refresh. Preserve intentional differences and confirm replacement.

## Then

Load and read `ship.md` in full, passing the edited files and any captured failure notes so the lean craft check covers what changed and handoff carries context to the appropriate test skill.
