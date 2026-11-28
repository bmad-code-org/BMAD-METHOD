---
title: 'Add Modules'
description: Discover, add, update, and remove BMad modules through the BMad Agent or the Skills CLI, and learn where to build your own.
sidebar:
  order: 3
---

A module is a set of related skills packaged with metadata so the BMad Agent (`bmad`) can configure, update, recommend, and remove them. Most projects start with two base modules: **Core Tools** (`core-tools`, providing `bmad`, `bmad-facilitate`, `bmad-customize`, `bmad-party-mode`, `bmad-review`, and companion tools) and **BMad Method** (`method`, providing the software delivery agents and build workflows). You can add or remove modules at any time through the BMad Agent or directly with the Skills CLI.

## Official Modules

| Module | What it adds | Install command or source |
| --- | --- | --- |
| **Core Tools** (`core-tools`) | Base `bmad` helper, document facilitation, customization, multi-agent discussions, reviews, brainstorming, and research | `npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'` |
| **BMad Method** (`method`) | Software delivery agents (Mary, John, Sally, Winston, Sofia, Amelia) plus build, autonomous loop, code review, QA, and retrospective skills | `npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'` |
| **[Founder](../founder/founder.md)** (`founder`) | Nadia, the Founder Advisor: seventeen business documents from startup diagnostic to board pack, financial modeling scripts, customer evidence, investor tracking, and pitch rooms in one company record folder | `npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'` |
| **[Creative](../creative/creative.md)** (`creative`) | Clio, the Creative Director: voice-grounded talks, essays, scripts, stories, characters, worlds, presentations, and studio rooms in one creative record folder | `npx skills add bmad-code-org/BMAD-METHOD/skills/creative --skill '*'` |
| **[Toolsmith](../toolsmith/toolsmith.md)** (`toolsmith`) | Smithy, the Toolsmith (`bmad-toolsmith`) and `bmad-eval` for authoring, validating, evaluating, optimizing, and packaging BMad or standalone skills, agents, and modules | `npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith --skill '*'` |
| **Test Architect (TEA)** (`tea`) | Test strategy, automation, test review, traceability, and release-gate decisions through Murat and eight testing workflows | `npx skills add bmad-code-org/bmad-method-test-architecture-enterprise/skills --skill '*'` |
| **BMAD Loop** (`bmad-loop`) | *Experimental.* Unattended autonomous implementation orchestrator that picks the next v7 ticket, runs fresh agent sessions, verifies checks, and commits | [bmad-loop](https://github.com/bmad-code-org/bmad-loop) |

Creative replaces the older Creative Intelligence Suite (`cis`), and `bmad setup` offers to remove any retired CIS skills still installed. Each external repository's README notes which BMad version it supports. TEA's `bmad-tea-automate` provides deeper test coverage than the built-in `bmad-qa-generate-e2e-tests`; see [Test Completed Work](../build/test-completed-work.md) to choose between them.

## Discover and Add a Module

The easiest way to browse and add modules is to ask the BMad Agent in chat (for example, *"What other BMad modules are available?"* or *"Add the Founder module"*). The BMad Agent compares your installed modules against the official catalog, flags mixed project and global installations if they occur, shows the module's author pre-install message and scope-matched install command for confirmation, and runs `bmad setup <code>` automatically once installed.

You can also install a module directly from your project folder with the Skills CLI:

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'
```

Or install an external module such as Test Architect (TEA):

```bash
npx skills add bmad-code-org/bmad-method-test-architecture-enterprise/skills --skill '*'
```

Choose your coding tool and keep the project or global installation scope consistent with your existing BMad skills. Passing `--skill '*'` ensures the module's metadata record is installed alongside every skill in the module.

Next, open your coding tool's chat and ask the BMad Agent to run `bmad setup <code>` (for example, `bmad setup founder` or `bmad setup tea`). Setup asks the module's configuration questions, installs any helper scripts under `_bmad/<code>/`, and offers any migrations the module ships. Ask for `bmad status` afterward to confirm the installed module and version.

Any repository following the BMad module layout installs the same way, including local folders or pinned tags such as `owner/repo#v1.2.0`.

## Remove a Module

Ask the BMad Agent to remove any installed module (for example, *"Remove the Toolsmith module"*). Removal always runs a dry-run preview first and waits for your explicit confirmation before deleting anything.

The preview lists every affected skill folder across your project and active global roots, the `_bmad/<code>/` runtime folder, any skills CLI lock entries to prune, and warnings if another installed module depends on it or if removing `core-tools` would remove the BMad Agent itself.

:::caution[Global Installs Affect Every Project]
If a module is installed globally, removing it deletes those global skill folders for every project on your machine. The preview calls out global paths before you confirm.
:::

- **Customizations stay intact:** Files under `_bmad/custom/` are never deleted during module removal, so your team and personal overrides survive if you reinstall later.
- **Plugin-managed modules:** Modules shipped inside a marketplace plugin cannot be deleted by the BMad Agent; remove or disable the plugin through its marketplace instead.

## Keep a Module Updated

When you talk to the BMad Agent, it runs a fast startup check (cached for 24 hours) for missing or stale `_bmad/` scripts and newer module releases. When an update is available, it shows the version jump with a changelog link and offers to update. If you decline an update, the BMad Agent records that version as dismissed so it stays quiet until a strictly newer release ships.

You can also check live at any time with `bmad status`, or run `bmad setup` to update and keep scripts and configuration in sync. When a module was installed from a pinned tag and a newer release exists, both startup notices and `bmad status` report it as `pinned` (because `npx skills update` stays on that tag) and give the exact `npx skills add owner/repo#<tag> --skill '*'` command to move to the new release.

## Create Your Own Module

Ask Smithy (`bmad-toolsmith`) to scaffold a module, add skills or agents to it, and validate the layout before publishing. See [Modules](../toolsmith/modules.md) for the authoring walkthrough and [Module Files](../reference/module-files.md) for the exact manifest and folder specification.
