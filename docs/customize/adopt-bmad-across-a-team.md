---
title: 'Adopt BMad Across a Team'
description: Practical recipes to make every teammate's BMad follow your organization's rules, tools, templates, and discussion casts without forking a skill.
sidebar:
  order: 2
---

When you roll BMad out to a team, you want every developer, designer, and PM to follow the same conventions, consult the same internal tools, and produce documents in the format your organization expects. Every recipe below saves its configuration under `_bmad/custom/` (or `_bmad/config.toml` via `bmad setup`), committed to your repository so teammates inherit it on `git pull`.

Choose where a rule belongs by how broadly it applies:

- Rules that span multiple skills matching a name pattern belong in `_bmad/custom/rules.toml` (`_bmad/custom/rules.user.toml` for personal rules) through `bmad-customize`.
- Rules that apply whenever an engineer does implementation or review work belong on Amelia (`bmad-agent-dev`).
- Rules that apply to every structured document across Mary, John, Sally, Winston, Nadia, and Clio belong on `bmad-facilitate`.
- Rules that apply to one document type (such as every PRD or brief) belong in a template extension under `_bmad/custom/facilitate-templates/`.
- Shared central or module settings belong in `bmad setup` (`_bmad/config.toml`) for initial answers, and in `_bmad/custom/config.toml` through `bmad-customize` for team overrides.

:::tip[Start with `bmad-customize` for Every Recipe]
You do not need to hand-author TOML files to roll these out. Open chat, invoke `/bmad-customize`, and paste or adapt the plain-English request at the start of each recipe. `bmad-customize` creates the right file under `_bmad/custom/` and verifies the merged result. For the full TOML schema and merge rules, see [Configuration and Customization Reference](../reference/configuration.md).
:::

Every per-skill customization has a team file (`_bmad/custom/<skill>.toml`, committed) and an optional personal file (`_bmad/custom/<skill>.user.toml`, gitignored) so individuals can layer personal preferences without changing team defaults.

## Recipe 1: Standardize Tools Across All Dev Work

Use this when every coding and review run should check the same documentation servers, internal libraries, or issue trackers. Placing the rule on Amelia (`bmad-agent-dev`) applies it to every workflow she dispatches.

Ask `bmad-customize` in chat:

```text
/bmad-customize For the whole team on Amelia (bmad-agent-dev): always look up
library documentation via our context7 MCP tool before relying on memory, and
if a ticket reference is missing from the local ticket tree, search Linear via
our Linear MCP tool before asking the user.
```

`bmad-customize` adds those standing facts to `_bmad/custom/bmad-agent-dev.toml`. Commit the file so every engineer gets the same behavior.

## Recipe 2: Enforce Conventions Across Facilitated Documents

`bmad-facilitate` powers every structured document written by Mary (`bmad-agent-analyst`), John (`bmad-agent-pm`), Sally (`bmad-agent-ux-designer`), and Winston (`bmad-agent-architect`), as well as Nadia (`bmad-founder-agent-advisor`) and Clio (`bmad-creative-agent-director`).

To apply an organization-wide publishing guide to every facilitated document, ask `bmad-customize`:

```text
/bmad-customize For the whole team on bmad-facilitate: load
docs/enterprise/publishing-conventions.md as standing context on every document run.
```

To add a rule to just one document type (for example, requiring a Compliance section on every product brief), tell `bmad-customize` about that document:

```text
/bmad-customize Every product brief needs a required Compliance section after
Scope capturing the owner, target release, and security review status.
```

`bmad-customize` writes a small template extension in `_bmad/custom/facilitate-templates/` rather than copying the whole template, so future updates to the shipped brief still reach your team. See [Customize Facilitation for Your Team](./customize-a-document-for-your-team.md) for a full walkthrough.

## Recipe 3: Publish Finished Documents to External Systems

