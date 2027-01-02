---
title: 'Customize BMad'
description: Change how BMad agents, workflows, and documents behave using bmad-customize, without editing installed files.
sidebar:
  order: 1
---

You can tailor BMad so agents follow your organization's rules, workflows match your review depth, documents include your required sections, and multi-agent rooms use your own personas. Customizations live under `_bmad/custom/` beside BMad's defaults, so updates never overwrite your changes and you never edit installed skill files.

## Start with the BMad Agent or `bmad-customize`

Describe what you want changed in your language inside your AI coding tool's chat. You can invoke `bmad-customize` directly, or ask the BMad Agent (`bmad`), which knows how to route your request to `bmad-customize` and apply it for you. It inspects your installed skills, chooses the right override file or document template, shows you the proposed change before writing, and verifies that the merged configuration includes your edit.

```text
Hey BMad, customize the dev agent to always check our API compatibility rules when modifying endpoints, and default to high review effort.
```

```text
/bmad-customize Add a Security Sign-off section to every PRD for the whole team.
```

Other everyday requests work the same way:

- "Hey BMad, tell Amelia to always check our internal component library before writing new UI primitives."
- "Hey BMad, make Mary always include a one-line risk summary when she creates a brief, just for me."
- "Hey BMad, set my personal writing voice guide at `.local/my-voice.md` for facilitated documents, just for me."
- "For all BMad workflows on this team, always read `docs/api-standards.md` as a persistent fact and append a one-line outcome summary to `docs/run-log.md` when done" — `bmad-customize` writes a `[[rules]]` entry in `_bmad/custom/rules.toml` and verifies it with `resolve_customization.py --check` (personal cross-skill rules, such as "just for me across all agents," go to `_bmad/custom/rules.user.toml`).

`bmad-customize` handles agent behavior, workflow settings, and document templates end to end. You do not need to know which underlying skill or file owns a setting before asking.

