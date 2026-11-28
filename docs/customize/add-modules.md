---
title: 'Add Modules'
description: Add a module with the Skills CLI and bmad setup, keep it updated, and find out where to build your own.
sidebar:
  order: 3
---

A module is a set of related skills packaged with metadata so the `bmad` skill can configure, update, and recommend them. Most projects start with two base modules: **Core Tools** (`core-tools`, providing `bmad`, `bmad-facilitate`, `bmad-customize`, `bmad-party-mode`, `bmad-review`, and companion tools) and **BMad Method** (`method`, providing the software delivery agents and build workflows). You can add extra modules at any time with the Skills CLI and `bmad setup`, with no separate installer or build step.

## Official Modules

| Module | What it adds | Install command or source |
| --- | --- | --- |
| **Core Tools** (`core-tools`) | Base `bmad` Chief of Staff agent, adaptive facilitation engine, customization, multi-agent discussions, reviews, brainstorming, and research | `npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'` |
| **BMad Method** (`method`) | Software delivery agents (Mary, John, Sally, Winston, Sofia, Amelia) plus build, autonomous loop, code review, QA, and retrospective skills | `npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'` |
| **[Toolsmith](../toolsmith/toolsmith.md)** (`toolsmith`) | Smithy, the Toolsmith (`bmad-toolsmith`) and `bmad-eval` for authoring, validating, evaluating, and packaging BMad skills, agents, and modules | `npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith --skill '*'` |
| **[Founder](../founder/founder.md)** (`founder`) | Nadia, the Founder Advisor: business coaching from startup diagnostic to board pack, financial modeling scripts, customer evidence, investor tracking, and pitch rooms in one company record folder | `npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'` |
| **[Creative](../creative/creative.md)** (`creative`) | Clio, the Creative Director: voice-grounded talks, essays, scripts, stories, characters, worlds, presentations, and studio rooms in one creative record folder | `npx skills add bmad-code-org/BMAD-METHOD/skills/creative --skill '*'` |
| **[Test Architect (TEA)](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/)** (`tea`) | Murat's risk-based test strategy, automation, test review, traceability, and release-gate decisions | `npx skills add bmad-code-org/bmad-method-test-architecture-enterprise --skill '*'` |
| **[BMad Loop](https://github.com/bmad-code-org/bmad-loop)** | Deterministic CLI/TUI orchestrator for unattended epic builds, reviews, verification, and commits | `uv tool install "bmad-loop[tui] @ git+https://github.com/bmad-code-org/bmad-loop.git"` |
| **[Game Dev Studio (GDS)](https://game-dev-studio-docs.bmad-method.org/)** (`gds`) | Game design documents and game-aware planning for Unity, Unreal, Godot, Roblox, and custom engines *(currently v6.12 — see its docs)* | [Game Dev Studio docs](https://game-dev-studio-docs.bmad-method.org/) |

Creative replaces the older Creative Intelligence Suite (`cis`), and Toolsmith replaces BMad Builder (`bmb`); `bmad setup` offers to remove any retired skills still installed. TEA's `bmad-tea-automate` provides deeper test coverage than the built-in `bmad-qa-generate-e2e-tests`; see [Test Completed Work](../build/test-completed-work.md) to choose between them.

## Add a Module

From your project folder, install any skills module with the Skills CLI. For example, to add Founder or Test Architect (TEA):

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'
npx skills add bmad-code-org/bmad-method-test-architecture-enterprise --skill '*'
```

Choose your coding tool and keep the project or global installation scope consistent with your existing BMad skills. Passing `--skill '*'` ensures the module's metadata record is installed alongside every skill in the module.

Next, open your coding tool's chat and ask the `bmad` agent to run `bmad setup <code>` (for example, `bmad setup founder` or `bmad setup tea`). Setup asks the module's configuration questions, installs any helper scripts under `_bmad/<code>/`, and offers any migrations the module ships. Ask for `bmad status` afterward to confirm the installed module and version.

Any repository following the BMad module layout installs the same way, including local folders, pinned tags (`owner/repo#v1.2.0`), or the latest development branch (`bmad-code-org/BMAD-METHOD/skills/<module>#dev`).

## Keep a Module Updated

`bmad setup` checks each installed module's version against its source and offers to run `npx skills update` when a newer version is available. If you update skills yourself, run `bmad setup` afterward so scripts and configuration stay in sync.

To track the latest fixes and new modules between tagged releases on `BMAD-METHOD`, append `#dev` to the module path (for example, `npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools#dev --skill '*'`). When a module was installed from a pinned tag and a newer release exists, `bmad status` reports it as `pinned` (because `npx skills update` stays on that tag) and gives the exact `npx skills add owner/repo#<tag> --skill '*'` command to move to the new release.

:::caution[Updating `#dev` Installs]
Because `bmad setup` compares against released versions on `main`, it will not pull newer commits on `dev` automatically. Update `#dev` installs by running `npx skills update` directly in your terminal, then run `bmad setup` to refresh `_bmad/` and clean up renamed or removed skills.
:::

## Create Your Own Module

**Toolsmith** powers the growing organizational and community modules ecosystem. Ask Smithy (`bmad-toolsmith`) to scaffold a module, add skills or agents to it, validate the layout, and evaluate quality before sharing it from any Git repository using the exact same `npx skills add` workflow. See [Modules](../toolsmith/modules.md) for the authoring walkthrough and [Module Files](../reference/module-files.md) for the exact manifest and folder specification.