When finished documents should publish to Confluence, Notion, Google Docs, a shared Obsidian vault, or a ticket tracker after `bmad-facilitate` wraps up, ask `bmad-customize` to add a team completion rule:

```text
/bmad-customize For the whole team on bmad-facilitate: after finalizing a
document, if its status is final, publish the markdown to Confluence space
"PRODUCT" under parent page "Planning" using our Atlassian MCP tool, share the
returned URL, and ask whether to open a Jira epic in project "PROD". If the
tool fails, report the error and print the local file path.
```

`bmad-customize` writes the instruction into `on_complete` (or `external_handoffs` if you want multiple independent per-skill publishing targets that stack) in `_bmad/custom/bmad-facilitate.toml`.

:::note[Central Destinations Coming to All Services]
You can already configure shared team destinations centrally under `[core.artifact_destinations.<id>]` in `_bmad/custom/config.toml` (defaulting to `mode = "ask"` with local files as the canonical source of truth — see [Knowledge Sources and Artifact Destinations](../reference/configuration.md#knowledge-sources-and-artifact-destinations)). Central destinations will soon be integrated across all bundled skills and services; until then, use the `bmad-facilitate` customization above for active publishing. You can use `bmad-customize` to update these settings at any time just by asking.
:::

## Recipe 4: Apply Your Team's Brand and Document Formats

BMad separates project-wide visual branding from individual document templates:

- To apply a shared brand or design system, run `bmad setup` in chat and point the core tools `design_system` setting at your team's brand guide, CSS, or design-system doc so every facilitated HTML view across the project inherits it automatically unless a specific template overrides the look.
- To set a custom visual style or HTML default, ask `bmad-customize` to set `style` or `view` (`offer`, `always`, or `never`) on `bmad-facilitate` for your team.
- To use a custom template format when your organization already has a strict postmortem or PRD layout that differs sharply from the shipped version, ask `bmad-customize` to replace that template or create a dedicated variant (such as `prd-billing`) in `_bmad/custom/facilitate-templates/`. See [Write a Facilitation Template](./write-a-document-template.md).

## Recipe 5: Build Shared Custom Discussion Casts

Multi-agent features (`bmad-party-mode`, `bmad-forge-idea`, and `bmad-advanced-elicitation`, plus team discussions that `bmad-retrospective` launches via `bmad-party-mode`) use your installed module agents by default.

To give your team a reusable review panel, customer focus group, or executive advisory room, ask `bmad-party-mode` directly in chat:

```text
/bmad-party-mode Create a team party called "launch-review-board" with a
skeptical security lead, an enterprise support manager, and a finance
controller. Scene: Pre-launch go/no-go review. Push for concrete rollback plans
and support readiness before anyone says ship. Save it for the whole team.
```

`bmad-party-mode` authors the custom `party_members` and `party_groups` entries in `_bmad/custom/bmad-party-mode.toml` via `bmad-customize`. Anyone on the team can then open that room by name (for example, "party mode with launch-review-board"), and `bmad-forge-idea` can draw from the same custom personas automatically. See [Run Multi-Agent Discussions](./run-multi-agent-discussions.md).

## Recipe 6: Pin Shared Project Settings

Set `core.document_output_language` in `_bmad/custom/config.toml` for a shared document language. Keep chat preferences in personal files or tools. Test with two teammates using different chat languages. Both should see the project document language until one sets a [personal override](../reference/configuration.md#conversation-and-document-languages).

When every teammate should share the same output folder or module defaults, set those answers during `bmad setup` (which writes team-scope defaults to `_bmad/config.toml`) or pin overrides in `_bmad/custom/config.toml`. For example, to move `_bmad-output` to a shared folder across the team, ask `bmad` to update `core.output_folder` or pin `[core] output_folder` in `_bmad/custom/config.toml` (see [Configuration and Customization Reference](../reference/configuration.md)). Keep personal settings such as `core.active_initiative` out of the committed team file so teammates do not overwrite each other's active work.

## Recipe 7: Connect Knowledge Sources and Polish Rules

To wire external context, publishing targets, and strict editorial guidelines into `bmad-facilitate` today, layer three workflow settings through `bmad-customize`:

| Setting | What it does |
| --- | --- |
| `external_sources` | Tells `bmad-facilitate` where to look up external context (such as a Confluence space, competitive database, or sibling repo) when specific topics come up during a session. |
| `external_handoffs` | Defines per-skill publishing targets after a document is finalized, keeping local files intact if an external tool is unavailable. |
| `doc_standards` | Points `bmad-facilitate` at your organization's writing guide (for example, `docs/enterprise/voice-and-tone.md`) or adds specific rules such as ISO 8601 dates, stacked on top of the structural and prose review passes that thorough runs use. |

Example prompt:

```text
/bmad-customize For the whole team on bmad-facilitate: add
docs/enterprise/voice-and-tone.md to doc_standards, require ISO 8601 dates
(YYYY-MM-DD), and when competitors come up, query corp:competitive_db before
drafting differentiation sections.
```

:::note[Central Knowledge Sources and Destinations]
You can also configure shared team sources (`[core.knowledge_sources.<id>]`) and destinations (`[core.artifact_destinations.<id>]`) centrally in `_bmad/custom/config.toml` (with personal entries and overrides in `_bmad/custom/config.user.toml`; see [Knowledge Sources and Artifact Destinations](../reference/configuration.md#knowledge-sources-and-artifact-destinations)). These central values will soon be integrated across all bundled skills and services alongside existing per-skill overrides, and you can use `bmad-customize` to add or update them at any time just by asking.
:::

## Reinforce Universal Rules in `AGENTS.md`

BMad customizations load when a BMad skill runs. For short, universal rules that should also hold in plain coding chats when no BMad skill is active (such as using a specific test command or MCP documentation tool), keep them in your repository's `AGENTS.md` via `bmad-project-context` (see [Set and Maintain Project Context](../existing-codebases/set-and-maintain-project-context.md)).

| Layer | Scope | Best used for |
| --- | --- | --- |
| `AGENTS.md` (via `bmad-project-context`) | Every coding session, even outside BMad | Short repo-wide rules, command caveats, and observed pitfalls |
| Agent customization | Every workflow that agent runs | Role focus, tool defaults, and persistent domain rules |
| Workflow or template customization | One workflow or one document type | Review depth, required sections, editorial standards, publishing hooks |
| Shared project config (`bmad setup`) | Whole project | Output folder, design system, and module setup answers |

## Multi-Repo and Worktree Topologies

You can organize `_bmad/` and your installed skills to fit single-repo or multi-repo projects on any AI harness:

| Topology | Where `_bmad/` and planning live | How each repo connects |
| --- | --- | --- |
| **Single repository** | `<repo>/_bmad/` and `<repo>/_bmad-output/` | Automatic upward discovery from anywhere inside the repo |
| **Shared-parent polyrepo** | `<workspace>/_bmad/` and shared planning output (`_bmad-output/` or a dedicated folder such as `_bmad-obeya/`) above sibling repos | Sibling repos automatically inherit the parent workspace; a repo with its own `_bmad/` stacks team and personal overrides on top |
| **Scattered polyrepo** | `<workspace>/_bmad/` in a separate folder (such as a dedicated planning repo) | Run `git config bmad.workspace <path-to-workspace>` in each linked repo (and optionally point workspace `core.output_folder` at `{project-root}/_bmad-obeya`) |
| **Out-of-tree worktrees** | Main checkout's `_bmad/` or linked `bmad.workspace` | Resolved automatically through `.git` `commondir`, reading main-checkout `*.user.toml` files read-only until worktree-local files exist |
| **Nested worktrees** (such as `<repo>/.claude/worktrees/<name>`) | The worktree's own `_bmad/`, or the main checkout's through `commondir` | Resolved like out-of-tree worktrees; the parent-folder walk skips the main checkout around the worktree, so it stacks only when `bmad.workspace` names it |

- **Per-repo opt-out:** Add `standalone = true` under `[core]` in a repo's `_bmad/config.toml` or `_bmad/custom/config*.toml` to keep workspace inheritance off for that repo, or pass `--no-workspace` to `resolve_config.py`, `resolve_customization.py`, `render_skill.py`, `tickets.py`, or `read_store.py`.
- **Where skills live (harness discovery):** Skills remain separate from `_bmad/` so they keep working even inside repositories where `bmad setup` has not been run yet. Some AI harnesses (such as Antigravity) stop skill discovery at a repository's `.git` boundary, so skills placed only in a shared-parent folder above sibling repos can be hidden when a session opens inside a child repo:
  - **User-global install** (`~/.agents/skills/`, `~/.claude/skills/`, `~/.codex/skills/`, etc.) works everywhere across scattered repos, shared-parent repos, and worktrees regardless of `.git` boundaries.
  - **Repo-local install** (`.claude/skills/`, `.agents/skills/`, `.agent/skills/`, `.cline/skills/`, `.codex/skills/`, `.cursor/skills/`, `.windsurf/skills/`) pins exact skill versions inside each repository when a harness stops at `.git` or clones are scattered.
  - **Shared-parent install** only reaches child sessions on harnesses that walk past `.git` (or when sessions open at the shared workspace root itself).

## Troubleshooting

- In a scattered polyrepo, `bmad.workspace` lets the configuration scripts find the shared workspace. Some skills, including `bmad-agent-dev`, look for `_bmad/` in the current directory and its parents before they call those scripts. If the skill says BMad is missing after you link the workspace, use a local directory link as described below.
- When an override does not take effect, ask `bmad-customize` to inspect your overrides, or verify the file under `_bmad/custom/` matches the exact skill directory name (for example, `bmad-agent-dev.toml`, not `bmad-dev.toml`).
- When an MCP tool does not run, confirm the exact tool name exposed by your connected MCP server in the current session, because a rule naming a disconnected server is skipped until that server is active.
- When you need exact TOML keys or CLI inspection commands, see [Configuration and Customization Reference](../reference/configuration.md). For multi-team planning workflows, see [Plan Inside an Organization](../plan/plan-inside-an-organization.md).

### Link the Shared Runtime Into a Scattered Repository

In the shared workspace, set `core.output_folder` to an absolute path inside that workspace. If the workspace is shared with other clones, use `bmad-customize` to put that machine-specific path in the personal `_bmad/custom/config.user.toml` rather than the committed `_bmad/custom/config.toml`. This keeps planning output shared when you run a skill from a linked code repository.

:::caution[Check for linked worktrees]
Run `git worktree list` in the code repository. Use this workaround only if the list shows a single checkout. If it shows multiple worktrees, keep `bmad.workspace` and skip the steps below. Both procedures unset that setting in the Git config shared by every worktree of the code repository.
:::

From the root of a code repository that has no local `_bmad/`, remove the `bmad.workspace` pointer and link the shared `_bmad/` into the repository. If both remain, the shared workspace is still treated as an outer layer, and its `{project-root}`-relative paths follow the workspace instead of the code repository. Use the actual path to your shared installation.

On macOS or Linux, create a symbolic link.

```bash
ln -s "/absolute/path/to/planning/_bmad" _bmad
git config --local --unset bmad.workspace
printf '\n/_bmad\n' >> "$(git rev-parse --git-path info/exclude)"
```

On Windows, create a directory junction in PowerShell.

```powershell
New-Item -ItemType Junction -Path _bmad -Target "C:\path\to\planning\_bmad"
git config --local --unset bmad.workspace
Add-Content -Path (git rev-parse --git-path info/exclude) -Value "`n/_bmad"
```

Run your skill from the code repository. Run `bmad setup` and `bmad status` from the shared workspace, where the actual runtime lives.
