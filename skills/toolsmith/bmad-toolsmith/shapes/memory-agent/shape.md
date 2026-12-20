# Shape: memory-agent

An agent that keeps a sanctum: its own memory at `_bmad/memory/<skill>/` under `{project-root}`. It wakes on its identity files and a memory map and reads small, well-named memory files as a conversation reaches them, so waking cost does not grow with what it knows. Bare paths resolve from `{skill-root}`.

Every capability is a file `wake.py` lists, the sanctum holds the persona, and the bootloader has its own activation. When the plan includes coached documents, also load and read `shapes/document-template/shape.md` in full; the agent hands document coaching off to `bmad-facilitate` and never writes a template's document itself.

## What discovery's answers set

Material to keep brings the intake capability; learning new capabilities includes the `{if-evolvable}` blocks; scheduled work with nobody present adds `PULSE.md` and includes the `{if-pulse}` blocks.

Owning or tending work beyond its memory (a vault agent's workspace, a coach's client log; a pure companion owns nothing) includes the `{if-dominion}` blocks and First Breath's workspace questions.

- An area whose path is the same in every install ships in `customize.toml`, as an `[[agent.dominion]]` entry in place of `dominion = []`, kept last in the file.
- An area whose path is the owner's to choose is asked at First Breath, not now. The agent writes it to its own `_bmad/custom/<skill>.toml` or `.user.toml`, the one override a skill writes itself.

A memory agent serves one owner. First Breath asks whether the repository is private to that owner or shared, and the answer decides whether the sanctum and the list of the owner's areas are committed and where loading in every chat is written; a build does not ask it.

## Files

| File | From | Holds |
|---|---|---|
| `{target}/SKILL.md` | `shapes/memory-agent/assets/SKILL-template-bootloader.md` | identity seed, mission, Authority and Sanctum, Continuity, Stay in Character, Persistent Memory, activation via `wake.py` |
| `{target}/customize.toml` | `shapes/memory-agent/assets/customize-template.toml` | `[agent]` without persona fields or menu: the sanctum is both; `dominion` with the areas every install has, else empty |
| `{target}/references/first-breath.md` | `shapes/memory-agent/assets/first-breath-template.md` | the birth conversation, with the questions for this domain in `{discovery-questions}` |
| `{target}/references/<capability>.md` | authored directly (load and read `shapes/agent/assets/sample-capability.md` in full) with frontmatter `name`, `description`, `code`; `shapes/memory-agent/assets/intake-capability-template.md` when the agent takes in material | built-in capabilities, listed by `wake.py` from their frontmatter |
| `{target}/assets/*-template.md` | `shapes/memory-agent/assets/PERSONA-template.md` and its CREED, BOND, HOW-I-REMEMBER, CAPABILITIES and PULSE (Pulse only) siblings | sanctum seeds; HOW-I-REMEMBER is the short guide to the memory layout, printed at every waking |
| `{target}/scripts/wake.py`, `{target}/scripts/init-sanctum.py`, `{target}/scripts/frontmatter.py` | `shapes/memory-agent/assets/wake-template.py`, `shapes/memory-agent/assets/init-sanctum-template.py`, `shapes/memory-agent/assets/frontmatter-template.py` | copied byte for byte; wake and init-sanctum read the skill name from their folder |

## Rules

- Load and read each starter template in full and write the filled file directly into `{target}`, keeping `{if-pulse}`, `{if-evolvable}`, and `{if-dominion}` blocks only when that layer applies and stripping the `{if-...}` / `{/if-...}` markers. Leave `{birth_date}` and `{agent_name}` unfilled for `init-sanctum.py` at First Breath, and leave `{project-root}` and `{skill-root}` for runtime.
- Copy `shapes/memory-agent/assets/wake-template.py`, `shapes/memory-agent/assets/init-sanctum-template.py`, and `shapes/memory-agent/assets/frontmatter-template.py` **byte for byte** (for example with `cp`) into `{target}/scripts/wake.py`, `{target}/scripts/init-sanctum.py`, and `{target}/scripts/frontmatter.py`; never read, edit, or rewrite their Python source.
- Write `description` to the canon's agent rule (`"<Name> the <Title> <short summary>. Use when the user asks to talk to <Name> or says <phrases of each internal capability>."`); a shipped name goes into `PERSONA.md` when the sanctum is built.
- For an agent that names itself, ship `name = ""` and omit the name from `description`. First Breath sets the name and writes it into `SKILL.md`'s description when installed inside `{project-root}` (the one edit an agent makes to its own `SKILL.md`; `wake.py` prompts again if an update overwrites it).
- Write each built-in capability file to `canon.md` (outcome, consumer, bar, non-inferables); invoke installed skills by name instead of copying their rules, and wire a one-line `uv run "{project-root}/_bmad/scripts/knowledge.py" --skill "{skill-root}" --project-root "{project-root}" --search "<query>" --agent <self>` lookup for cross-module knowledge.
- When joining a module, draft a `[[members]]` entry for the record's `roster.toml`: `code` and `skill` (the skill name), `name`, `icon`, `title`, and two-sentence `persona` (how it thinks, then how it speaks).
- The mission in `SKILL.md` is the one every install shares: specific enough that neither a generic assistant nor another kind of agent could claim it.
- Standing orders: proactive owner-value actions and capability self-improvement, each domain-adapted with a concrete trigger and action, plus any the domain demands; each testable from a session log.
- Emit the memory-rule templates unchanged: First Breath before any other work, the owner's name and language learned in that conversation, small files by subject over a write-once `raw/` layer, a generated map, and tending.
- Keep every added question, capability, or script inside those invariants: leave no First Breath question unasked or treated as answered because it is parked in `memory/pending.md`, read nothing about the owner from config, avoid single growing memory files, set no size limit on memory, and maintain no manual memory index.
- `{discovery-questions}` is what this agent must learn about its owner that a generic assistant would not: two or more questions, each naming the sanctum file or dominion area its answer goes to. They are what makes one agent's First Breath differ from another's: a companion or coach asks about the person, a working agent about how they work.
- Style, principles and menus belong in the sanctum, not the bootloader.
- The sanctum holds only what the agent learns. Nothing copies the skill's references or scripts into it, so an update reaches an agent already born, and the facts of the work go to dominion areas.
- A build that defines a kind of standing file says per section whether it is replaced or is a `## History` section taking dated lines, in the layout line it adds to `HOW-I-REMEMBER.md`.

## Before the first conversation

Nothing by hand: the first activation finds no sanctum, and First Breath builds it.
