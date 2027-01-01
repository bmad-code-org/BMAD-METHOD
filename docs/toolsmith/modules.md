---
title: 'Modules and Registration'
description: 'What a BMad module is, why the bmod format installs anywhere skills do, what registering gives you, how to design a module, and when to use configuration or customization.'
sidebar:
  order: 26
---

A module is a set of related skills paired with a small record that tells the `bmad` skill how to set them up, recommend them, and check them for updates. The format is called `bmod`, named after its `bmod.toml` manifest file. This page explains the design choices; see [Module Files](../reference/module-files.md) for the exact schemas and keys.

## Why the bmod Format

A module is plain skills plus a small record folder (which is itself a skill folder). Because nothing requires a separate proprietary installer, a module travels anywhere Agent Skills work:

- Add a module with `npx skills add` from GitHub, any Git URL, or a local folder into whichever AI coding tools you use, with the record installed right beside its skills.
- Public repositories appear on [skills.sh](https://skills.sh/) once installed through the Skills CLI, and modules shipped inside external plugins can set `update_source = "plugin:<name>"` so `bmad` defers updates to that marketplace.
- When a module has just one skill, its instructions, record, and help file live together in one folder with nothing extra to fetch.

Once installed, `bmad setup <code>` reads the record in place without merging into a global manifest, so updating the module updates its record automatically. If you are bringing forward an older `module.yaml` module from BMad v6, see [Migrate an Old Module](migrate-an-old-module.md).

## What Registering Gives You

| With a module record | Without a record |
| --- | --- |
| `bmad setup <code>` asks the module's setup questions once and every member reads the answers | Setup never sees the skill |
| The `bmad` skill recommends your skills from `help/routing.toml` and `[skill.help]` | Help does not know the skill exists |
| `bmad setup` and `bmad status` check the source repository for newer versions | You track updates manually |
| Other skills can declare required or recommended dependencies with minimum versions | Dependencies can only be named informally |
| `retired.toml` lets setup clean up renamed or removed skills and migrate `_bmad/custom/` overrides | Old skill folders and custom overrides remain behind |


An unregistered plain skill still works in your AI tool and can still read BMad config and customization if BMad is set up in the project.

## Three Ways to Register

Tell Smithy who will use the skill. If your project or your audience uses BMad, he recommends registration and shows how someone could find the skill through BMad Help. You can build a module for BMad users even if your own project has no `_bmad/` folder.

| Registration | What it is | Use it when |
| --- | --- | --- |
| Single-skill module | One folder holds both the skill and its module record | You want BMad setup, Help and updates for one skill |
| Member of a module | A small `bmod.toml` points to a shared `bmod-<code>` record | You are building or extending a multi-skill module |
| Unregistered skill | No `bmod.toml` | You prefer a standalone skill or nobody using it needs BMad integration |

When you describe several skills that ship together, Smithy settles a module plan during discovery before he builds any member: the module code and folder, each member's shape, shared setup questions, named parties and build order. He writes the `bmod-<code>` record with the first member and attaches each subsequent skill as it is built.

If you start with one skill and expect to add more later, Smithy builds it as a single-skill module using your planned module code and prefix so nothing has to be renamed later. When the second skill arrives (through a new build or [package mode](modes.md#package)), he moves the shared record into a `bmod-<code>` folder automatically.

A plain skill can also register later: [convert mode](modes.md#convert) adds a record to one skill, and [package mode](modes.md#package) bundles several into a module.

## What a Module Holds

A **single-skill module** keeps everything in one skill folder: its `bmod.toml` carries the module metadata, empty `[skill]`, and `[skill.help]`, with `help/routing.toml` beside it.

A **multi-skill module** adds a sibling record folder named `bmod-<code>` beside its member skills:

| File in `bmod-<code>` | Purpose |
| --- | --- |
| `SKILL.md` | Tells anyone who invokes the record directly to run `bmad setup <code>` |
| `bmod.toml` | Code, version, update source, member list, dependencies, setup questions, and install messages |
| `journeys/<slug>.toml` | Optional guidance for a goal that benefits from a choice of approaches |
| `help/routing.toml` | Compact module rules, entry/state routes, and optional cross-module `[[slots]]` for Turn-1 routing |
| `help/<topic>.md` | Frontmatter-indexed deep topic guides retrieved on demand via `--search` or `--topic` |
| `customize.toml` (optional) | Named parties shared by the module |
| `retired.toml` | Renamed or removed skills so setup can clean up stale files safely |

Each member skill keeps its own small `bmod.toml` naming the record and any skill-specific dependencies. A skill belongs to one module; any skill it calls from another module is listed as a dependency rather than a member.

## Design a Module

Before splitting a domain into multiple skills, decide how many agents you actually need and what context they share.

### One Agent or Several

Start by testing whether one agent with several capabilities covers the domain better than a crowd of narrow agents. One agent keeps full context, maintains one memory of its owner, and gives users one obvious person to call: a dream journal that logs entries, analyzes recurring symbols, and coaches lucid dreaming belongs in one agent rather than three.

Split into multiple agents when capabilities serve distinct roles or workflows, or when users benefit from contrasting voices in the same room. Make each agent capable of completing its own sessions independently rather than forcing constant hand-offs. Plain skills sit cleanly alongside agents for single-output tasks that need no persona, and an agent's menu can invoke them directly.

### Agents That Share What They Know

Each memory agent keeps its own private memory, while multiple agents in the same module can share common artifacts through workspace folders. For example, in a content module with podcast, video, and blog agents, one agent can own a writable `brand/` folder while the other two read from that same folder. See [Shared Workspace Folders (Dominion)](agents-with-memory.md#shared-workspace-folders-dominion).

Installed agents appear automatically in Party Mode. A skill can supply [recurring characters and named parties](../reference/module-files.md#agents-and-recurring-characters) in `customize.toml`. Set `memory = true` for a party that remembers insights across sessions.

### Modules That Extend Another

A module can build on another module, such as shipping extra review skills for BMad Method. List skills your module directly invokes under `required_skills` and helpful companion skills under `recommended_skills`. Prefer recommending whenever your module still provides useful work without the companion installed.

## Name Skills and Modules

Prefix every skill in a module with the module code (for example `acme-release-notes` and `acme-agent-scout`), and name a multi-skill record folder `bmod-<code>`. The module code serves as both your configuration namespace and the identifier users pass to `bmad setup <code>`.

Using your own prefix separates your skills from official BMad skills, groups them together in tool listings, and prevents collisions with future core releases. Reserve the `bmad-` prefix for skills published in the official `bmad-code-org` repositories.

## Configuration or Customization

Modules support two distinct override mechanisms:

| | Configuration | Customization |
| --- | --- | --- |
| Question it answers | What project facts or defaults apply across module skills? | How should one skill or matching group behave differently here? |
| Defined in | `[bmod.config_defaults]` (silent) or `[[bmod.config_questions]]` (prompted) in the record's `bmod.toml` | `customize.toml` inside each skill (plus project `rules.toml`) |
| Set by | `bmad setup <code>` (prompted) and `bmad-customize` (central overrides) | `bmad-customize` |
| Read as | `modules.<code>.<key>` via `resolve_config.py` | `{workflow.<key>}` or `{agent.<key>}` via `resolve_customization.py` |
| Example | A shared workspace path or module tuning defaults | An extra activation step, cross-skill rule, or custom template |

Put module settings with sensible defaults in `[bmod.config_defaults]` so `bmad setup` seeds them silently into `_bmad/config.toml` (and runtime resolution falls back to them at Priority 4 below `_bmad/config*.toml` if a key is absent from `_bmad/config.toml`). Reserve `[[bmod.config_questions]]` only for values the user must decide at setup; mark personal preferences `scope = "user"` so they stay out of version control, and leave team paths in team scope. See [Make a Skill Customizable](make-a-skill-customizable.md) for per-skill overrides and [Configuration](../reference/configuration.md) for full details.

## Write the Help

For Help, `bmad` runs `knowledge.py --digest --activate --skill <agent-folder>` and reads `--template-index` with the same skill roots. It can reuse a complete index already in the conversation. The first interactive lookup adds `--startup` unless the request is read-only. Automated closing advice skips startup. Use `--search`, `--topic` or `--templates` for further detail.

Write enough in the digest for someone to choose a skill without opening the full topic. Keep schema internals and installation steps out of help files.

- **Skill-owned (`[skill.help]` in each `bmod.toml` + optional `<skill>/help/<topic>.md`):** Each skill's `phase`, concise `when`, optional `not_when`, `writes`, and `after`, plus skill-specific deep guides.
- **Module-owned (`help/routing.toml` + cross-cutting `help/<topic>.md`):** Module `role`, `not_for`, `rules`, decision-first `[[routes]]`, optional cross-module `[[slots]]` and external `[[sources]]`, plus cross-cutting domain topics.
- **Project custom knowledge:** Plain `.md` guides in `_bmad/custom/knowledge/` (same frontmatter: `title`, `when`, `tags`, `related`) and `[core.knowledge_sources.<id>]` entries in `_bmad/custom/config.toml` or `_bmad/custom/config.user.toml` index alongside shipped help automatically.

Use a [Journey](../reference/module-files.md#journey-files) when a person needs help choosing a path through several capabilities. Keep module rules in routing, the choice of approach in the Journey and instructions for doing the work in the relevant skills. Test both a full installation and one missing an optional contributor.

## Depend on Other Skills

Declare skills your module invokes in `required_skills` and companion skills in `recommended_skills`. Use a plain skill name for another skill from the same repository, or a table with `source` (and optional minimum `version`) for external repositories. Put module-wide dependencies in the record and single-skill needs in that member's `bmod.toml`.

## Add to the BMad Method

People mean two different things when they talk about extending BMad Method:

- To contribute upstream, open a pull request to the `BMAD-METHOD` repository, placing the skill under `skills/method/` with a `bmad-` prefix and `bmod-method` as its record.
- To extend locally or in your own module, create your own module with your own prefix that requires or recommends the BMad Method skills it builds on. Never edit installed `bmod-method` files directly, because the next update overwrites them; always develop changes to any module inside its source repository.

## Verify the Installation

Try the package in a disposable flat catalog with its required dependencies. Check setup, discovery, the help route, the agent roster and a real template merge where applicable. Change one supported setting, upgrade the package and verify that the previous choice still reaches the skill.
