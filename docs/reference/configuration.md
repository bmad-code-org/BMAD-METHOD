---
title: Configuration and Customization Reference
description: How BMad layers team and personal configuration files, how overrides merge, and how to tailor skills through the BMad Agent or bmad-customize.
sidebar:
  order: 7
---

BMad keeps your settings and customizations separate from installed skill files so updates never overwrite your changes. You do not need to memorize file paths or edit TOML by hand to use this system.

## Start by Asking in Your Language

The easiest way to configure or customize anything in BMad is to describe what you want in chat. You can talk directly to `bmad-customize`, or ask the BMad Agent (`bmad`), which knows how to route your request to `bmad setup` or `bmad-customize` and apply the change for you.

```text
Hey BMad, customize the dev agent to always check our API compatibility rules when modifying endpoints, and default to high review.
```

```text
/bmad-customize Add a Security Sign-off section to every PRD for the whole team, and set my personal writing voice guide at .local/my-voice.md just for me.
```

If you want to know what can be tailored on a specific agent or skill, ask `"Hey BMad, what can I customize on Winston?"` or ask `bmad-customize` directly. Both read the installed skill's own options rather than guessing, show you the proposed change before writing, and verify that your override applies cleanly.

## Central Configuration Files

Project-wide setup answers, unasked module defaults, and shared overrides merge across four TOML layers in a single repository, where higher-priority layers win when the same key appears in more than one place:

```text
Priority 1 (wins): _bmad/custom/config.user.toml          (project personal overrides, gitignored)
Priority 2:        _bmad/custom/config.toml               (team overrides, committed)
Priority 3:        _bmad/config.toml                      (setup-owned project defaults, committed)
Priority 4 (base): <module>/bmod.toml [bmod.config_defaults] (shipped unasked module defaults)
```

