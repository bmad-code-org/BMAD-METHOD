---
title: 'How to Install BMad'
description: Install BMad's skills with the Skills CLI, set up the project runtime, and verify or update it.
---

Install BMad with `npx bmad-method` or directly through the Skills CLI, then run `bmad setup` inside your AI coding tool to initialize your project.

## Prerequisites

Before you install BMad, make sure you have:

- An AI coding tool that supports skills (such as Claude Code, Codex, or Cursor)
- [uv](https://docs.astral.sh/uv/) for project setup and BMad's bundled Python helper scripts
- Node.js (22+), npm, and Git (used by the installer, Skills CLI, and build workflows)

## Install the Skills

From your project directory, run the BMad installer to pick modules and coding tools in one step (it installs whole modules and always includes `core-tools`):

```bash
# Interactive picker
npx bmad-method

# Or headless for scripts and CI
npx bmad-method install -m method,creative -t claude-code,codex -y
```

Or install modules directly with the Skills CLI:

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'
```

The first Skills CLI command installs the shared core tools, including the `bmad` setup and help skill that every installation needs. The second installs the BMad Method agents and delivery workflows. Passing `--skill '*'` selects everything in each bundle, and the Skills CLI still asks which AI coding tool you want to install to.

You can add official optional modules from the BMad ecosystem at any time (every skills module requires `core-tools`; `method` is only needed for software delivery):

| Module | What it adds | Install command |
| --- | --- | --- |
| [Toolsmith](../toolsmith/toolsmith.md) | Building, evaluating, and packaging your own BMad skills, agents, and modules with Smithy | `npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith --skill '*'` |
| [Founder](../founder/founder.md) | Startup discovery, modeling, and fundraising with Nadia | `npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'` |
| [Creative](../creative/creative.md) | Voice-grounded writing, talks, decks, and storytelling with Clio | `npx skills add bmad-code-org/BMAD-METHOD/skills/creative --skill '*'` |
| [Test Architect (TEA)](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/) | Risk-based test strategy, automation, test review, traceability, and release gates with Murat | `npx skills add bmad-code-org/bmad-method-test-architecture-enterprise --skill '*'` |
| [BMad Loop](https://github.com/bmad-code-org/bmad-loop) | Deterministic CLI/TUI orchestrator for unattended epic builds, reviews, and commits | `uv tool install "bmad-loop[tui] @ git+https://github.com/bmad-code-org/bmad-loop.git"` |
| [Game Dev Studio (GDS)](https://game-dev-studio-docs.bmad-method.org/) | Game design documents and game-aware planning for Unity, Unreal, Godot, and custom engines *(currently v6.12 — see its docs)* | See [GDS docs](https://game-dev-studio-docs.bmad-method.org/) |

If you prefer to pick individual skills instead of installing full bundles, run `npx skills add bmad-code-org/BMAD-METHOD` interactively and choose your coding tool and skills (keeping `bmad` selected for setup and help). Keep project and global installation scopes consistent across your bundles. See [Add Modules](../customize/add-modules.md) for setup details and building your own team or community modules with Toolsmith.

## Security Scan Warnings

During install, the Skills CLI shows a Security Risk Assessments table from three scanners: Gen Agent Trust Hub, Socket, and Snyk. Some BMad skills get a Med Risk or High Risk rating. The scanners flag behavior the skills use on purpose:

- Skills run Python scripts from the project's `_bmad/scripts/` folder with `uv run` to load configuration and customizations.
- Customization files under `_bmad/custom/` can add activation steps that the skill runs.
- Some skills read text written by other people, such as tickets, issues, and pull request diffs, which scanners treat as a prompt injection risk.
- Some skills tell you to install a missing skill with `npx skills add`.

Skills run with your coding tool's permissions, so add only customizations you trust. The full report for each skill is on [skills.sh](https://skills.sh/bmad-code-org/BMAD-METHOD).

## Set Up and Verify

Open your AI coding tool in the project folder and ask the `bmad` skill to run setup:

```text
/bmad setup
```

Setup installs BMad's runtime configuration and helper scripts under `_bmad/`. To verify your installed bundles and versions, run `/bmad status` in chat. Planning documents and tickets are stored in `_bmad-output/`, organized inside your active initiative folder once you create one.

Setup also asks whether this workspace is a single repo or one of several. For a multi-repo (polyrepo) workspace, it recommends pointing `core.output_folder` at a folder every repo can reach, such as `../_bmad-output`, and offers to set it for you. Once it finishes, run `bmad-project-context` to set up or optimize this repository's `AGENTS.md`.

From there, invoke `bmad-build` with a change you want to make, or ask `bmad` where to start. For work spanning multiple repositories, run setup at the shared workspace root so skills can reach both the output folder and the code repositories.

:::tip[Working on multiple epics in parallel?]
Builds expect a clean Git working tree on a branch that matches the epic, so teams running parallel epics often work in separate branches or Git worktrees (running `bmad setup` in each fresh worktree). See [Build and Verify](../build/build-and-verify.md) and [Plan Inside an Organization](../plan/plan-inside-an-organization.md#several-epics-at-once) for team workflow guidance.
:::

## Update an Installation

Open your coding tool and ask the `bmad` skill to run `/bmad setup` again, or run `npx bmad-method update` in your terminal. `/bmad setup` checks each installed module's version and runs `npx skills update` for you when a newer version is available; `npx bmad-method update` re-adds each installed module whole while keeping updates scoped to the coding tools already holding BMad (`npx bmad-method status` checks installed modules and missing dependencies). Then `/bmad setup` asks any new configuration questions, moves your `_bmad/custom/` files if a skill was renamed, offers to remove retired skills, and checks whether a project migration applies.

If you update manually with `npx bmad-method update` or `npx skills update`, run `/bmad setup` in chat afterward so the project's `_bmad/` runtime stays in sync. If `/bmad status` reports that a module's source moved, run `npx skills update` once and then `/bmad setup`. Restart your coding tool if its skill list needs refreshing.

:::caution[Upgrading from BMad v6?]
Back up `_bmad/` and your BMad output folder (`_bmad-output/`, or commit both in Git) **before** upgrading. To stay on or update an existing v6.12 install without upgrading, run `npx bmad-method@6 install`. Once you install the v7 skills and run `/bmad setup`, the `bmad` agent automatically detects legacy v6 leftovers, stale configuration, retired skills, and v6→v7 module migrations — showing you the full plan and asking for approval before removing old traces or migrating your planning artifacts into the v7 ticket tree. Documentation for the legacy v6 line stays on the [V6.12 branch](https://github.com/bmad-code-org/BMAD-METHOD/tree/V6.12).
:::

Skills install into your coding tool's project folder by default, or into a per-user folder with `-g`; [Where Skills Live](../reference/skills-and-agents.md#where-skills-live) lists the paths. Because setup writes `_bmad/` inside the current project, run `/bmad setup` in every project that uses BMad.

### Track Latest Updates with `#dev`

The default commands above install from `main` (the latest tagged release). To stay up to date with the latest fixes, improvements, and newly added modules between releases, append `#dev` to the module path to install from the `dev` branch instead:

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools#dev --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/method#dev --skill '*'

# Optional modules on #dev
npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith#dev --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/founder#dev --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/creative#dev --skill '*'
```

The same `#dev` suffix works when picking single skills (`npx skills add bmad-code-org/BMAD-METHOD#dev`).

:::caution[Updating `#dev` Installs]
Because `/bmad setup` checks released versions on `main`, it will not pull newer commits on `dev` automatically. To get the latest `#dev` updates, run `npx skills update` directly in your terminal, then run `/bmad setup` in chat to refresh `_bmad/` and clean up renamed or removed skills.
:::

### Pin a Release

To stay on a specific release tag, install from the repository at that tag (`npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools#<tag> --skill '*'` or `npx skills add bmad-code-org/BMAD-METHOD#<tag>`), select the same skills as before, and run `/bmad setup`. Running `npx skills update` keeps a pinned install on its tag. When a newer release comes out, `/bmad status` reports `pinned` and prints the command to upgrade, as described in [Keep a Module Updated](../customize/add-modules.md#keep-a-module-updated).

## What You Get

Your coding tool discovers the installed skills immediately. The project's `_bmad/` folder holds shared configuration and supporting scripts, while team and personal customizations live under `_bmad/custom/` and survive updates.
