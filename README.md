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
- **Not heavy ceremony, and not a loose bag of prompts** — Small changes go straight to `bmad-agent-dev` in one step; larger initiatives scale into shared specs, UX, architecture, and tickets when the work needs them.
- **Built for solo builders and real teams** — Works for one person on a weekend prototype and scales to teams sharing product decisions, architecture, and ticket context across sessions — on greenfield projects or existing codebases.
- **Customizable without forking** — Override agent behavior, standing rules, workflows, and facilitation templates per project or per person in `_bmad/custom/` (`bmad-customize`), and keep those customizations cleanly across updates instead of being stuck with fixed prompts.
- **No lock-in — plays well with any skill** — Built on the open Agent Skills format, so BMad works right alongside any other skills you like (such as `grill-me`). The `bmad` agent coaches them together, and **Toolsmith** can even optimize, evaluate, or make third-party skills customizable for you.
- **Truly open, not a funnel** — 100% free and MIT-licensed, with no paywalled workflows, paid skill packs, or gated community.
- **More than software delivery** — BMad Method is just one of many modules operating in the BMad ecosystem, powering far more than random skill collections or software development alone — see the [official modules below](#optional-modules).

[See how much planning a change needs →](https://docs.bmad-method.org/start/how-bmad-works/)

![BMad v7 overview: the BMad Agent coordinates everything as your Chief of Staff across both the Fast Lane (small changes straight to Amelia for Build and Verify) and Full Depth (Mary to clarify, John, Sally, and Winston to plan and design, Sofia to slice, and Amelia to build and verify), expanding with optional and custom modules](docs/images/bmad-delivery-loop.png)

_Start anywhere. Use BMad end to end, or carry its briefs, specifications, and architecture into your existing delivery workflow._

## Start Building

_Looking for the legacy v6.12 README and docs? Run `npx bmad-method@6 install` for legacy v6.12, or [click here for the V6.12 README](https://github.com/bmad-code-org/BMAD-METHOD/blob/V6.12/README.md) on the [V6.12 branch](https://github.com/bmad-code-org/BMAD-METHOD/tree/V6.12) (frozen aside from bug fixes; in v7, Toolsmith replaces BMad Builder and Creative replaces Creative Intelligence Suite)._

You need an AI coding tool that supports skills (such as Claude Code, Codex, or Cursor), [uv](https://docs.astral.sh/uv/) for BMad setup and Python scripts, [Node.js](https://nodejs.org) 22+ with npm, and Git.

Run the official BMad installer in your project (**recommended**) to pick modules and coding tools once — it always includes **Core Tools**, resolves dependencies automatically, and guards legacy v6 projects:

```bash
# Interactive installer: pick modules and coding tools once
npx bmad-method

# Or headless for scripts and CI
npx bmad-method install -m method -t claude-code -y
```

Prefer the Skills CLI directly? Use these pre-made whole-module commands (passing `--skill '*'` so you do not have to pick individual skills one by one):

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'
```

**Core Tools** holds the `bmad` agent for setup and help plus shared tools, so every install needs it. **BMad Method** adds the software delivery agents and build workflows.

### Optional Modules

Extend BMad with any official modules from the BMad ecosystem. Every skills module requires `core-tools`; `method` is only needed for software delivery.

| Module | What it is |
| --- | --- |
| **[Toolsmith](https://docs.bmad-method.org/toolsmith/toolsmith/)** | Smithy (`bmad-toolsmith`) builds, converts, reviews, and packages your own skills, agents, and modules; `bmad-eval` measures whether they work |
| **[Founder](https://docs.bmad-method.org/founder/founder/)** | Nadia the Founder Advisor coaches the business side of a startup — idea testing, pricing, financial models, fundraising, pitch decks, and an investor room in one shared business record |
| **[Creative](https://docs.bmad-method.org/creative/creative/)** | Clio the Creative Director coaches voice-grounded talks, essays, scripts, stories, characters, worlds, visual decks, and non-code creative problem solving in one creative record |
| **[Test Architect (TEA)](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/)** | Murat guides risk-based test strategy, framework setup, automation, test review, traceability, and release-gate decisions |
| **[BMad Loop](https://github.com/bmad-code-org/bmad-loop)** | Deterministic loop orchestrator and TUI that drives unattended epic builds, reviews, verification, and commits |
| **[Game Dev Studio (GDS)](https://game-dev-studio-docs.bmad-method.org/)** | Game design documents, narrative design, and game-aware planning for Unity, Unreal, Godot, Roblox, and custom engines *(currently v6.12 — v7 coming soon; see its docs)* |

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

### Install via Native Plugin Marketplaces (Optional)

Don't want to use `npx` or prefer your tool's built-in plugin manager? You can also install BMad as native tool plugins (only `uv` is required, no Node.js). Install `bmad-core-tools` first, then add any modular plugin you want (`bmad-method`, `bmad-toolsmith`, `bmad-founder`, `bmad-creative`, `bmad-tea`, or `bmad-loop`, which requires both `bmad-core-tools` and `bmad-method`).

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

### Run Setup and Keep Updated

Open your coding tool in the project and ask the `bmad` agent to run `bmad setup`. From there, invoke `bmad-agent-dev` with what you want to change, or ask `bmad` anytime for help, what to run next, or which optional modules fit your work.

Ask for `bmad status` (or run `npx bmad-method status`) to check installed modules and versions. To update, run `bmad setup` in chat or `npx bmad-method update` in your terminal, then run `bmad setup` to refresh the project. Plugin-managed installs update through your tool's plugin manager, followed by `bmad setup` to refresh `_bmad/`. Releases land frequently on `main`; for release pinning or unreleased `#dev` commits, see [How to Install BMad](https://docs.bmad-method.org/start/install-bmad/).

> [!WARNING]
> **Upgrading from BMad v6?** Back up `_bmad/` and your BMad output folder (`_bmad-output/`, or commit both in Git) **before** upgrading. To stay on legacy v6.12 instead, run `npx bmad-method@6 install`. Once you install the v7 skills and run `bmad setup`, the `bmad` agent automatically detects legacy v6 files, stale config, retired skills, and v6→v7 module migrations — showing you the full plan and asking for approval before cleaning up older traces or migrating your planning artifacts into the v7 ticket tree.

## Documentation

- **[The BMad Agent](https://docs.bmad-method.org/start/the-bmad-agent/)** — Your in-tool guide for setup, updates, help, and choosing what to run next.
- **[How to Install BMad](https://docs.bmad-method.org/start/install-bmad/)** — Full install guide, security scan notes, updates, and release pinning.
- **[Build Your First Change](https://docs.bmad-method.org/start/build-your-first-change/)** — Install BMad and build a small project end to end.
- **[How BMad Works](https://docs.bmad-method.org/start/how-bmad-works/)** — The four stages, the ticket that is the spec at each level, and where your work starts.
- **[Start in an Existing Codebase](https://docs.bmad-method.org/existing-codebases/start-in-an-existing-codebase/)** — Add BMad to an existing repository.
- **[Pro Tips](https://docs.bmad-method.org/tips/)** — Short, battle-tested BMad V7.1+ workflow patterns from Brian and the community.
- **[Meet the Agents](https://docs.bmad-method.org/agents/agents/)** — Specialist agents across analysis, product, UX, architecture, and development.
- **[Add Modules](https://docs.bmad-method.org/customize/add-modules/)** — Add, update, or build optional modules.
- **[Customize BMad](https://docs.bmad-method.org/customize/customize-bmad/)** — Tailor skills, templates, and rules to your project or team.

> [!TIP]
> **Free Visual BMad V7 Field Guides:** Want visual walkthroughs and deep-dive playbooks alongside the docs? Browse the free visual [BMad V7 Field Guides](https://blog.bmadcode.com) on the BMad Code blog, and [subscribe free](https://blog.bmadcode.com/#/portal/signup) to receive future Field Guides as they release.

## Community

- [Discord](https://discord.gg/gk8jAdXWmj) — Get help, share ideas, and collaborate.
- [YouTube](https://youtube.com/@BMadCode) — Watch tutorials and master classes.
- [GitHub Issues](https://github.com/bmad-code-org/BMAD-METHOD/issues) — Report bugs and request features.
- [GitHub Discussions](https://github.com/bmad-code-org/BMAD-METHOD/discussions) — Join longer community conversations.
- [BMad Code](https://bmadcode.com) — Explore the wider ecosystem.

## Support and Contributing

BMad Method is built and maintained by [BMad Code](https://bmadcode.com), together with its open source contributors.

BMad is free and open source, with no paywalled workflows or gated community. Star the repository, [buy me a coffee](https://buymeacoffee.com/bmad), or email <contact@bmadcode.com> for corporate sponsorship.

Contributions are welcome — talk to us on [Discord](https://discord.gg/gk8jAdXWmj) and read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. See [CONTRIBUTORS.md](CONTRIBUTORS.md) for how contributors are credited.

## License

MIT License — see [LICENSE](LICENSE) for details.

**BMad** and **BMAD-METHOD** are trademarks of BMad Code, LLC. See [TRADEMARK.md](TRADEMARK.md) for details.
