---
title: Module Files
description: 'The files that make a BMad module: bmod.toml, customize.toml, retired.toml, migration files, and help, with every key and rule.'
sidebar:
  order: 4
---

Use this page for the exact keys in a module's files. For what a module is and how to choose a registration shape, see [Modules and Registration](../toolsmith/modules.md). Smithy (`bmad-toolsmith`) writes these files for you, and `validate_manifests.py` checks them.

## Where the Files Live

| File | Multi-skill module | Single-skill module |
| --- | --- | --- |
| `bmod.toml` with `[bmod]` | In the `bmod-<code>` record folder | In the skill's folder |
| `bmod.toml` with `[skill]` + `[skill.help]` | In each member's folder | The same file (`[skill]` empty unless declaring `scripts`) |
| `help/routing.toml` | In the record folder | In the skill's folder |
| `journeys/<slug>.toml` | In the record folder | In the skill's folder |
| `help/<topic>.md` | Record folder (cross-cutting) or skill folder (skill-specific) | In the skill's folder |
| `SKILL.md` | The record has a stub redirecting to `bmad setup <code>` | The skill's own |
| `retired.toml`, `migration-<n>.toml` | In the record folder | Beside `bmod.toml` |

`bmad` finds a module by its `[bmod]` table. Validation requires a multi-skill record folder to be named `bmod-<code>`, while a single-skill module keeps the skill's name.

## `bmod.toml`

A file holds a `[bmod]` table, a `[skill]` table, or both.

### `[bmod]`

