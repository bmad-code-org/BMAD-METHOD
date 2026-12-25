---
title: 'Upgrade from BMad v6'
description: What changed between BMad v6 and v7, which v7 agent or skill replaces each v6 skill, and how to migrate a v6 project or start fresh.
---

If you're moving from 6.12.4 to 7.3, start with the files you have. You can bring forward specs and story breakdowns from `bmad-spec`, sprint history from sprint planning, or both. Back up both your configuration and your work before installing v7.

## What Changed

The diagram compares the v6 sprint workflow with the v7 ticket tree. If you used `bmad-spec` in late v6, you could already wait to break down a spec. In v7, Sofia keeps the decisions and dependencies for multiple epics together, so you can plan the next epic while leaving later ones as outlines.

![Side by side: v6 runs a brief, PRD, UX, and architecture, then sprint planning writes every epic and story up front, then each story is created, built, and reviewed, then the epic retrospective; v7 writes the initiative, with a PRD, UX, and architecture only when it needs them, plans stories only for the epic that is starting while later epics stay outlines, builds those stories one at a time, runs the retrospective, and moves to the next epic](/diagrams/v6-to-v7.svg)

| Area | v6 | v7 |
| --- | --- | --- |
| Where you start | `bmad-help` points you to a skill | [The BMad Agent](./the-bmad-agent.md) (`bmad`) answers questions, runs setup, updates, and migrations, and names the next step |
| Agents | Menus that list separate skills | Specialists you talk to in your language, who coach the document or start the skill your request needs |
| Planning documents | Separate skills such as `bmad-prd`, `bmad-ux`, and `bmad-architecture` | Mary, John, Sally, and Winston coach the same documents, and more, through `bmad-facilitate` |
| Epics and stories | `epics.md` and `sprint-status.yaml`, written up front by sprint planning | A [ticket tree](../reference/ticket-tree.md) that Sofia keeps, with initiative and epic documents and story entries in `tickets.toml` |
| Building | `bmad-quick-dev`, or `bmad-create-story` followed by `bmad-dev-story` | Amelia (`bmad-agent-dev`, interactive or `auto`), who can also coordinate a whole epic. Review the work at `built` before marking it done |
| Configuration | YAML files such as `_bmad/core/config.yaml` and `_bmad/bmm/config.yaml` | Layered TOML in `_bmad/config.toml` and `_bmad/custom/` |
| Modules | `module.yaml`, a setup skill, and a help CSV | A module record (`bmod.toml`) that `bmad setup` registers |
| Installer | The v6 `npx bmad-method install` | `npx bmad-method` wraps the Skills CLI; the Skills CLI and plugin marketplaces also work |

## Where Each v6 Skill Went

`bmad setup` offers to delete retired skills it finds and moves your customizations for renamed ones.

| v6 skill | In v7 |
| --- | --- |
| `bmad-help` | `bmad`, renamed |
| `bmad-quick-dev`, `bmad-create-story`, `bmad-dev-story`, `bmad-dev-auto` | [Amelia](../agents/amelia-dev.md) (`bmad-agent-dev`, interactive or `auto` mode) |
| `bmad-qa-generate-e2e-tests` | Ask Amelia to run `TEST` for an existing feature |
| `bmad-checkpoint-preview` | `bmad-walkthrough`, renamed |
| `bmad-prd`, `bmad-create-prd`, `bmad-edit-prd`, `bmad-validate-prd` | [John](../agents/john-pm.md) (`bmad-agent-pm`) |
| `bmad-product-brief`, `bmad-prfaq` | [Mary](../agents/mary-analyst.md) (`bmad-agent-analyst`) |
| `bmad-ux`, `bmad-create-ux-design` | [Sally](../agents/sally-ux-designer.md) (`bmad-agent-ux-designer`) |
| `bmad-architecture`, `bmad-create-architecture` | [Winston](../agents/winston-architect.md) (`bmad-agent-architect`) |
| `bmad-spec`, `bmad-sprint-planning`, `bmad-sprint-status`, `bmad-create-epics-and-stories`, `bmad-check-implementation-readiness` | [Sofia](../agents/sofia-po.md) (`bmad-agent-po`) |
| `bmad-correct-course` | Sofia: tell her "this changed, what now" |
| `bmad-market-research`, `bmad-domain-research`, `bmad-technical-research` | `bmad-deep-recon` |
| `bmad-document-project`, `bmad-generate-project-context` | `bmad-project-context` |
| `bmad-editorial-review` and the `bmad-review-*` skills | `bmad-review`, as lenses |
| Scrum Master, QA, Quick Flow Solo Dev, and Tech Writer agents | Retired: Sofia plans the stories, and [Amelia](../agents/amelia-dev.md) builds and tests them |
| BMad Builder (`bmad-agent-builder`, `bmad-workflow-builder`, `bmad-module-builder`, `bmad-eval-runner`) | [Toolsmith](../toolsmith/toolsmith.md): Smithy (`bmad-toolsmith`) and `bmad-eval` |
| Creative Intelligence Suite (`bmad-cis-*`) | [Creative](../creative/creative.md): Clio (`bmad-creative-agent-director`) |

