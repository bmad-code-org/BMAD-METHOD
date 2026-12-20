# Shape: memory-agent

An agent that keeps a sanctum: its own memory at `_bmad/memory/<skill>/` under `{project-root}`. It wakes on its identity files and a memory map and reads small, well-named memory files as a conversation reaches them, so waking cost does not grow with what it knows. Bare paths resolve from `{skill-root}`.

Every capability is a file `wake.py` lists, the sanctum holds the persona, and the bootloader has its own activation. When the plan includes coached documents, also load and read `shapes/document-template/shape.md` in full; the agent hands document coaching off to `bmad-facilitate` and never writes a template's document itself.

## What discovery's answers set

Material to keep brings the intake capability; learning new capabilities includes the `{if-evolvable}` blocks; scheduled work with nobody present adds `PULSE.md` and includes the `{if-pulse}` blocks.

Owning or tending work beyond its memory (a vault agent's workspace, a coach's client log; a pure companion owns nothing) includes the `{if-dominion}` blocks and First Breath's workspace questions.

- An area whose path is the same in every install ships in `customize.toml`, as an `[[agent.dominion]]` entry in place of `dominion = []`, kept last in the file.
- An area whose path is the owner's to choose is asked at First Breath, not now. The agent writes it to its own `_bmad/custom/<skill>.toml` or `.user.toml`, the one override a skill writes itself.

A memory agent serves one owner. Name what must survive a fresh session and why existing project artifacts or an override cannot carry it. First Breath offers session-only help before any personal writes. New sanctums ignore their contents in Git. Scheduling is a separate opt-in and stays disabled until the owner enables it.

## Files

| File | From | Holds |
|---|---|---|
| `{target}/SKILL.md` | `shapes/memory-agent/assets/SKILL-template-bootloader.md` | identity seed, mission, authority, memory boundaries and activation via `wake.py` |
| `{target}/customize.toml` | `shapes/memory-agent/assets/customize-template.toml` | `[agent]` without persona fields or menu: the sanctum is both; `dominion` with the areas every install has, else empty |
| `{target}/references/first-breath.md` | `shapes/memory-agent/assets/first-breath-template.md` | the birth conversation, with the questions for this domain in `{discovery-questions}` |
| `{target}/references/<capability>.md` | authored directly (load and read `shapes/agent/assets/sample-capability.md` in full) with frontmatter `name`, `description`, `code`; `shapes/memory-agent/assets/intake-capability-template.md` when the agent takes in material | built-in capabilities, listed by `wake.py` from their frontmatter |
| `{target}/assets/*-template.md` | `shapes/memory-agent/assets/PERSONA-template.md` and its CREED, BOND, HOW-I-REMEMBER, CAPABILITIES and PULSE (Pulse only) siblings | sanctum seeds; HOW-I-REMEMBER is the short guide to the memory layout, printed at every waking |
| `{target}/scripts/wake.py`, `{target}/scripts/init-sanctum.py`, `{target}/scripts/frontmatter.py` | `shapes/memory-agent/assets/wake-template.py`, `shapes/memory-agent/assets/init-sanctum-template.py`, `shapes/memory-agent/assets/frontmatter-template.py` | copied byte for byte; wake and init-sanctum read the skill name from their folder |

## Rules

- Load and read each starter template in full and write the filled file directly into `{target}`, keeping `{if-pulse}`, `{if-evolvable}`, and `{if-dominion}` blocks only when that layer applies and stripping the `{if-...}` / `{/if-...}` markers. Leave `{birth_date}` and `{agent_name}` unfilled for `init-sanctum.py` at First Breath, and leave `{project-root}` and `{skill-root}` for runtime.
- Copy `shapes/memory-agent/assets/wake-template.py`, `shapes/memory-agent/assets/init-sanctum-template.py`, and `shapes/memory-agent/assets/frontmatter-template.py` **byte for byte** (for example with `cp`) into `{target}/scripts/wake.py`, `{target}/scripts/init-sanctum.py`, and `{target}/scripts/frontmatter.py`; never read, edit, or rewrite their Python source.
- Write `description` to the canon's agent rule (`"<Name> the <Title> <short summary>. Use when the user asks to talk to <Name> or says <phrases of each internal capability>."`); a shipped name goes into `PERSONA.md` when the sanctum is built.
- For an agent that names itself, ship `name = ""` and omit the name from `description`. First Breath keeps the name in PERSONA.md. Give the folder command for invocation.
- Write each built-in capability file to `canon.md` (outcome, consumer, bar, non-inferables); invoke installed skills by name instead of copying their rules, and wire a one-line `uv run "{project-root}/_bmad/scripts/knowledge.py" --skill "{skill-root}" --project-root "{project-root}" --search "<query>" --agent <self>` lookup for cross-module knowledge.
- When joining a module, draft a `[[members]]` entry for the record's `roster.toml`: `code` and `skill` (the skill name), `name`, `icon`, `title`, and two-sentence `persona` (how it thinks, then how it speaks).
- The mission in `SKILL.md` is the one every install shares: specific enough that neither a generic assistant nor another kind of agent could claim it.
- Standing orders: proactive owner-value actions and capability self-improvement, each domain-adapted with a concrete trigger and action, plus any the domain demands; each testable from a session log.
- Preserve storage consent, session-only use, correction and erasure across source and derived files. Learn name and language only from the owner. Keep small topic files, a generated map and tending.
- Keep every added question, capability, or script inside those invariants: allow deferral and stopping, read nothing about the owner from config, avoid single growing memory files, set no size limit on memory, and maintain no manual memory index.
- `{discovery-questions}` covers only facts that change this agent’s decisions. Name the agreed storage location for each.
- Style, principles and menus belong in the sanctum, not the bootloader.
- The sanctum holds only what the agent learns. Nothing copies the skill's references or scripts into it, so an update reaches an agent already born, and the facts of the work go to dominion areas.
- A build that defines a kind of standing file says per section whether it is replaced or is a `## History` section taking dated lines, in the layout line it adds to `HOW-I-REMEMBER.md`.

## Before the first conversation

Leave the sanctum absent. First Breath creates it only with the owner’s consent.