| Key | Required | Meaning |
| --- | --- | --- |
| `code` | Yes | Configuration namespace and the name in `bmad setup <code>`. Cannot be `_config`, `custom`, `modules`, or `scripts` |
| `version` | Yes | Valid SemVer (`MAJOR.MINOR.PATCH` with optional prerelease) compared with the source to offer updates. Rejects `-dev` prereleases (cannot be ordered by `setup.py`) and `+build` metadata (ignored during ordering) |
| `update_source` | Yes | Where updates come from. Starts with `github:`, `https://`, `file:`, or `plugin:` |
| `skills` | Multi-skill | Every member skill |
| `guidance` | No | Relative path to [shared guidance](#shared-guidance) in this record, such as `method.md` |
| `required_skills` | No | Skills the module needs; see [Dependencies](#dependencies) |
| `recommended_skills` | No | Skills that help beside it; setup reports them without insisting |
| `scripts` | No | Relative paths such as `scripts/foo.py` owned by the module record and installed by setup into `_bmad/<code>/scripts/` |
| `changelog_url` | No | `https://` release-notes link shown beside an update; without it, a `github:` source links to the repository's releases page |
| `tour_highlights` | No | Lines `bmad` shows in its tour (strings or `{ skills = [...], text = "…" }` tables), hidden when none of the skills they name is installed |
| `pre_install_message` | For validation | Shown before an update or before `bmad` installs the record itself (empty string if unused) |
| `post_install_message` | For validation | Shown after the module's first setup and after its version changes (empty string if unused) |

Setup accepts a record without install messages, whereas `validate_manifests.py` requires both keys (empty if unused).

A `github:` source is `github:<owner>/<repo>/<path>`, where `<path>` is the folder holding the skill folders (such as `skills` or `skills/founder`). With no path, the repository root is the skill. Update checks read `bmod.toml` from the `main` branch.

### Shared guidance

Use one short Markdown file for practices that should inform the first recommendation across a module. For example, Method declares `guidance = "method.md"` under `[bmod]`. Put instructions for writing a specific document in its [template](document-templates.md).

The file must be nonempty UTF-8 Markdown (`.md`, up to 1 MiB) inside the record folder. Setup and updates check the file in place. If the active copy is missing or invalid, repair that installation. BMad keeps the first matching record and can still help with independent work. First use never generates a replacement.

Activation tells the skill how to work. A limit on which sources count as evidence still allows activation. A limit on which files or commands the skill may access also applies to activation.

The routing digest marks modules that declare guidance. For an installed module, inspect the same text BMad reads before advising with `uv run _bmad/scripts/knowledge.py --guidance --module method`. Supply one `--root` per active skills folder, project first.

For a conversation, `knowledge.py --digest --activate --skill <agent-folder>` combines the digest with agent settings. Supply `--module <code>` for a known module. Otherwise follow the digest to load just the applicable guidance before recommending a path.

Plain skills use `resolve_customization.py --with-guidance` with the same roots. One call returns customization, languages, the selected work and any `activation.module_guidance`. Add `--config-key modules.<code>.<key>` for additional settings.

`render_skill.py --require-version 5` includes guidance and [personal preferences](configuration.md#personal-working-preferences) automatically in the printed workflow. Treat the response as private. Only the workflow itself goes into a snapshot. For advice, add `--in-memory` to avoid creating a snapshot. With renderer version 6, pass the whole `rendered://` link to `--section` or use a relative path such as `references/example.md`. This also works for text assets, including TOML templates. Refresh older helpers through `bmad setup`.

To prepare for offline rendering, run `uv run _bmad/scripts/render_skill.py --help` from the project root while connected. For [Method tickets](ticket-tree.md), also run `uv run _bmad/method/scripts/tickets.py --help`. Repeat each command with `uv run --offline` in the same environment before disconnecting. The `uv` cache holds Python dependencies. Each activation still reads the current project settings. If a sandbox cannot write to the cache, set `UV_CACHE_DIR` to a folder it can write and prepare that one.

During a handoff, pass `--known-guidance <id>` only while the caller still has the full text in context. A match omits the body. A change of module, source, version or content returns fresh text. Start a new conversation without an ID.

### `[[bmod.config_questions]]`

Each entry is one question for `bmad setup <code>`, listed in file order in setup's summary:

| Key | Required | Meaning |
| --- | --- | --- |
| `key` | Yes | Dotted key read as `modules.<code>.<key>`. Must not equal `<code>` or start with `<code>.` |
| `prompt` | Yes | The question text |
| `default` | Yes | The default answer, keeping `{project-root}` literal |
| `scope` | No | `team` (default, written to `_bmad/config.toml`) or `user` (personal, written to `_bmad/custom/config.user.toml`) |

No other keys are allowed.

### `[bmod.config_defaults]`

Optional table of silent team defaults written by `bmad setup` under `[modules.<code>]` in `_bmad/config.toml` without prompting the user (and never overwriting existing keys), and read directly as Priority 4 runtime defaults below `_bmad/config.toml` and `_bmad/custom/config*.toml` if a key is not yet in `_bmad/config.toml`. Use `[bmod.config_defaults]` for settings with sensible defaults that users only adjust occasionally, reserving `[[bmod.config_questions]]` for choices every project must confirm at setup.

- Accepts flat keys or nested subtables flattened into dotted keys (for example, `output.format` or `auto_validate`), keeping `{project-root}` literal and expanding `{directory_name}` like `config_questions`.
- Values must be strings, booleans, or finite numbers (no lists, dates, or empty nested tables).
- Keys cannot equal `<code>`, start with `<code>.`, or collide with (or prefix-overlap) any `[[bmod.config_questions]]` key.

### `[[bmod.knowledge]]`

Optional. Lists extra help documents inside the record folder with `path` and `skills` (`"*"` by default, or a list of skill names).

### `[skill]`

| Key | Required | Meaning |
| --- | --- | --- |
| `bmod` | In a member file | The record folder name, such as `bmod-acme` |
| `source` | In a member file | Must equal the record's `update_source` |
| `required_skills` | No | What this skill alone requires |
| `recommended_skills` | No | What helps beside this skill |
| `scripts` | No | Relative paths such as `scripts/foo.py` owned by this skill and installed by setup into `_bmad/<code>/scripts/` (prefer `[bmod]` `scripts` for module-wide shared scripts) |

In a single-skill module, leave `[skill]` empty unless declaring `scripts`, because `[bmod]` in the same file already identifies the skill.

### `[skill.help]`

Optional compact Turn-1 help metadata rendered by `knowledge.py --digest`:

| Key | Required | Meaning |
| --- | --- | --- |
| `phase` | No | One of `analyze`, `plan`, `implement`, `validate`, or `anytime` |
| `summary` | No | Short 1-line digest summary overriding the first sentence of the `SKILL.md` description |
| `when` | Recommended | Crisp 1-line summary of when to recommend the skill |
| `not_when` | No | Boundary exclusions and where to route instead |
| `writes` | No | Primary artifact or output location (indexed by `--search`) |
| `after` | No | Recommended follow-up skills (`after = [...]`) |
| `persona` | Agents | Display identity such as `"Sofia, PO"` |

### Dependencies

A plain string names a skill from the same source; a table names a skill from another source:

```toml
required_skills = [
  "acme-release-notes",
  { skill = "bmad", version = "7.0.0", source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools" },
]
```

`version` is optional and cannot carry `+build` metadata. Module-wide dependencies go in `[bmod]` (including all dependencies of a single-skill module), while member-specific dependencies go in `[skill]`.

### Examples

A multi-skill record:

```toml
[bmod]
code = "acme"
version = "1.0.0"
update_source = "github:acme/skills/skills"
skills = ["acme-release-notes", "acme-agent-scout"]
required_skills = [{ skill = "bmad", version = "7.0.0", source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools" }]
pre_install_message = ""
post_install_message = ""

[[bmod.config_questions]]
key = "release_folder"
prompt = "Where should release notes go?"
default = "{project-root}/docs/releases"

[bmod.config_defaults]
include_drafts = false
max_entries = 25
```

A member skill:

```toml
[skill]
bmod = "bmod-acme"
source = "github:acme/skills/skills"
```

A single-skill module:

```toml
[bmod]
code = "acme"
version = "0.1.0"
update_source = "github:acme/acme-release-notes/skills"
required_skills = [{ skill = "bmad", version = "7.0.0", source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools" }]
pre_install_message = ""
post_install_message = ""

[skill]
```

## Reading Setup Answers

Skills read saved setup answers through BMad's config resolver using dotted keys such as `modules.acme.release_folder`, so you do not have to parse TOML files manually. Smithy wires those lookups in for you when building a module, and you can inspect the script under `_bmad/scripts/resolve_config.py` if you need exact flags.

## Agents and recurring characters

BMad discovers an agent from its installed skill’s `[agent]` definition in `customize.toml`. Discussions use the resolved display name, icon, title, role, identity, communication style and principles. Changing a display name leaves the skill ID, direct command and activation triggers unchanged. Joining a discussion runs no startup actions and loads no fact files.

Any skill can offer a recurring character, even if the skill has no agent. Put the following in the skill’s `customize.toml`. The skill can use its own characters directly. Party Mode discovers them when installed.

```toml
[[workflow.party_members]]
code = "release-critic"
name = "Reese"
title = "Release critic"
persona = "Asks what could fail after an upgrade and how to recover."

[[workflow.party_groups]]
id = "release-team"
name = "Release Team"
scene = "A release readiness meeting."
members = ["acme-agent-scout", "release-critic"]
memory = false
```

Use skill IDs for agents and unique codes for characters. Give each party a short ID such as `review-team`. The installed-agent room reserves `installed`. A module can put a shared party in its record folder’s `customize.toml`. Use an invitation or named group to include a character. The default room contains installed agents. A personal or team Party Mode override can change someone’s voice for a discussion.

When migrating from `roster.toml`, keep agent settings on their skills. A party definition in the module record’s `customize.toml` replaces the entire legacy roster. Move all guests to `[[workflow.party_members]]` and groups to `[[workflow.party_groups]]`, retaining codes and IDs so existing parties and their memories still resolve.

## `retired.toml`

Lists skills the module no longer ships. `bmad setup` offers to delete any still installed and moves `_bmad/custom/` override files for renamed skills to the new name. Retired names are never reused, and each name appears only once:

```toml
renamed = [{ from = "acme-notes", to = "acme-release-notes" }]
removed = ["acme-old-check"]
```

## `migration-<n>.toml`

A module ships version migrations beside its `bmod.toml`, and `bmad migrate` executes them in numeric `<n>` order. The `[migration]` table requires `module`, `from`, `to`, `title`, `summary`, `detect`, `guide`, and `checklist` (files missing any required key are skipped):

```toml
[migration]
module = "acme"
from = "1"
to = "2"
title = "Move v1 release notes into the v2 releases folder"
summary = "Copies legacy release files into the new per-release folder layout after making a backup."
detect = "Legacy release-*.md files exist at the repository root without a releases/ folder."
guide = """
1. Back up existing release-*.md files to .acme-v1-backup/.
2. Move each file into docs/releases/<version>/release.md.
3. Update cross-links and report moved paths.
"""
checklist = [
  "Backup created before moving any file",
  "Every release-*.md file landed in docs/releases/<version>/release.md",
]
```

## Help Files

Help has two structured pieces read by the `bmad` skill via `knowledge.py`:

- **`help/routing.toml`**: Module `role`, `not_for`, `rules`, optional `status_script` / `docs_url`, `[[routes]]` (`kind`, `when`, `recommend`, `alt`, `why`, `topic`), optional cross-module `[[slots]]` (`module` naming the target module extended, `when`, `recommend`, `why`), and optional `[[sources]]` (`id`, `when`, `how`, `tags`, `agents`) for external knowledge/tool pointers. Legacy modules shipping only `help/help.md` still fall back cleanly into `--digest` and `--search`.
- **`help/<topic>.md`**: Deep topic guides (either in `bmod-<code>/help/` for cross-cutting guides or `<skill>/help/` for single-skill guides). Each file begins with YAML frontmatter containing `title`, crisp `when`, `tags`, and optional `related` (`<owner>/<topic>`). Teams and users can add their own frontmatter-indexed `.md` guides under `_bmad/custom/knowledge/`, and `[core.knowledge_sources.<id>]` entries in `_bmad/custom/config.toml` / `config.user.toml`. See [Write the Help](../toolsmith/modules.md#write-the-help).

Use `knowledge.py --template-index` with the same skill roots as `--digest` for a compact list of usable local templates and their declared owners. Check any discovery warnings before relying on the list. Use `--templates` for full descriptions and selection criteria. Confirm shared template outputs with the selected specialist’s libraries.

## Journey files

A [Journey](../start/journeys.md) helps someone choose an approach. Put one UTF-8 TOML file per guide under `journeys/` beside the module record. Its ID combines the module code and filename. For example, `studio` can provide `studio/rehearsal` in `journeys/rehearsal.toml`.

```toml
name = "Rehearse a Talk"
when = "The audience needs to understand a complex choice."
why = "Learn which example makes the difference."
next = ["studio/recording"]

[prepare]
suggest = ["speaking-notes", "studio-coach:PRACTICE"]
guidance = "Start with the speaker's existing notes and a real audience question."

[try]
guidance = "Rehearse the opening aloud. Ask a listener to describe the choice."
```

- `name`, `when` and `why` are required single lines. Keep them short enough to compare at a glance. Optional `next` lists related Journey IDs. BMad offers installed matches when the outcome warrants it.
- Add at least one phase table, in the order you suggest. Use lowercase letters, digits and single hyphens for filenames and phase names. Each phase needs `guidance`, `suggest` or both.
- `suggest` lists installed skill IDs, `skill:CAPABILITY` menu codes or document template IDs. Only whole-skill suggestions include the skill’s `writes` hint. A template uses `bmad-facilitate` and can have zero, one or several specialists. Use `guidance` for choices within a skill, such as review effort, and for when to skip a phase.
- The guide supplies suggestions. Keep prompts, detailed procedures and decisions in the skills, templates and work they belong to. Keep status in the existing work records.

A team can add `_bmad/custom/journeys/studio/rehearsal.toml`. The same ID replaces the entire module guide. Workspace guides load before project guides. A different ID adds another choice. A malformed replacement reports a problem and withholds that ID until fixed. A change to a guide leaves previously saved copies intact.

Inspect a guide from a configured project. Repeat `--root` for other skill folders in precedence order. Substitute your own ID and path.

```bash
uv run _bmad/scripts/knowledge.py --root .agents/skills --journeys
uv run _bmad/scripts/knowledge.py --root .agents/skills --journey studio/rehearsal
uv run _bmad/scripts/knowledge.py --root .agents/skills --journey studio/rehearsal --source
uv run _bmad/scripts/knowledge.py --root .agents/skills --journey-file "./talk/journey.toml"
```

The detail view resolves current skill and template availability, agent names and menu descriptions. If an agent name, menu description or target skill has the wrong type, the affected suggestion appears as unavailable. Check the agent customization or use another suggestion. The `--source` option prints the selected TOML for copying without expanding anyone's private settings. None of these lookups start a skill or change the project.

Only a saved copy can include `confirmed_outcome`. Once the person confirms completion, put one nonempty line such as `confirmed_outcome = "Keep the shorter opening."` before the first phase. The `--journey-file` result includes that decision alongside the original phases and available follow-ons.

## Validate

Ask Smithy (`bmad-toolsmith`) to validate your module before releasing it. Manifest validation supports both flat repositories (`skills/<skill>/bmod.toml`) and multi-module grouped repositories (`skills/<module>/<skill>/bmod.toml`, where each module's skills sit one level down under `skills/` and install flat under their skill names), checking manifest schemas, module membership, SemVer rules (rejecting `-dev` prereleases and `+build` metadata), retired names, help topics and party definitions. If you are wiring validation into CI, inspect `skills/core-tools/bmad/scripts/validate_manifests.py` in the repository for its CLI arguments.

## Check an Installed Catalog

Use the installed core validator to check discovery and required dependencies across independently versioned modules. Replace `<flat-skills-root>` with the folder containing `bmad/` and the other installed skills.

```bash
uv run "<flat-skills-root>/bmad/scripts/validate_manifests.py" --installed "<flat-skills-root>"
```

A dependency needs a `SKILL.md` or `bmod.toml` file. An empty folder is insufficient. When Toolsmith checks a partial installation, it flags undeclared settings but defers unused-setting findings for modules with absent members.

A repeated folder in a computed update path produces a warning. Verify the actual published layout. The source check retains repository release rules. For `github:owner/repo/skills`, setup appends `<folder>/bmod.toml`. For a bare `github:owner/repo` it reads the root manifest. Check help, templates, roster and real activation separately.
