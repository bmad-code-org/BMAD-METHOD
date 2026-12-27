---
title: 'How to Install BMad'
description: Install BMad via the installer, Skills CLI, or native plugin marketplaces, set up the project runtime, and verify or update it.
---

Install BMad with `npx bmad-method`, the Skills CLI, or native plugin marketplaces, then run `bmad setup` inside your AI coding tool to initialize your project.

## Prerequisites

Before you install BMad, make sure you have:

- An AI coding tool that supports skills (such as Claude Code, Codex, or Cursor)
- [uv](https://docs.astral.sh/uv/) for project setup and BMad's bundled Python helper scripts
- Node.js (22+), npm, and Git (used by the installer, Skills CLI, and build workflows)

## Install the Skills

From your project directory, run the official BMad installer (**recommended**) to pick modules and coding tools in one step — it installs whole modules, always includes `core-tools`, resolves dependencies automatically, and guards legacy v6 projects:

```bash
# Interactive picker
npx bmad-method

# Or headless for scripts and CI
npx bmad-method install -m method,creative -t claude-code,codex -y
```

Prefer the Skills CLI directly? Use these pre-made whole-module commands so you do not have to pick individual skills one by one:

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'
```

The first Skills CLI command installs the shared core tools, including the `bmad` setup and help skill that every installation needs. The second installs the BMad Method agents and delivery workflows. Passing `--skill '*'` selects everything in each bundle, and the Skills CLI still asks which AI coding tool you want to install to.

You can add official optional modules from the BMad ecosystem at any time (every skills module requires `core-tools`; `method` is only needed for software delivery):

| Module | What it adds | Install command |
| --- | --- | --- |
| [BMad Toolsmith](../toolsmith/toolsmith.md) | Build skills and agents with Smithy, test them with BMad Eval and improve them with BMad Optimize | `npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith --skill '*'` |
| [Founder](../founder/founder.md) | Startup discovery, modeling, and fundraising with Nadia | `npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'` |
| [Creative](../creative/creative.md) | Voice-grounded writing, talks, decks, and storytelling with Clio | `npx skills add bmad-code-org/BMAD-METHOD/skills/creative --skill '*'` |
| [Test Architect (TEA)](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/) | Risk-based test strategy, automation, test review, traceability, and release gates with Murat | `npx skills add bmad-code-org/bmad-method-test-architecture-enterprise --skill '*'` |
| [BMad Loop](https://github.com/bmad-code-org/bmad-loop) | Deterministic CLI/TUI orchestrator for unattended epic builds, reviews, and commits | `uv tool install "bmad-loop[tui] @ git+https://github.com/bmad-code-org/bmad-loop.git"` |
| [Game Dev Studio (GDS)](https://game-dev-studio-docs.bmad-method.org/) | Game design documents and game-aware planning for Unity, Unreal, Godot, and custom engines *(currently v6.12 — v7 coming soon)* | See [GDS docs](https://game-dev-studio-docs.bmad-method.org/) |

If you prefer to pick individual skills instead of installing full bundles, run `npx skills add bmad-code-org/BMAD-METHOD` interactively and choose your coding tool and skills (keeping `bmad` selected for setup and help). Keep project and global installation scopes consistent across your bundles. See [Add Modules](../customize/add-modules.md) for setup details and building your own team or community modules with Toolsmith.

### Install via Native Plugin Marketplaces (Optional)

Don't want to use `npx` or prefer managing plugins inside your coding tool (no Node.js required)? Install `bmad-core-tools` first, then add any modular plugin you want (`bmad-method`, `bmad-toolsmith`, `bmad-founder`, `bmad-creative`, `bmad-tea`, or `bmad-loop`, which requires both `bmad-core-tools` and `bmad-method`).

<details>
<summary>Claude Code</summary>

In an active session:

```text
/plugin marketplace add bmad-code-org/bmad-plugins
/plugin install bmad-core-tools@bmad
/plugin install bmad-method@bmad
```

Or from your terminal:

```bash
claude plugin install bmad-core-tools --marketplace bmad-code-org/bmad-plugins
claude plugin install bmad-method --marketplace bmad-code-org/bmad-plugins
```

Claude Code prefixes plugin slash commands with the plugin name (for example, `/bmad-core-tools:bmad setup`), or simply ask Claude to run BMad setup. Optional add-ons: `bmad-toolsmith@bmad`, `bmad-founder@bmad`, `bmad-creative@bmad`, `bmad-tea@bmad`, `bmad-loop@bmad`.

</details>

<details>
<summary>OpenAI Codex</summary>

```bash
codex plugin marketplace add bmad-code-org/bmad-plugins
```

Then run `/plugins` in Codex CLI or open the plugin browser in the Codex App to install `bmad-core-tools` and any add-on plugins (`bmad-method`, `bmad-toolsmith`, `bmad-founder`, `bmad-creative`, `bmad-tea`, `bmad-loop`). Start a new session after installing.

</details>

<details>
<summary>GitHub Copilot CLI</summary>

```bash
copilot plugin marketplace add bmad-code-org/bmad-plugins
copilot plugin install bmad-core-tools@bmad
copilot plugin install bmad-method@bmad
```

Optional add-ons: `bmad-toolsmith@bmad`, `bmad-founder@bmad`, `bmad-creative@bmad`, `bmad-tea@bmad`, `bmad-loop@bmad`.

</details>

<details>
<summary>Qwen Code</summary>

```bash
qwen extensions install bmad-code-org/bmad-plugins:bmad-core-tools
qwen extensions install bmad-code-org/bmad-plugins:bmad-method
```

Or run `qwen extensions install bmad-code-org/bmad-plugins` to pick plugins interactively.

</details>

<details>
<summary>Cursor</summary>

Register `.cursor-plugin/marketplace.json` from `bmad-code-org/bmad-plugins` in Cursor (**Settings → Plugins / Marketplaces** or workspace plugin config) to pick from the 7 modular plugins (`bmad-core-tools` first, then any add-ons), or load a cloned plugin folder directly (such as `plugins/core-tools/` and `plugins/method/`, or the self-contained `plugins/bmad/` bundle).

</details>

<details>
<summary>Antigravity</summary>

Clone the plugin repository locally and install either the self-contained `plugins/bmad` bundle (`core-tools` + `method` + `toolsmith`) or individual plugin folders under `plugins/`:

```bash
git clone --depth 1 https://github.com/bmad-code-org/bmad-plugins.git
agy plugin install ./bmad-plugins/plugins/bmad
```

</details>

## Security Scan Warnings

During install, the Skills CLI shows a Security Risk Assessments table from three scanners: Gen Agent Trust Hub, Socket, and Snyk. Some BMad skills get a Med Risk or High Risk rating. The scanners flag behavior the skills use on purpose:

- Skills run Python scripts from the project's `_bmad/scripts/` folder with `uv run` to load configuration and customizations.
- Customization files under `_bmad/custom/` can add activation steps that the skill runs.
- Some skills read text written by other people, such as tickets, issues, and pull request diffs, which scanners treat as a prompt injection risk.
- Some skills tell you to install a missing skill with `npx skills add`.

Skills run with your coding tool's permissions, so add only customizations you trust. The full report for each skill is on [skills.sh](https://skills.sh/bmad-code-org/BMAD-METHOD).

## Set Up and Verify

You can start in your own language. With no language signal, first setup gives a short multilingual welcome and continues. If your tool suggests a language, BMad may confirm it before the introduction. Switch languages at any point and ask for the introduction again. You can skip saving preferences.

Open your AI coding tool in the project folder and ask the `bmad` skill to run setup:

```text
/bmad setup
```

Setup installs BMad's runtime configuration and helper scripts under `_bmad/`. First it shows one summary to confirm each module's settings with proposed defaults (such as a design system path). Reply with changes or accept it. After a first setup, it offers a short tour. To verify your installed bundles and versions, run `/bmad status` in chat. Planning documents and tickets are stored in `_bmad-output/`, organized inside your active initiative folder once you create one.

With BMad Method installed, the summary includes whether this workspace is a single repo (`monorepo`) or one of several (`polyrepo`). For several, it recommends keeping `_bmad/` and the output folder in a common parent folder, or linking scattered repos to one workspace with `git config bmad.workspace <path>`. A shared `../_bmad-output` folder also works. See [Multi-Repo and Worktree Topologies](../customize/adopt-bmad-across-a-team.md#multi-repo-and-worktree-topologies). Once it finishes, run `bmad-project-context` to set up or optimize this repository's `AGENTS.md`.

From there, invoke `bmad-agent-dev` with a change you want to make, or ask `bmad` where to start. For work spanning multiple repositories, run setup at the shared workspace root so skills can reach both the output folder and the code repositories.

:::tip[Working on multiple epics in parallel?]
Builds expect a clean Git working tree on a branch that matches the epic, so teams running parallel epics often work in separate branches or Git worktrees. A linked worktree needs no setup of its own: it uses the main checkout's `_bmad/` unless it has its own. Your coding tool still has to find the skills there ([Multi-Repo and Worktree Topologies](../customize/adopt-bmad-across-a-team.md#multi-repo-and-worktree-topologies)). See [Build and Verify](../build/build-and-verify.md) and [Plan Inside an Organization](../plan/plan-inside-an-organization.md#several-epics-at-once) for team workflow guidance.
:::

## Update an Installation

When you upgrade to 7.4, the BMad Agent introduces [chat and document languages](../reference/configuration.md#conversation-and-document-languages) once if either preference is unset. If you update outside BMad, look for the tip the next time you chat with `/bmad`. You can ignore it or say, “Remember Spanish for our conversations and English for my documents.”

Open your coding tool and ask the `bmad` skill to run `/bmad setup` again, or run `npx bmad-method update` in your terminal. `/bmad setup` checks each installed module's version and runs `npx skills update` for you when a newer version is available; `npx bmad-method update` re-adds each installed module whole while keeping updates scoped to the coding tools already holding BMad (`npx bmad-method status` checks installed modules and missing dependencies). Then `/bmad setup` asks any new configuration questions, moves your `_bmad/custom/` files if a skill was renamed, offers to remove retired skills, and checks whether a project migration applies.

If you update manually with `npx bmad-method update` or `npx skills update`, run `/bmad setup` in chat afterward so the project's `_bmad/` runtime stays in sync. If `/bmad status` reports that a module's source moved, run `npx skills update` once and then `/bmad setup`. Restart your coding tool if its skill list needs refreshing.

For plugin-managed installs from `bmad-plugins`, update through your coding tool's plugin manager and then run `bmad setup` (or `/bmad-core-tools:bmad setup` in Claude Code) to refresh `_bmad/`. `bmad setup` defers plugin updates to the marketplace and does not overwrite plugin-managed copies.

If you customized standalone code review in 7.2, [check your review overrides](../build/review-a-change.md#update-review-settings-from-72) before the first run. Older lens tables can prevent the skill from starting.

:::caution[Upgrading from BMad v6?]
For what changed and how to migrate, see [Upgrade from BMad v6](./upgrade-from-v6.md). Back up `_bmad/` and your BMad output folder (`_bmad-output/`, or commit both in Git) **before** upgrading. To stay on or update an existing v6.12 install without upgrading, run `npx bmad-method@6 install`. Once you install the v7 skills and run `/bmad setup`, the `bmad` agent automatically detects legacy v6 leftovers, stale configuration, retired skills, and v6→v7 module migrations — showing you the full plan and asking for approval before removing old traces or migrating your planning artifacts into the v7 ticket tree. Documentation for the legacy v6 line stays on the [V6.12 branch](https://github.com/bmad-code-org/BMAD-METHOD/tree/V6.12).
:::

Skills install into your coding tool's project folder by default, or into a per-user folder with `-g`; [Where Skills Live](../reference/skills-and-agents.md#where-skills-live) lists the paths. Because setup writes `_bmad/` inside the current project, run `/bmad setup` once in every project that uses BMad, or once at the workspace root that several repos share.

### Pin a Release

To stay on a specific release tag, install from the repository at that tag (`npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools#<tag> --skill '*'` or `npx skills add bmad-code-org/BMAD-METHOD#<tag>`), select the same skills as before, and run `/bmad setup`. Running `npx skills update` keeps a pinned install on its tag. When a newer release comes out, `/bmad status` reports `pinned` and prints the command to upgrade, as described in [Keep a Module Updated](../customize/add-modules.md#keep-a-module-updated).

### Testing Unreleased Commits (`#dev`)

Most users should stay on `main`, where updates ship frequently. If you are testing an unreleased fix or contributor PR before it ships, you can append `#dev` to a module path (for example, `npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools#dev --skill '*'`). Because `/bmad setup` checks released versions on `main`, it will not pull newer `dev` commits automatically — run `npx skills update` in your terminal and then `/bmad setup` in chat to refresh `_bmad/`.

## What You Get

Your coding tool discovers the installed skills immediately. The project's `_bmad/` folder holds shared configuration and supporting scripts, while team and personal customizations live under `_bmad/custom/` and survive updates.