:::note[Prerequisites]
You need BMad installed and set up in your project (see [Install BMad](../start/install-bmad.md)) plus [`uv`](https://docs.astral.sh/uv/) on your PATH so BMad can run its configuration scripts.
:::

## What You Can Customize

Every customization falls into one of these areas:

| What you want to change | How to do it | Examples |
| --- | --- | --- |
| **An agent's behavior** | Tell `bmad-customize` what to change on that agent | Change role focus, communication style, principles, standing facts, startup hooks, or custom menu shortcuts |
| **A workflow's settings** | Name the skill and the default you want to change | Set [Amelia's build review](../build/build-a-change.md) to `medium`, set [standalone code review](../build/review-a-change.md#customize-future-reviews) to `high` with a handoff, or add an `on_complete` step |
| **Cross-skill rules** | Ask `bmad-customize` to write a `[[rules]]` entry in `_bmad/custom/rules.toml` (or `.user.toml`) | Apply shared `persistent_facts` or `on_complete` instructions across every skill matching `bmad-*` |
| **Central and module settings** | Ask `bmad-customize` for `_bmad/custom/config.toml` (or `config.user.toml`) overrides, or run `bmad setup` initially | Override `core.output_folder`, external sources/destinations, or `[modules.<code>]` module settings without touching `_bmad/config.toml` |
| **A document's structure or look** | Tell `bmad-customize` what a document should ask for, contain, or render | Add a required PRD section, change default facilitation mode, or set HTML view preferences |
| **Custom party casts** | Ask `bmad-party-mode` or `bmad-customize` for custom discussion casts | Save custom personas or focus groups in `bmad-party-mode` |

## Team Scope vs. Personal Scope

Try “Remember German for my conversations and keep our team documents in English.” BMad shows who inherits the document setting before you confirm. To reset just your chat preference, ask BMad to follow your tool’s language again. See [language settings](../reference/configuration.md#conversation-and-document-languages).

Every customization can apply to the whole team or to you alone:

- Team overrides live in committed files such as `_bmad/custom/<skill>.toml` and `_bmad/custom/facilitate-templates/`, so anyone who pulls the repository inherits them automatically.
- Personal overrides live in gitignored files such as `_bmad/custom/<skill>.user.toml` and `_bmad/custom/config.user.toml`, layering on top of team defaults for preferences only you want, such as tone, extra template libraries, or a personal voice guide.

When `bmad-customize` writes an override, tell it whether the rule is for your team or just for you. To undo a customization, ask `bmad-customize` to remove it or delete the file from `_bmad/custom/`.

## Customizing Agents

Each named agent in [Meet the Agents](../agents/agents.md) has a fixed name and domain so prompts like "talk to Mary" or "ask Winston" stay predictable. Everything else about how the agent works is customizable through `bmad-customize`:

- Adjust the agent's role focus, communication style, principles, or icon.
- Give the agent persistent standing context, such as facts or file paths (for example, a compliance handbook or glossary) that load on every session.
- Add startup hooks to run extra steps before or after the agent greets you.
- Add custom menu shortcuts that launch one of your own skills or run a saved prompt (for example, adding a `COMPLIANCE` shortcut to John or replacing one of Sofia's shortcuts).

Changes to an agent apply whenever that agent is active. Changes to a single workflow (such as switching review depth in `bmad-code-review`) apply only to that workflow. If you are not sure where a rule belongs, ask `bmad-customize`; it explains the tradeoff and recommends the cleaner fit.

### Change or hide chat icons

The first icon identifies the speaker. The second identifies the activity. For example, 👩🏾‍🔬💡 means Mary is leading Brainstorming. A standalone workflow shows only its own icon. When a different workflow takes the conversation, its icon replaces the previous one until control returns.

Ask for “no icons this session” or use `bmad-customize` to set `agent.icon` for a speaker or `workflow.icon` for a workflow. Use a short text label if your screen reader or terminal struggles with emoji. An empty string hides that icon. Remove the override to inherit the default again.

For example, to identify Facilitate by name for yourself, put this in `_bmad/custom/bmad-facilitate.user.toml`:

```toml
[workflow]
icon = "[Facilitate]"
```

Use `bmad-facilitate.toml` in the same folder to share the setting with your team. For individual [Party Mode](./run-multi-agent-discussions.md) guests, set the member’s `icon` by code.

## Customizing Documents and Facilitated Workflows

Every structured document across BMad Method (Mary, John, Sally, and Winston), [Founder](../founder/founder.md) (Nadia), and [Creative](../creative/creative.md) (Clio) runs through one shared facilitation skill (`bmad-facilitate`) and a markdown template per document type.

- To change one document type (for example, adding a Support Readiness section to every PRD), tell `bmad-customize` what the document needs. It writes a small template extension in `_bmad/custom/facilitate-templates/` so future updates to the shipped template still reach you. See [Customize Facilitation for Your Team](./customize-a-document-for-your-team.md).
- To change settings across every facilitated document (such as default review standards, external handoffs, visuals or a personal voice guide), ask `bmad-customize` to update `bmad-facilitate`. For [Markdown only](../reference/configuration.md#markdown-only), ask to disable offers and automatic views across participating skills.
- To configure a project-wide brand or design system for HTML outputs, run `bmad setup` to set the core tools design system path.

## Customizing Multi-Agent Casts

Multi-agent features (`bmad-party-mode`, `bmad-forge-idea`, and `bmad-advanced-elicitation`, as well as team discussions that `bmad-retrospective` launches through `bmad-party-mode`) draw their default cast from the agents installed by your modules.

To build custom personas, themed casts, or reusable focus groups, ask `bmad-party-mode` to create or edit a party, or run `/bmad-customize bmad-party-mode` to manage custom members, saved groups, default party, and memory settings. See [Run Multi-Agent Discussions](./run-multi-agent-discussions.md) for examples.

## Shared Project Configuration

Shared project settings, such as the output folder and module setup answers, are initialized by `bmad setup` (writing team defaults to `_bmad/config.toml` and personal choices to `_bmad/custom/config.user.toml`). To switch [active work](../reference/configuration.md#active-work), ask the BMad Agent. To override central or module settings afterward — including team overrides in `_bmad/custom/config.toml`, personal overrides in `_bmad/custom/config.user.toml`, or defaults declared in `[bmod.config_defaults]` — ask `bmad-customize` or `bmad`, without editing `_bmad/config.toml` manually.

## How Configuration Layers Work

If you want to understand how team overrides, personal overrides, and defaults layer and merge under `_bmad/custom/`, see [Configuration and Customization Reference](../reference/configuration.md). For team rollout patterns, see [Adopt BMad Across a Team](./adopt-bmad-across-a-team.md).

## Test Before Changing an Override

Ask `bmad-eval` to compare your effective settings with a team default or one proposed edit. Inspection can explain masking and repeated instructions without a model run. For a behavioral comparison include a case that must improve and a nearby case that must stay unchanged. Review the [paired results](../toolsmith/bmad-eval.md#test-a-customization) before asking `bmad-customize` to apply anything.
