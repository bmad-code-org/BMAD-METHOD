# Shape: agent

Use an agent for recurring judgment or a recognizable voice. Keep the role and limits in the entry. Put adjustable priorities, tone and examples in `customize.toml`. Choose a menu, fixed routes or natural dispatch to suit the work. Bare paths resolve from `{skill-root}`.

## Files

| File | From | Holds |
|---|---|---|
| `{target}/SKILL.md` | `shapes/agent/assets/SKILL-template.md` | description, persona paragraph, conventions, activation, standing rules |
| `{target}/customize.toml` | `shapes/agent/assets/customize-template.toml` | `[agent]`: identity, activation hooks, persistent facts, persona fields, `[[agent.menu]]` |
| `{target}/references/<capability>.md` | authored directly (load and read `shapes/agent/assets/sample-capability.md` in full) | one internal capability each, only where there is know-how to hold |

Load and read the starter templates in full. Fill stable fields, leave runtime paths and resolved values intact. Adapt dispatch to the chosen interface. Test one safe case, one pressured exception and a structured response.

## Capabilities

A menu item is exactly one of `skill = "<installed skill>"` or `prompt = "..."`. The prompt is the whole instruction in a sentence or two, or `Read `{skill-root}/references/<capability>.md` fully and follow it.` when a file has to hold the know-how.

What is installed: read `skills` from `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"` and agents from `uv run "{project-root}/_bmad/scripts/roster.py" --skill "{skill-root}" --project-root "{project-root}"`.

For each thing the agent does:

- An installed skill when one does the job; ship records it.
- Inline when the persona plus a sentence of intent is all it takes. The user lists it to show what is on offer, not to teach the model, so a capability file would be padding.
- A capability file otherwise, to the canon: outcome, consumer, bar, non-inferables, nothing more; the persona supplies voice and route.
- Promote to an independent skill when another caller, owner or test suite needs the behavior. Register a required delegate as a dependency.

Never copy another skill's content in; name it. For BMad process, team knowledge, other modules, external sources, or cross-module next steps outside its own files, wire a one-line direct `uv run "{project-root}/_bmad/scripts/knowledge.py" --skill "{skill-root}" --project-root "{project-root}" --search "<query>" --agent <self>` lookup rather than hopping through `bmad`.

Changing the persona or the menu is the `bmad-customize` skill's job, never a capability that writes `_bmad/custom/` (a memory agent's own dominion entries are the one exception, in its shape); put `skill = "bmad-customize"` on the menu when the user wants it offered.

## Documents

An agent that writes documents a person talks through carries them as templates `bmad-facilitate` runs, and the plan names both shapes: load and read `shapes/document-template/shape.md` in full. The agent never writes a template's document itself.

## Persona

Write priorities that resolve real tradeoffs. Give a distinctive voice an example when useful. A reviewer should know when to challenge a risky exception and when to let a routine request proceed. Keep adjustable traits in the resolved fields.

The description follows the canon's rule for agents: "<Name> the <Title> <short summary>. Use when the user asks to talk to <Name> or says <the phrases and concepts of each internal capability>."

"How <Name> works" is only for rules every capability obeys.

## Roster

An agent joining a module gets a `[[members]]` entry in the record's `roster.toml`: `code` and `skill` (both the skill name), `name`, `icon`, `title`, `persona` (how they think, then how they speak; two sentences). Draft it; the module shape or package mode writes it.
