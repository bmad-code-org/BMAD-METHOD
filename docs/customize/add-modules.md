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
| **Core Tools** (`core-tools`) | Base `bmad` Chief of Staff agent, adaptive facilitation engine, customization, multi-agent discussions, reviews, brainstorming, and research | `npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'` |
| **BMad Method** (`method`) | Software delivery agents (Mary, John, Sally, Winston, Sofia, Amelia) plus build, autonomous loop, code review, QA, and retrospective skills | `npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'` |
| **[Toolsmith](../toolsmith/toolsmith.md)** (`toolsmith`) | Smithy, the Toolsmith (`bmad-toolsmith`) and `bmad-eval` for authoring, validating, evaluating, optimizing, and packaging BMad or standalone skills, agents, and modules | `npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith --skill '*'` |
| **[Founder](../founder/founder.md)** (`founder`) | Nadia, the Founder Advisor: business coaching from startup diagnostic to board pack, financial modeling scripts, customer evidence, investor tracking, and pitch rooms in one company record folder | `npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'` |
| **[Creative](../creative/creative.md)** (`creative`) | Clio, the Creative Director: voice-grounded talks, essays, scripts, stories, characters, worlds, presentations, and studio rooms in one creative record folder | `npx skills add bmad-code-org/BMAD-METHOD/skills/creative --skill '*'` |
| **[Test Architect (TEA)](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/)** (`tea`) | Murat's risk-based test strategy, automation, test review, traceability, and release-gate decisions | `npx skills add bmad-code-org/bmad-method-test-architecture-enterprise --skill '*'` |
| **[BMad Loop](https://github.com/bmad-code-org/bmad-loop)** | Deterministic CLI/TUI orchestrator for unattended epic builds, reviews, verification, and commits | `uv tool install "bmad-loop[tui] @ git+https://github.com/bmad-code-org/bmad-loop.git"` |
| **[Game Dev Studio (GDS)](https://game-dev-studio-docs.bmad-method.org/)** (`gds`) | Game design documents and game-aware planning for Unity, Unreal, Godot, Roblox, and custom engines *(currently v6.12 — see its docs)* | [Game Dev Studio docs](https://game-dev-studio-docs.bmad-method.org/) |

Creative replaces the older Creative Intelligence Suite (`cis`), and Toolsmith replaces BMad Builder (`bmb`); `bmad setup` offers to remove any retired skills still installed. TEA's `bmad-tea-automate` provides deeper test coverage than the built-in `bmad-qa-generate-e2e-tests`; see [Test Completed Work](../build/test-completed-work.md) to choose between them.

## Discover and Add a Module

The easiest way to browse and add modules is to ask the BMad Agent in chat (for example, *"What other BMad modules are available?"* or *"Add the Founder module"*). The BMad Agent compares your installed modules against the official catalog, flags mixed project and global installations if they occur, shows the module's author pre-install message and scope-matched install command for confirmation, and runs `bmad setup <code>` automatically once installed.

You can also install any skills module directly from your project folder with the Skills CLI. For example, to add Founder or Test Architect (TEA):

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'
npx skills add bmad-code-org/bmad-method-test-architecture-enterprise --skill '*'
```

Choose your coding tool and keep the project or global installation scope consistent with your existing BMad skills. Passing `--skill '*'` ensures the module's metadata record is installed alongside every skill in the module.

Next, open your coding tool's chat and ask the BMad Agent to run `bmad setup <code>` (for example, `bmad setup founder` or `bmad setup tea`). Setup asks the module's configuration questions, installs any helper scripts under `_bmad/<code>/`, and offers any migrations the module ships. Ask for `bmad status` afterward to confirm the installed module and version.

Any repository following the BMad module layout installs the same way, including local folders, pinned tags (`owner/repo#v1.2.0`), or the latest development branch (`bmad-code-org/BMAD-METHOD/skills/<module>#dev`).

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

You can also check live at any time with `bmad status`, or run `bmad setup` to update and keep scripts and configuration in sync. To track the latest fixes and new modules between tagged releases on `BMAD-METHOD`, append `#dev` to the module path (for example, `npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools#dev --skill '*'`). When a module was installed from a pinned tag and a newer release exists, both startup notices and `bmad status` report it as `pinned` (because `npx skills update` stays on that tag) and give the exact `npx skills add owner/repo#<tag> --skill '*'` command to move to the new release.

:::caution[Updating `#dev` Installs]
Because `bmad setup` compares against released versions on `main`, it will not pull newer commits on `dev` automatically. Update `#dev` installs by running `npx skills update` directly in your terminal, then run `bmad setup` to refresh `_bmad/` and clean up renamed or removed skills.
:::

## Create Your Own Module

**Toolsmith** powers the growing organizational and community modules ecosystem. Ask Smithy (`bmad-toolsmith`) to scaffold a module, add skills or agents to it, validate the layout, and evaluate quality before sharing it from any Git repository using the exact same `npx skills add` workflow. See [Modules](../toolsmith/modules.md) for the authoring walkthrough and [Module Files](../reference/module-files.md) for the exact manifest and folder specification.
