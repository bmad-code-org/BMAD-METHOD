---
title: 'Add Modules'
description: Discover, add, update, and remove BMad modules through the BMad Agent or project installer, and learn where to build your own.
sidebar:
  order: 3
---

A module is a set of related skills packaged with metadata so the BMad Agent (`bmad`) can configure, update, recommend, and remove them. Most projects start with two base modules: **Core Tools** (`core-tools`, providing `bmad`, `bmad-facilitate`, `bmad-customize`, `bmad-party-mode`, `bmad-review`, and companion tools) and **BMad Method** (`method`, providing the software delivery agents and build workflows). You can add or remove modules at any time through the BMad Agent or with the project installer.

## Official Modules

| Module | What it adds | Install command or source |
| --- | --- | --- |
| **Core Tools** (`core-tools`) | Base `bmad` Chief of Staff agent, adaptive facilitation engine, customization, multi-agent discussions, reviews, brainstorming, and research | `npx bmad-method install -m core-tools` |
| **BMad Method** (`method`) | Software delivery agents (Mary, John, Sally, Winston, Sofia, Amelia) plus build, autonomous loop, code review, QA, and retrospective skills | `npx bmad-method install -m method` |
| **[BMad Toolsmith](../toolsmith/toolsmith.md)** (`toolsmith`) | Build skills and agents with Smithy, test conversations with BMad Eval and compare changes with BMad Optimize. | `npx bmad-method install -m toolsmith` |
| **[Founder](../founder/founder.md)** (`founder`) | Nadia, the Founder Advisor: business coaching from startup diagnostic to board pack, financial modeling scripts, customer evidence, investor tracking, and pitch rooms in one company record folder | `npx bmad-method install -m founder` |
| **[Creative](../creative/creative.md)** (`creative`) | Clio, the Creative Director: voice-grounded talks, essays, scripts, stories, characters, worlds, presentations, and studio rooms in one creative record folder | `npx bmad-method install -m creative` |
| **[Test Architect (TEA)](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/)** (`tea`) | Murat's risk-based test strategy, automation, test review, traceability, and release-gate decisions | `npx bmad-method install -m tea` |
| **[BMad Loop](https://github.com/bmad-code-org/bmad-loop)** | Deterministic CLI/TUI orchestrator for unattended epic builds, reviews, verification, and commits | `npx bmad-method install -m bmad-loop` |
| **[Game Dev Studio (GDS)](https://game-dev-studio-docs.bmad-method.org/)** (`gds`) | Game design documents and game-aware planning for Unity, Unreal, Godot, Roblox, and custom engines *(currently v6.12 — v7 coming soon)* | [Game Dev Studio docs](https://game-dev-studio-docs.bmad-method.org/) |

Creative replaces the older Creative Intelligence Suite (`cis`), and Toolsmith replaces BMad Builder (`bmb`); `bmad setup` offers to remove any retired skills still installed. TEA's `bmad-tea-automate` provides deeper test architecture and reusable fixture libraries beyond what `bmad-agent-dev` builds by default; see [Test Completed Work](../build/test-completed-work.md) to choose between them.

## Discover and Add a Module

The easiest way to browse and add modules is to ask the BMad Agent in chat (for example, *"What other BMad modules are available?"* or *"Add the Founder module"*). The BMad Agent compares your installed modules against the official catalog, flags mixed project and global installations if they occur, shows the module's author pre-install message and scope-matched install command for confirmation, and runs `bmad setup <code>` automatically once installed.

You can also install any skills module from your project terminal with the BMad installer. For example, to add Founder or Test Architect (TEA):

```bash
npx bmad-method install -m founder
npx bmad-method install -m tea
```

Choose your coding tool. The installer includes each module’s record. For existing global or partial installs, [keep the same scope](../start/install-bmad.md#advanced-installations).

Next, open your coding tool's chat and ask the BMad Agent to run `bmad setup <code>` (for example, `bmad setup founder` or `bmad setup tea`). Setup asks the module's configuration questions, installs any helper scripts under `_bmad/<code>/`, and offers any migrations the module ships. Ask for `bmad status` afterward to confirm the installed module and version.

Any repository following the BMad module layout installs the same way, including local folders, pinned tags (`owner/repo#v1.2.0`), or a specific branch (`owner/repo#<branch>`).

## Remove a Module

Ask the BMad Agent to remove any installed module (for example, *"Remove the Toolsmith module"*). Removal always runs a dry-run preview first and waits for your explicit confirmation before deleting anything.

The preview lists every affected skill folder across your project and active global roots, the `_bmad/<code>/` runtime folder, any skills CLI lock entries to prune, and warnings if another installed module depends on it or if removing `core-tools` would remove the BMad Agent itself.

:::caution[Global Installs Affect Every Project]
If a module is installed globally, removing it deletes those global skill folders for every project on your machine. The preview calls out global paths before you confirm.
:::

- **Customizations stay intact:** Files under `_bmad/custom/` are never deleted during module removal, so your team and personal overrides survive if you reinstall later.
- **Plugin-managed modules:** Modules shipped inside a marketplace plugin cannot be deleted by the BMad Agent; remove or disable the plugin through its marketplace instead.

## Keep a Module Updated

Run `npx bmad-method status` to check versions and `npx bmad-method update` to refresh project modules. After success run `/bmad setup`. For a pinned module, review the exact version and command shown by `/bmad status` before moving the pin. See [Update an Installation](../start/install-bmad.md#update-an-installation).

## Create Your Own Module

**Toolsmith** powers the growing organizational and community modules ecosystem. Ask Smithy (`bmad-toolsmith`) to scaffold a module, add skills or agents to it, validate the layout, and evaluate quality before sharing it from any Git repository using the exact same `npx skills add` workflow. See [Modules](../toolsmith/modules.md) for the authoring walkthrough and [Module Files](../reference/module-files.md) for the exact manifest and folder specification.