When a repository also inherits an outer workspace `_bmad/` directory, the workspace's team and personal layers stack beneath the repository's layers (see [Multi-Repo Workspaces, Worktrees, and Layer Stacking](#multi-repo-workspaces-worktrees-and-layer-stacking)).

Running `bmad setup` writes prompted team answers and seeds `[bmod.config_defaults]` into `_bmad/config.toml` (and personal setup answers to `_bmad/custom/config.user.toml`) without overwriting existing keys (a `config.toml` saved with a UTF-8 byte-order mark, as Windows PowerShell 5.1 writes it, is read and filled the same way); runtime resolution also falls back to `[bmod.config_defaults]` at the lowest priority if a key has not been written to `_bmad/config.toml` yet. Setup preserves your overrides under `_bmad/custom/` (only renaming a per-skill file if a retired skill moves to a new name), and `bmad-customize` edits `_bmad/custom/config.toml` or `_bmad/custom/config.user.toml` without mutating `_bmad/config.toml`. Inside a fresh linked worktree where gitignored personal `*.user.toml` files (`config.user.toml`, `rules.user.toml`, `<skill>.user.toml`) are absent locally, BMAD reads your main checkout's `*.user.toml` files read-only until you create a worktree-local file.

| Setting | Scope | What it controls |
| --- | --- | --- |
| `core.output_folder` | Team | Root folder holding initiatives, standalone epics, `backlog/`, and run folders (defaults to `_bmad-output`; for a multi-repo workspace, setup recommends a common parent folder or a `bmad.workspace` link, or a shared `../_bmad-output`) |
| `core.communication_language` | Personal only | Conversation, progress, questions and approval options |
| `core.document_output_language` | Team / Personal | Prose in new documents, including drafts and companion files |
| `core.project_name` | Team | Project name (defaults to the folder name) |
| `core.active_initiative` | Personal | Your default folder relative to `core.output_folder`. Ask BMad to switch or clear it. |
| `core.standalone` | Team / Personal | Set to `true` in a repository's central config to ignore any outer parent or linked workspace `_bmad/` layer and resolve only that repository's own `_bmad/` |
| `core.models` / `core.models.<harness>` | Personal | Ordered model preference lists per semantic tier (`quick`, `standard`, `deep`, optional `router` for System-1 decisioning/routing models such as Gemini Decision or Jev); entries may be plain model names or `{ model, tool }` tables for models delivered over a CLI or MCP; unlike generic list appends, a higher-priority layer or harness table replaces the list for that tier (and an explicit empty list `[]` clears it before fallback to `standard`, where empty `standard` means the active session model); tracks `seen_models` deltas per harness |
| `core.capabilities` / `core.capabilities.<harness>` | Personal | Interactive harness flags (`subagents`, `inline_visuals`, `computer_use`, `browser_interaction`) with optional per-harness overrides |
| `core.tooling` | Personal | Detected local CLIs (`clis`), deep-research MCPs/subscriptions (`deep_research`), media/visual tools (`media`), external doc/storage/hosting services (`external_services`), per-domain `preferred` picks, and `ignore` opt-outs |
| `core.knowledge_sources.<id>` | Team / Personal | Named read-in context sources (`kind`: `mcp` \| `cli` \| `path` \| `url`, `target`, optional `tool`, `scope`, `guidance`, `mode`) where existing team or personal truth lives |
| `core.artifact_destinations.<id>` | Team / Personal | Named one-way write-out projections (`kind`: `mcp` \| `cli` \| `path` \| `host`, `target`, `for`, optional `tool`, `format`, `mode`, `guidance`) where finished artifacts publish or preview |
| `modules.method.repo_topology` | Team | `monorepo` (default) for a single repository, or `polyrepo` when this repository is one of several sibling repositories; setup detects clues and asks you to confirm |
| `modules.core-tools.design_system` | Team | Optional path to your brand guide, `DESIGN.md`, CSS tokens, or design-system folder for facilitated HTML pages and Deep Recon reports |
| `modules.founder.record_folder` | Team | Folder holding Nadia's business record (defaults to `company/`) |
| `modules.creative.record_folder` | Team | Folder holding Clio's creative record (defaults to `creative/`) |
| `modules.creative.voice_guide` | Personal | Optional path to an existing personal writing or speaking voice guide (defaults to empty `""`; falls back to `{record_folder}/voice-bible.md` when unset) |

Custom modules you install add their own setup questions under `modules.<code>.<key>`; see [Module Files](./module-files.md).

:::note[Environment and Integration Settings Rollout]
`core.models`, `core.capabilities`, `core.tooling`, `core.knowledge_sources`, and `core.artifact_destinations` schemas and resolvers are in place but are not prompted during `bmad setup` while bundled skills adopt them. Use `bmad-customize` if you want to configure or update them early.
:::

## Conversation and Document Languages

You can skip language settings. To speak Portuguese and write English plans, put the first setting in your gitignored `_bmad/custom/config.user.toml` file.

```toml
[core]
communication_language = "Português"
```

For a team that writes in English, add the second setting to `_bmad/custom/config.toml`. If the file has a `[core]` section, use it.

```toml
[core]
document_output_language = "English"
```

- **Chat** follows your explicit request, then your personal BMad choice, then a personal preference your tool supplies, then the language you use. Remove your personal key to return control to the tool. BMad ignores shared chat settings.
- **New documents** follow your request for that document, then your personal override, then the team default. With neither setting they follow the conversation. For a personal override, put the document key in your user file. Remove it to inherit again.

If you use a skill without BMad Core, set your preferences in your own instructions, such as a personal `AGENTS.md` or your tool’s user settings. Keep personal chat preferences out of shared files.

A one-time request leaves both files alone. Changing chat alone preserves your chosen document language. Existing documents keep their language unless you ask for translation. Asking for a translation changes only that document. BMad keeps the conversation in your preferred language. Frontmatter keys at every level, machine values, commands, IDs, quoted evidence and headings read by scripts stay intact.

Ask BMad to show the settings and their sources, or run `uv run _bmad/scripts/resolve_config.py --resolve-languages` from the project. The command shows saved values or fallback rules. Rendered workflows distinguish personal settings from team settings even when both specify the same language. Only the live conversation can supply a host preference or one-time request. Use `--check` separately to diagnose invalid settings.

## Personal Working Preferences

Ask “Remember that I like a draft first” to set a preference across modules and initiatives in this installation. You can also edit the note in `_bmad/custom/config.user.toml`.

```toml
[core]
working_preferences = """
Show me a draft first.
Talk me through decisions that would be hard to reverse.
"""
```

“Walk me through this one” changes the current task. Ask BMad to remember, revise or forget a preference for a lasting change. Your preferences guide what BMad tackles first, the order of work and when it involves you. When you leave those choices open, BMad recommends an approach based on the task. A preference grants no permission to act or skip team requirements.

BMad reads the note only from the personal layer. Shared values are ignored. The note stays out of ordinary configuration output, render caches, documents and handoffs. In Git, the writer checks that the file is ignored and untracked. If the check fails, the preference still applies in chat. Forgetting removes only the local note. BMad tells you if a workspace or main checkout preference still applies. It leaves that source untouched.

A linked worktree without its own `config.user.toml` can read the main checkout's file. Saving creates a local copy that keeps the other settings. A local file takes precedence as a whole. Independent installations start with their own preferences.

### Markdown only

Ask `bmad-customize` to use Markdown only. To set it yourself, edit `_bmad/custom/config.user.toml` for this installation or `_bmad/custom/config.toml` for a team default. If the file already has a `[core]` table, set `projections` there.

```toml
[core]
projections = false
```

The facilitator and other participating skills skip automatic HTML views, previews and offers. You can still request a prototype or run `/bmad-artifact` for a one-time view. Your preference and existing snapshots stay intact. Skills that produce their own reports need to adopt the setting separately.

A personal value overrides the team default. Remove it to inherit again. Set it to `true` to restore each skill’s normal behavior. The facilitator defaults to [offering useful views](../customize/write-a-document-template.md#control-self-contained-html-views) unless a caller, preference or template specifies otherwise.

### Active work

Setup, switching and ticket lookup use the same output folder. `~/out` points to `out` in your home directory. Ordinary relative paths start at the project root. If an earlier setup created a literal `~` directory in the project, review its contents before switching. Existing files stay in place.

Ask BMad to remember a folder such as `initiative-checkout` in the current checkout. BMad saves `core.active_initiative` in the ignored `_bmad/custom/config.user.toml`. The writer checks Git's ignore rules and refuses to write to a tracked personal file. The `--scope project` argument means this checkout’s personal settings.

Naming a ticket or file for one request leaves your default alone. Two sessions in the same checkout use the same default. Linked worktrees can reuse preferences from the main checkout, but each chooses its own active folder. Switching branches in the same checkout keeps the setting. Select the actual folder under the output folder. A link to it cannot serve as a selection. Existing defaults explicitly set in a local project configuration still apply if no personal selection overrides them. Clear or reselect it after changing the output folder.

From the project root, these commands select a folder and show the effective setting.

```bash
uv run _bmad/scripts/detect_env.py write --project-root . --scope project --input '{"active_initiative":"initiative-checkout"}'
uv run _bmad/scripts/resolve_config.py --project-root . --key core.output_folder --key core.active_initiative
```

Use `{"active_initiative":null}` to clear your choice. For a single lookup, use [`tickets.py context`](./ticket-tree.md#ticketspy-subcommands) with the path relative to your output folder.

## Multi-Repo Workspaces, Worktrees, and Layer Stacking

Read-only BMad config, customization, and ticket scripts discover `_bmad/` using the same three-phase lookup without requiring `--project-root` (`read_store.py` still needs it; mutating setup and onboarding commands stop at repository and worktree boundaries):

1. **Walk up from the working directory** to the nearest folder containing `_bmad/` (covering single-repo and shared-parent polyrepo layouts).
2. **Follow linked git worktrees** via `.git` -> `gitdir` -> `commondir` back to the main checkout (preserving monorepo subdirectory offsets), then walk up from there.
3. **Follow local git workspace links** from `<common-git-dir>/config`'s `[bmad] workspace = <path>` (`git config bmad.workspace <path>`), allowing scattered repositories and their linked worktrees to share one workspace `_bmad/`. Relative `bmad.workspace` paths resolve against the repository's main checkout root (use an absolute path for git submodules or non-standard `.git` layouts); BMad parses `[bmad]` directly in `<common-git-dir>/config` without following `[include]`, `includeIf`, or `config.worktree`.

When walking up parent folders for an outer workspace, a linked worktree skips its own main checkout, even when the worktree sits inside it (such as `<repo>/.claude/worktrees/<name>`); a workspace above the main checkout, or one set with `bmad.workspace`, still stacks.

When both an outer workspace root and an inner repository define `_bmad/` (stacking at most one outer workspace root beneath the inner repo), `resolve_config.py`, `render_skill.py`, and `tickets.py` merge seven layers in priority order:

```text
Priority 1 (wins): <repo>/_bmad/custom/config.user.toml       (repo personal overrides)
Priority 2:        <workspace>/_bmad/custom/config.user.toml  (workspace personal overrides)
Priority 3:        <repo>/_bmad/custom/config.toml            (repo team overrides)
Priority 4:        <repo>/_bmad/config.toml                   (repo setup defaults)
Priority 5:        <workspace>/_bmad/custom/config.toml       (workspace team overrides)
Priority 6:        <workspace>/_bmad/config.toml              (workspace setup defaults)
Priority 7 (base): <module>/bmod.toml [bmod.config_defaults]  (shipped unasked module defaults)
```

`resolve_customization.py` and `read_store.py` stack the workspace's and the repository's own override files in the same order.

Outer workspace layers expand `{project-root}` and relative paths against the workspace root. A nested project can use a workspace selection only when it shares the same output folder and checkout.

- **Isolating a standalone repo:** Set `core.standalone = true` in a repo's `_bmad/config.toml`, `_bmad/custom/config.toml`, or `config.user.toml` to disable workspace inheritance, or pass `--no-workspace` for one-off isolation on `resolve_config.py`, `resolve_customization.py`, `render_skill.py`, `tickets.py`, or `read_store.py`.
- **Write protection across boundaries:** Mutating setup and onboarding commands refuse to modify an outer parent workspace or linked `bmad.workspace` target unless you pass `--project-root <workspace>` explicitly.
- **Standalone skill degradation:** Skills and scripts work without any `_bmad/` folder by falling back to `{skill-root}` defaults when central state is optional, or exiting cleanly with a setup prompt when central workspace state is required.

## Knowledge Sources and Artifact Destinations

BMad splits external integrations cleanly by direction under `[core]` so teams and individuals do not have to repeat the same Confluence space, Notion workspace, Obsidian vault, sibling repo, or preview host in every skill:

- **`[core.knowledge_sources.<id>]`** *(read-in)*: Declares where existing team or personal context lives (`kind = "mcp" | "cli" | "path" | "url"`, `target`, optional `tool` matching a detected CLI or `core.tooling.external_services` entry, optional `scope` tags such as `["architecture", "product"]`, `guidance`, and `mode = "active" | "disabled"`).
- **`[core.artifact_destinations.<id>]`** *(write-out / projection)*: Declares where finished deliverables project (`kind = "mcp" | "cli" | "path" | "host"`, `target`, `for` artifact category tags or `["*"]`, optional `tool`, `format = "markdown" | "html" | "both"`, `mode = "ask" | "manual" | "auto" | "disabled"`, and `guidance`).

:::note[Rollout Status and Updating Settings]
Configuring central `knowledge_sources` and `artifact_destinations` is available now and will soon be integrated across all bundled skills and services. Until individual skills adopt central resolution, per-skill `workflow.external_sources`, `workflow.external_handoffs`, and `on_complete` overrides remain what `bmad-facilitate` executes directly. You can use `bmad-customize` to configure or update these values at any time.
:::

```toml
# Team layer: _bmad/custom/config.toml (committed)
[core.knowledge_sources.eng-confluence]
kind = "mcp"
tool = "atlassian"
target = "space=ENG"
scope = ["architecture", "product"]
guidance = "Consult ADRs before assuming stack choices; live repo code still wins on conflict."

[core.artifact_destinations.team-confluence]
kind = "mcp"
tool = "atlassian"
target = "space=PRODUCT, parent=Planning"
for = ["prd", "architecture", "research"]
mode = "ask"

[core.artifact_destinations.staging-previews]
kind = "host"
tool = "gh"
target = "gh-pages"
for = ["html-preview", "mockups"]
format = "html"
mode = "ask"
```

```toml
# Project personal layer: _bmad/custom/config.user.toml (gitignored; highest priority)
# Personal source plus a sparse override flipping mode on an inherited team destination
[core.knowledge_sources.personal-vault]
kind = "mcp"
tool = "vault-brain"
target = "vault=main"
scope = ["research", "creative"]

[core.artifact_destinations.team-confluence]
mode = "auto"
```

Three rules govern every destination:

- **Canonical source of truth vs. projection:** Your local repository and `{output_folder}` (or module record folder) remain the canonical source of truth. `artifact_destinations` are one-way downstream projections so local files never silently diverge or get lost if an external service is unavailable.
- **Explicit confirmation by default:** Every destination defaults to `mode = "ask"`, meaning skills must show the exact destination and payload summary before executing any external write. Use `mode = "manual"` for on-request-only targets, `mode = "auto"` only when explicitly opted in (unfinished drafts still require confirmation), and `mode = "disabled"` in a higher layer to mute an inherited entry.
- **Layering and backward compatibility:** Shared team entries belong in `_bmad/custom/config.toml` (committed). Project personal entries and sparse overrides of team entries (such as changing `mode`, `scope`, or `for`) belong in `_bmad/custom/config.user.toml` (gitignored, highest priority). Replacing `scope` or `for` in a higher layer replaces that entry's tag list cleanly rather than appending stale tags. The central config resolver also preserves backward compatibility with existing per-skill `workflow.external_sources` and `workflow.external_handoffs` overrides as bundled skills adopt central sources and destinations.

## Cross-Skill Rules and Per-Skill Override Files

Every customizable skill ships a `customize.toml` inside its installed directory defining its defaults. Never edit installed skill files, because updates overwrite them. Instead, shared cross-skill rules and sparse per-skill overrides sit under `_bmad/custom/` and merge in five layers:

```text
Priority 1 (wins): _bmad/custom/<skill>.user.toml   (personal skill overrides, gitignored)
Priority 2:        _bmad/custom/rules.user.toml     (personal cross-skill rules, gitignored)
Priority 3:        _bmad/custom/<skill>.toml        (team skill overrides, committed)
Priority 4:        _bmad/custom/rules.toml          (team cross-skill rules, committed)
Priority 5 (base): <skill-dir>/customize.toml       (shipped defaults)
```

In `rules.toml` and `rules.user.toml`, each `[[rules]]` entry targets installed skill folders via `match` glob patterns (and optional `id` or `surface`), supplying `[rules.agent]` or `[rules.workflow]` tables. Keys not declared by a matched skill's `customize.toml` are skipped cleanly at load time unless they sit inside an open `{}` table such as BMad Eval's `[workflow.profiles]`.

```toml
# Team cross-skill rules: _bmad/custom/rules.toml (committed)
[[rules]]
id = "team-workflow-standards"
match = "bmad-*"

[rules.workflow]
persistent_facts = ["file:{project-root}/docs/api-standards.md"]
on_complete = "Log a one-line outcome summary to {project-root}/docs/run-log.md"

[[rules]]
id = "agent-date-format"
match = "bmad-agent-*"

[rules.agent]
persistent_facts = ["Always format dates in ISO 8601 (YYYY-MM-DD)."]
```

Personal cross-skill rules use the exact same `[[rules]]` schema in `_bmad/custom/rules.user.toml` (gitignored).

:::caution[Keep Override Files Sparse]
Only include the settings you intentionally change. Copying an entire `customize.toml` into `_bmad/custom/` locks in old defaults and prevents future skill improvements from taking effect.
:::

[Chat icons](../customize/customize-bmad.md#change-or-hide-chat-icons) use per-skill `agent.icon` or `workflow.icon`. An empty string hides that icon even when the default is nonempty.

## How Overrides Merge

When BMad loads your configuration or a skill's overrides, each value shape merges predictably:

| Value shape | Merge behavior |
| --- | --- |
| Scalar (text, number, boolean) | Higher-priority layer replaces lower-priority layer |
| Table (`[section]`) | Merges recursively key by key |
| Keyed array of tables (items sharing a `code` or `id` key) | Matching keys replace in place; new keys append |
| Any other list | Appends in order: base defaults, then team overrides, then personal overrides |

Two boundaries apply to every override:

- An override file cannot delete an item from a base list. To silence a keyed shortcut, override it by `code` with a no-op instruction, or build a separate skill with [Toolsmith](../toolsmith/toolsmith.md) if you want deeper structural changes.
- An agent's name and title stay fixed so calling an agent by name remains predictable; creating a brand-new named persona belongs in a custom agent skill or a custom [party mode](../customize/run-multi-agent-discussions.md) cast.

## What Agents and Workflows Share

Across all named agents, overrides under `[agent]` let you adjust focus, communication style, standing principles, persistent facts or reference files loaded on every session, startup steps before or after greeting, and optional custom shortcuts. Across workflow skills, overrides under `[workflow]` let you attach standing context, startup steps, and completion hooks alongside whatever options that individual skill exposes.

Rather than maintaining a static catalog of every skill's options here, every skill defines its own customizable settings right beside its prompt. For example, you might ask the BMad Agent to switch `bmad-agent-dev` to the `high` review level or point `review_model` at a specific reviewer target, tell Sofia (`bmad-agent-po`) to publish stories to Jira only when work starts, configure `bmad-facilitate` to save documents in your team's preferred mode and style, or save a custom focus group in `bmad-party-mode`. Whenever you reference a local file inside a custom instruction, write the path from `{project-root}` so it works from any subdirectory.

### Toolsmith preferences

Per-skill `[workflow]` defaults apply to the current project. Projects can inherit settings from a shared [workspace](#multi-repo-workspaces-worktrees-and-layer-stacking). Unrelated projects need their own settings.

Smithy reads `skills_folder`, `reports_folder`, `review`, `review_model`, `coaching`, `research` and `testing`. [Eval](eval-format.md#project-settings) owns session and model profiles, isolation and evidence. [Optimize](../toolsmith/bmad-optimize.md) reuses those profiles and adds its own objectives and stop limits. Put machine paths in personal overrides. Keep test-specific goals, prompts and cases in the suite.

## Inspecting or Automating Further

`bmad-customize` automatically validates merged overrides whenever it writes a file, and you can always ask the BMad Agent what configuration is currently active in your project. If you are building CI automation or want to inspect the underlying resolution and rendering scripts directly, see the scripts under `_bmad/scripts/` in your project or in the BMAD-METHOD repository.

## Verify a Skill Override

Use [customization inspection](eval-format.md#customization-plans) for effective scalar sources, duplicate list items and workflow rendering. A schema check alone cannot tell you whether the selected branch runs or improves the result.