`bmad-brainstorming`, `bmad-party-mode`, `bmad-advanced-elicitation`, `bmad-code-review`, `bmad-retrospective`, and `bmad-customize` keep their names, and several of them were rebuilt. `bmad setup` flags incompatible overrides on installed skills via `custom_incompatible` (undeclared keys or invalid values that prevent a skill from starting); update or remove them with `bmad-customize`. If you have older `_bmad/custom/bmad-build*.toml` overrides, `bmad-agent-dev` does not read them — transfer compatible settings into `_bmad/custom/bmad-agent-dev.toml` with `bmad-customize` (`workflow.review`, mapping legacy `quick`/`thorough` to `low`/`medium`/`high`, `workflow.on_complete`, and moving legacy `workflow.persistent_facts` and `workflow.activation_steps_*` to `agent.persistent_facts` and `agent.activation_steps_*`).

## Choose Your Path

| Your project | What to do |
| --- | --- |
| v6.5 to v6.12, with planning files you want to keep, such as `SPEC.md`, `epics.md`, `sprint-status.yaml`, or dated PRD and architecture folders | Migrate it, as described below |
| v6.0 to v6.4 | [Start fresh in v7](#start-fresh-in-v7) at your next clean epic boundary, rather than migrating twice |
| In the middle of an epic | Finish the epic first, then migrate at the epic boundary |
| Built on Game Dev Studio | Stay on v6 until its v7 module ships |
| Not ready to move | Keep updating v6.12 with `npx bmad-method@6 install`; the v6 documentation stays on the [V6.12 branch](https://github.com/bmad-code-org/BMAD-METHOD/tree/V6.12) |

## Migrate a v6 Project

### Keep your language choices

Before cleanup, review the language values and file scopes with `/bmad setup`. The old installer sometimes put a default chat language in team config. BMad ignores shared chat settings. Adopt one personally if you want it. Compare conflicts with newer settings before choosing what to keep. Confirm whether a document language applies to you or the team.

Cleanup protects legacy files with unverified choices. Once you have verified the [effective preferences](../reference/configuration.md#conversation-and-document-languages), you can repeat setup. A conflicting legacy source stays protected while it differs from the saved choice.

If you already ran cleanup, ask BMad to check a known `.v6-v7-migration-backup-<datetime>/_bmad/` for just the two language keys. Look in the root and custom TOML files or the old Core and BMM YAML files. Reapply selected values through setup without replacing current files. If no backup is available, enter your preferences again.

:::note[Prerequisites]
- A v6 project with `_bmad/` and its output folder, `_bmad-output/` by default
- Git, or another way to copy both folders
:::

### 1. Back Up Your Project

Commit `_bmad/` and your output folder, or copy both somewhere safe. Setup and the migration each back up what they change, but only your own copy covers everything.

### 2. Install v7

Run `npx bmad-method` and choose your modules, as described in [Install BMad](./install-bmad.md). The installer recognizes a v6 project and warns you before it upgrades.

### 3. Run Setup

Open your coding tool and ask `/bmad setup`. It lists what v6 left behind, such as old configuration keys, installer files, and customizations v7 no longer reads, and offers to remove them after it copies `_bmad/` to a backup folder. It also offers to delete retired skills. When it finds v6 planning files, it offers the v6-to-v7 migration in the same run.

### 4. Migrate Your Planning Files

Say yes when setup offers the migration, or ask `/bmad migrate` later. The migration copies `_bmad/` and your planning folders into `.v6-v7-migration-backup-<datetime>/`, asks where your planning content lives, and shows a plan. It changes nothing else until you approve.

Once you approve, the migration:

- Turns your v6 planning folder into a v7 initiative and moves each document folder whole, with its name kept
- Turns `epics.md` and `sprint-status.yaml` into a ticket tree, with each story's v6 build record as its plan
- Keeps the v6 tracking files unchanged in `archive-v6/`
- Sets the new initiative as active
- Moves files with `git mv` when they are under Git, so their history follows them

It records the plan and its checks in `migration-v6-v7/migration-v6-v7.md`.

**If you used `bmad-spec` in 6.12.4**

Include the entire `specs/spec-<slug>/` folder in your backup, including hidden files and companion documents. Check how the plan classifies each spec before you approve it.

| Files in the spec folder | What to look for in the plan |
| --- | --- |
| `SPEC.md` without `stories.yaml` | Keep the folder together as a document if it belongs to the initiative. Ask Sofia to break it down when you start the work. |
| `SPEC.md`, `stories.yaml` and `stories/` | Create an epic with its companions. Carry capabilities into requirements, story criteria into ticket entries and prior build records into plans. Archive the original spec and story list. |

For example, story `3-2` can become `32` if that ID is free. Look for the original in `v6_key` and check that its prerequisites point to the right new entries. If you have a story list but no story folder, ask how the migration will handle it before approving.

### 5. Check the Result

Review any epic statuses the migration inferred from story progress. The migration checks each plan or entry against the original story’s acceptance criteria. If a check fails or can’t be verified, the record stays in `draft`. Keep your backup, fix the reported problems and ask `/bmad migrate method` to recheck. For example, update a test that reads a moved architecture file. A mention in an old release note can stay as it is.

Compare the migration record with your backup. Check the number of stories per epic, one completed build record, one open story and its dependencies. Open a linked companion and confirm the active initiative. If anything is missing, pause work and compare the affected files with your backup before retrying.

Ask `/bmad What's next?` and compare the answer with your next planned story. Before the first build, check Amelia's local commit setting and review level. If you want to inspect the diff first, ask her to leave the changes uncommitted.

## What You Get

```text
_bmad-output/
  initiative-<name>/
    initiative-<name>.md       # the initiative, built from your v6 planning
    prd-<name>-<date>/         # each v6 document folder, moved whole
    tickets/
      tickets.toml             # your epics, in build order
      epic-<name>/
        epic-<name>.md
        tickets/
          tickets.toml         # the epic's stories, in build order
          story-<name>-plan.md # the v6 build record, now the story's plan
    archive-v6/                # v6 tracking files, unchanged
  migration-v6-v7/
    migration-v6-v7.md         # the plan and what was checked
```

## Start Fresh in v7

For v6.0 to v6.4 projects (or when you do not need to carry forward old sprint files):

1. Commit or archive your existing `_bmad/` and `_bmad-output/` folders so you keep a reference copy, then remove `_bmad/` from the project.
2. Install v7 with `npx bmad-method` and run `/bmad setup`, as described in [Install BMad](./install-bmad.md).
3. Run `bmad-project-context` to record repository rules in `AGENTS.md`, and use `bmad-distill` on any v6 specs or notes you want v7 planning agents to reference.

## Tips

- Customizations that replaced agent menu items by two-letter code no longer match, because v7 agents replaced v6's two-letter codes with descriptive uppercase codes (such as `BUILD`, `ORCHESTRATE`, `DEBUG`, or `SPEC`) or plain-English routing. Rewrite them with `bmad-customize`.
- Ask `bmad-customize` to replace obsolete `review_layers`, `quick_lenses`, or `thorough_lenses` settings before running the affected skill. Both Amelia and standalone review use `workflow.review` and `workflow.review_levels`. See [Update review settings from 7.2](../build/review-a-change.md#update-review-settings-from-72) for standalone aliases and reviewer overrides.
- If you built a module with BMad Builder, convert it with [Migrate an Old Module](../toolsmith/migrate-an-old-module.md).
