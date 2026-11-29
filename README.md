![BMad Method v7 — One Chief of Staff. Specialist Agents. An Open Ecosystem of Modules.](docs/images/banner-bmad-method-v7.png)


[![Docs](https://img.shields.io/badge/Docs-docs.bmad--method.org-blue)](https://docs.bmad-method.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Discord](https://img.shields.io/badge/Discord-Join%20Community-7289da?logo=discord&logoColor=white)](https://discord.gg/gk8jAdXWmj)

**Agile Ai Driven Development — turn an idea or change request into working software without giving up the thinking.**

Ai Driven Development (AiDD) covers the whole effort, not only the code: what to build, how it holds together, and how it changes as you learn. BMad Method is the agile way to do it — decisions stay explicit, context carries forward, and the process sizes itself to the work. Small changes go straight to build. Complex work gets the depth it needs. The same method covers a weekend prototype and a system with years of history behind it.

## Why BMad Method?

Coding assistants are effective at implementation, but they often turn unstated assumptions into code. BMad Method keeps you in control while its agents and workflows make the important decisions explicit and preserve them as context for the work that follows.

- **One front door, unlimited power** — The **BMad Agent (`bmad`)** is your Chief of Staff: ask it anything, let it coordinate setup, updates, and what to run next, and watch its reach expand automatically as you add or customize modules.
- **Zero skill bloat, adaptive coaching** — Powered by the **BMad Facilitation Engine**, each specialist agent brings deep domain capabilities it recommends organically — offering adaptive coaching across thinking, design, visuals, and deliverables instead of forcing one-size-fits-all forms or flooding your context window with dozens of confusing skills.
- **Not heavy ceremony, and not a loose bag of prompts** — Small changes go straight to `bmad-build` in one step; larger initiatives scale into shared specs, UX, architecture, and tickets when the work needs them.
- **Built for solo builders and real teams** — Works for one person on a weekend prototype and scales to teams sharing product decisions, architecture, and ticket context across sessions — on greenfield projects or existing codebases.
- **Customizable without forking** — Override agent behavior, standing rules, workflows, and facilitation templates per project or per person in `_bmad/custom/` (`bmad-customize`), and keep those customizations cleanly across updates instead of being stuck with fixed prompts.
- **No lock-in — plays well with any skill** — Built on the open Agent Skills format, so BMad works right alongside any other skills you like (such as `grill-me`). The `bmad` agent coaches them together, and **Toolsmith** can even optimize, evaluate, or make third-party skills customizable for you.
- **Truly open, not a funnel** — 100% free and MIT-licensed, with no paywalled workflows, paid skill packs, or gated community.
- **More than software delivery** — BMad Method is just one of many modules operating in the BMad ecosystem, powering far more than random skill collections or software development alone — see the [official modules below](#optional-modules).

[See how much planning a change needs →](https://docs.bmad-method.org/start/how-bmad-works/)

![BMad v7 overview: the BMad Agent coordinates everything as your Chief of Staff across both the Fast Lane (small changes straight to Amelia for Build and Verify) and Full Depth (Mary to clarify, John, Sally, and Winston to plan and design, Sofia to slice, and Amelia to build and verify), expanding with optional and custom modules](docs/images/bmad-delivery-loop.svg)

_Start anywhere. Use BMad end to end, or carry its briefs, specifications, and architecture into your existing delivery workflow._

## Start Building

_Looking for the legacy v6.12 README and docs? Run `npx bmad-method@6 install` for legacy v6.12, or [click here for the V6.12 README](https://github.com/bmad-code-org/BMAD-METHOD/blob/V6.12/README.md) on the [V6.12 branch](https://github.com/bmad-code-org/BMAD-METHOD/tree/V6.12) (frozen aside from bug fixes; in v7, Toolsmith replaces BMad Builder and Creative replaces Creative Intelligence Suite)._

You need an AI coding tool that supports skills (such as Claude Code, Codex, or Cursor), [uv](https://docs.astral.sh/uv/) for BMad setup and Python scripts, [Node.js](https://nodejs.org) 22+ with npm, and Git.

Run in your project to install **Core Tools** and **BMad Method**:

```bash
# Interactive installer: pick modules and coding tools once (always includes core-tools)
npx bmad-method

# Or headless for scripts and CI
npx bmad-method install -m method -t claude-code -y

# Or install directly with the Skills CLI
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'
```

`npx bmad-method` wraps the Skills CLI (`install`, `update`, `status`), lets you pick modules and coding tools once, and guards legacy v6 projects before upgrading. If you install directly with `npx skills add`, each command installs one module whole and asks which coding tools to install to. **Core Tools** holds the `bmad` agent for setup and help plus shared tools, so every install needs it. **BMad Method** adds the software delivery agents and build workflows.

### Optional Modules

Extend BMad with any official modules from the BMad ecosystem. Every skills module requires `core-tools`; `method` is only needed for software delivery.

| Module | What it is |
| --- | --- |
| **[Toolsmith](https://docs.bmad-method.org/toolsmith/toolsmith/)** | Smithy (`bmad-toolsmith`) builds, converts, reviews, and packages your own skills, agents, and modules; `bmad-eval` measures whether they work |
| **[Founder](https://docs.bmad-method.org/founder/founder/)** | Nadia the Founder Advisor coaches the business side of a startup — idea testing, pricing, financial models, fundraising, pitch decks, and an investor room in one shared business record |
| **[Creative](https://docs.bmad-method.org/creative/creative/)** | Clio the Creative Director coaches voice-grounded talks, essays, scripts, stories, characters, worlds, visual decks, and non-code creative problem solving in one creative record |
| **[Test Architect (TEA)](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/)** | Murat guides risk-based test strategy, framework setup, automation, test review, traceability, and release-gate decisions |
| **[BMad Loop](https://github.com/bmad-code-org/bmad-loop)** | Deterministic loop orchestrator and TUI that drives unattended epic builds, reviews, verification, and commits |
| **[Game Dev Studio (GDS)](https://game-dev-studio-docs.bmad-method.org/)** | Game design documents, narrative design, and game-aware planning for Unity, Unreal, Godot, Roblox, and custom engines *(currently v6.12 — see its docs)* |

```bash
# Install any optional skills modules you want alongside Core Tools
npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/creative --skill '*'
npx skills add bmad-code-org/bmad-method-test-architecture-enterprise --skill '*'

# BMad Loop is a CLI/TUI orchestrator installed via uv (requires BMad Method)
uv tool install "bmad-loop[tui] @ git+https://github.com/bmad-code-org/bmad-loop.git"
```

> **Organizational and community modules:** [Toolsmith](https://docs.bmad-method.org/toolsmith/toolsmith/) powers the growing organizational and community modules ecosystem — teams and community builders can author, evaluate, package, and share their own BMad modules from any Git repository using the exact same layout and `npx skills add` workflow.

### Track Latest Updates with `#dev`

The commands above install from `main` (the latest tagged release). If you want the latest fixes, improvements, and newly added modules as they land between releases, append `#dev` to the module path to install from the `dev` branch instead:

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools#dev --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/method#dev --skill '*'

# Optional modules on #dev
npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith#dev --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/founder#dev --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/creative#dev --skill '*'
```

To pick single skills instead of whole modules, run `npx skills add bmad-code-org/BMAD-METHOD` (or `bmad-code-org/BMAD-METHOD#dev`) and include `bmad` plus the record of each module you take skills from, such as `bmod-core-tools` and `bmod-method`.

> [!IMPORTANT]
> **Updating `#dev` installs:** Because `bmad setup` checks released versions on `main`, it will not pull newer commits on `dev` automatically. To get the latest `#dev` updates, run `npx skills update` directly in your terminal, then run `bmad setup` to refresh the project and clean up renamed or removed skills.

### Run Setup and Keep Updated

Open your coding tool in the project and ask the `bmad` agent to run `bmad setup`. From there, invoke `bmad-build` with what you want to change, or ask `bmad` anytime for help, what to run next, or which optional modules fit your work.

Ask for `bmad status` (or run `npx bmad-method status`) to check installed modules and versions. To update, run `bmad setup` in chat or `npx bmad-method update` in your terminal (keeping updates scoped to the coding tools already holding BMad, then run `bmad setup` to refresh the project; for `#dev` installs, run `npx skills update` first, then `bmad setup`).

> [!WARNING]
> **Upgrading from BMad v6?** Back up `_bmad/` and your BMad output folder (`_bmad-output/`, or commit both in Git) **before** upgrading. To stay on legacy v6.12 instead, run `npx bmad-method@6 install`. Once you install the v7 skills and run `bmad setup`, the `bmad` agent automatically detects legacy v6 files, stale config, retired skills, and v6→v7 module migrations — showing you the full plan and asking for approval before cleaning up older traces or migrating your planning artifacts into the v7 ticket tree.

## Documentation

- **[The BMad Agent](https://docs.bmad-method.org/start/the-bmad-agent/)** — Your in-tool guide for setup, updates, help, and choosing what to run next.
- **[How to Install BMad](https://docs.bmad-method.org/start/install-bmad/)** — Full install guide, security scan notes, updates, and release pinning.
- **[Build Your First Change](https://docs.bmad-method.org/start/build-your-first-change/)** — Install BMad and build a small project end to end.
- **[How BMad Works](https://docs.bmad-method.org/start/how-bmad-works/)** — The four stages, the ticket that is the spec at each level, and where your work starts.
- **[Start in an Existing Codebase](https://docs.bmad-method.org/existing-codebases/start-in-an-existing-codebase/)** — Add BMad to an existing repository.
- **[Meet the Agents](https://docs.bmad-method.org/agents/agents/)** — Specialist agents across analysis, product, UX, architecture, and development.
- **[Add Modules](https://docs.bmad-method.org/customize/add-modules/)** — Add, update, or build optional modules.
- **[Customize BMad](https://docs.bmad-method.org/customize/customize-bmad/)** — Tailor skills, templates, and rules to your project or team.

## Community

- [Discord](https://discord.gg/gk8jAdXWmj) — Get help, share ideas, and collaborate.
- [YouTube](https://youtube.com/@BMadCode) — Watch tutorials and master classes.
- [GitHub Issues](https://github.com/bmad-code-org/BMAD-METHOD/issues) — Report bugs and request features.
- [GitHub Discussions](https://github.com/bmad-code-org/BMAD-METHOD/discussions) — Join longer community conversations.
- [BMad Code](https://bmadcode.com) — Explore the wider ecosystem.

## Support and Contributing

BMad is free and open source, with no paywalled workflows or gated community. Star the repository, [buy me a coffee](https://buymeacoffee.com/bmad), or email <contact@bmadcode.com> for corporate sponsorship.

Contributions are welcome — talk to us on [Discord](https://discord.gg/gk8jAdXWmj) and read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. See [CONTRIBUTORS.md](CONTRIBUTORS.md) for how contributors are credited.

## License

MIT License — see [LICENSE](LICENSE) for details.

**BMad** and **BMAD-METHOD** are trademarks of BMad Code, LLC. See [TRADEMARK.md](TRADEMARK.md) for details.
