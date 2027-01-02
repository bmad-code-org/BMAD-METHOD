---
title: Skills and Agents
description: What a BMad skill is, how to invoke one, where the Skills CLI puts them, which agents exist across modules, and what each core and method skill does.
sidebar:
  order: 1
---

Use this page to see every skill and agent a BMad installation provides and how to start each one. Practical usage guides are linked from each table below.

The BMad Agent uses 👑. Other speakers use a personal icon, followed by the active workflow icon when paired. Chat replies and progress updates carry these markers. Files, quotations, headless results and exact outputs stay clean. You can [change or hide the icons](../customize/customize-bmad.md#change-or-hide-chat-icons).

## What a Skill Is

A skill is a named capability installed into your AI coding tool with `npx skills add` and configured with `bmad setup`. Type its name in chat (such as `bmad`, or prefixed with `/` or `$` depending on your tool) and the tool loads it.

Each skill does one of three jobs: loads an agent persona, runs a multi-step workflow, or runs a focused task.

## Skills vs. Agent Conversations

BMad gives you two ways to start work:

| Mechanism | How you invoke it | What happens |
| --- | --- | --- |
| **Direct skill** | Type the skill name in chat (for example, `bmad-code-review` or `bmad-project-context`) | Runs that workflow or task directly |
| **Agent persona** | Load an agent (for example, `bmad-agent-po` or `bmad-agent-dev`) and ask in plain English, or enter one of its optional menu codes (such as Sofia's `SPEC` or `BOARD`, or Amelia's `BUILD` or `REVIEW`) | The agent stays in character and guides the matching document or workflow |

Use a direct skill when you already know which workflow you want. Load an agent when you want role-specific coaching or want to move across related tasks in one persona.

## Where Skills Live

`npx skills add` installs one directory per skill, each holding a `SKILL.md`, into a directory chosen for your coding tool:

| Tool | Skills directory |
| --- | --- |
| Claude Code | `.claude/skills/` |
| Cursor, Windsurf, Codex, Auggie, Amp, and most others | `.agents/skills/` |
| Cline | `.cline/skills/` |
| IBM Bob | `.bob/skills/` |
| Antigravity | `.agent/skills/` |
| AdaL | `.adal/skills/` |

A global install places skills in your user-level directory instead, and the CLI output prints the exact path used. Each folder name is the skill id: `bmad-agent-dev/` registers `bmad-agent-dev`.

:::tip[Your Installed Directory Is Canonical]
Inspect your skills folder to see every installed skill and its description, or ask `bmad` in chat for what is installed and what to run next.
:::

## Agents

Load any agent with its skill id and describe what you want in plain words. Ask any agent what they can help with and they summarize their scope in a few sentences without dumping a raw command list. For role overviews and when to talk to whom, see [Meet the Agents](../agents/agents.md).

### Core Agent

Every installation includes the BMad Agent from Core Tools:

| Agent | Skill ID | How it helps |
| --- | --- | --- |
| [BMad, the BMad Agent](../start/the-bmad-agent.md) | `bmad` | Advises across every installed module and other available skills, recommends next steps from your project folder, manages setup, updates, modules, upgrades, and active initiatives, and routes to or runs skills for you when you ask |

### BMad Method Agents

The BMad Method module ships six named agents:

| Agent | Skill ID | How they help |
| --- | --- | --- |
| [Mary, Business Analyst](../agents/mary-analyst.md) | `bmad-agent-analyst` | Explore ideas, research markets or codebases, test concepts with briefs and PRFAQs, build business cases, and set up project context |
| [John, Product Manager](../agents/john-pm.md) | `bmad-agent-pm` | Plan product work at any scale, from small changes and prototypes to initiative PRDs, pitches, SRS specs, and launch plans |
| [Sofia, Product Owner](../agents/sofia-po.md) | `bmad-agent-po` | Distill inputs into tickets, slice programs, initiatives, and epics into stories, track what is ready next, handle mid-flight changes, and sync with external trackers |
| [Sally, UX Designer](../agents/sally-ux-designer.md) | `bmad-agent-ux-designer` | Design user psychology trigger maps, brand kits, visual direction, app screens and flows, websites, design-tool handoffs, and UX audits |
| [Winston, System Architect](../agents/winston-architect.md) | `bmad-agent-architect` | Choose stacks, write system and epic architecture, weigh build-vs-buy, plan migrations, run security or readiness reviews, and record ADRs and postmortems |
| [Amelia, Developer](../agents/amelia-dev.md) | `bmad-agent-dev` | Draft quick specs when needed, implement, orchestrate multi-story or epic builds, triage PR comments, simplify, refactor, debug, write black-box E2E tests, and review changes interactively or in `auto` mode, run standalone reviews, walk through diffs, and wrap up epics |

### Optional Module Agents

Additional official modules add specialized agents:

| Agent | Module | Skill ID | How they help |
| --- | --- | --- | --- |
| [Nadia, Founder Advisor](../founder/founder.md) | Founder (`founder`) | `bmad-founder-agent-advisor` | Coach startups from idea to fundraise across seventeen business documents, run financial modeling scripts, track customer evidence and investors, and host an investor pitch room in one company record folder |
| [Clio, Creative Director](../creative/creative.md) | Creative (`creative`) | `bmad-creative-agent-director` | Capture your voice, write talks, essays, and scripts in your voice, develop stories, characters, worlds, and presentations, crack non-code problems, and run studio rooms in one creative record folder |
| [Smithy, Toolsmith](../toolsmith/toolsmith.md) | Toolsmith (`toolsmith`) | `bmad-toolsmith` | Create, review and improve standalone or BMad skills and agents, and package them as modules |

Every named agent can be tailored without editing installed files. See [Customize BMad](../customize/customize-bmad.md).

## Core Tools Skills

Every installation starts with the Core Tools module (`core-tools`). You can use these skills in any project and phase without loading an agent first. See [Commands You Can Use Anytime](../start/how-bmad-works.md#commands-you-can-use-anytime) for examples of AE and Party Mode in the same chat.

### bmad

The BMad Agent. Ask a question in plain English and it answers from your installed modules, recommends prioritized next steps based on your active work and existing artifacts, and routes to or runs skills for you on request (including asking it to customize skills through `bmad-customize`). It also handles `bmad setup`, `bmad status`, `bmad migrate method`, adding and removing modules, a tour of what is installed, and active initiative switching.

**Input:** A plain-language question, a request to run or customize a skill, or a management command (`bmad setup`, `bmad status`, `bmad migrate`). **Output:** Prioritized guidance, the delegated skill run, or the command's result.

:::note[Example]
`bmad I have a SaaS idea and know the main features. Where do I start?`
:::

### bmad-advanced-elicitation

Say **“AE”** after an answer. In **Scene**, the default, two characters play out a consequence you might have missed. AE proposes an improvement and you decide what to keep. Say **“AE direct”** to skip the dialogue or **“AE show me”** to bring it back for one turn. Set `workflow.default_mode` with `bmad-customize`.

Ask “AE, what can I try?” to browse approaches. “AE 3 direct” applies three different methods to the same answer and returns one revision. See [Advanced Elicitation](../clarify/advanced-elicitation.md) for examples.

For a full review, point to a document or section, or ask for a round. AE chooses three challenges by default and uses independent readers when available. You can name a method such as pre-mortem or steelman, or set defaults with `bmad-customize`. Accept all proposed changes, pick by number, redirect, or reject. File reviews and requested reports save the findings unless you ask to keep them in chat.

### bmad-review

Reviews a diff, branch, file, or document through one or more independent lenses and reports triaged findings in one shape. Zero findings is a valid result.

| Lens | Applies to | Method |
| --- | --- | --- |
| **Adversarial** | Anything | Looks for missing edge handling, broken assumptions, and unstated failure paths |
| **Edge case** | Anything | Walks branches, boundaries, nulls, concurrency, and error states |
| **Verification gap** | Code | Finds changed behavior that could regress without reliable tests catching it |
| **Structure** | Documents | Proposes cuts, merges, reordering, and tightening while preserving meaning |
| **Prose** | Documents | Copy-edits for clarity and comprehension on top of structural findings |

Teams can customize or extend the lens set through `bmad-customize`.

:::note[Who Calls bmad-review]
By default `bmad-facilitate` uses the editorial lenses (`structure` and `prose`) for standard and thorough document reviews when they can respect your limits on saving. [Amelia's built-in review](../build/build-a-change.md) and [standalone code review](../build/review-a-change.md) each have their own reviewers and settings.
:::

### bmad-customize

Translates plain-English customization requests into team or personal files under `_bmad/custom/` (skill overrides, cross-skill rules, central and module settings, and template extensions), then verifies the merged output. See [Customize BMad](../customize/customize-bmad.md).

### bmad-brainstorming

Facilitates human-led brainstorming sessions starting on the first turn with a named creative technique and one open question, rotating lenses naturally every few exchanges while following favorites into deeper branches. Lets you browse or pick techniques on demand (using your tool's interactive picker or inline visual UI when available) and switch roles smoothly mid-session — from Facilitator (your ideas) to Creative Partner (trading ideas) or Ideate for me (handing your seed and constraints to the agent to drive multi-technique ideation) — plus full session resume.

**Output:** A lean, durable `ideas.md` session log (tracking authorship and constraints, finalized with a clear Final Summary and line-numbered table of contents indexing every section and technique phase for downstream skills), plus an optional bespoke `brainstorm.html` keepsake tailored to both the topic and techniques (with custom visuals, motion, optional Web Audio, and generated illustrations when supported) and an optional standalone `brainstorm-<topic>.md`. See [Clarify the Idea](../clarify/clarify-the-idea.md#generate-or-pressure-test-an-idea).

### bmad-deep-recon

Investigates specific questions across Git repositories, books, datasets, reports, and web sources. Approve the scope once, then follow the citations to check the answers. Headless runs record assumptions and return a final JSON result. You can resume an interrupted run, refresh dated claims, or deepen an answer.

**Output:** One `research-<topic>/research-<topic>.md` report and an append-only `claims.md` ledger across all selected sources. Draft mode exports a prompt in `brief.md`. See [Clarify the Idea](../clarify/clarify-the-idea.md#research-a-decision).

The `quick` preset uses inline editorial review and limits web work to 10 sources and 20 search or fetch calls across the run, reserving at least two sources and four calls for independent checks. The `standard` and `deep` presets allow more follow-up rounds. Each preset supports independent claim verification. For web reports, `recon_kit.py citations <report> --web` checks source numbering, missing Markdown links and temporary redirects. It lists homepage-only rows for review without failing the check. The command runs offline. Open each link to verify the claim.

**Local sources.** Before approval, `corpus-index` lists paths and byte sizes. It reports inaccessible files and links outside the selected directory with exit code 1. If `truncated` is true, increase `--max-files` (default 200) or narrow the scope. After approval the researcher chooses how to inspect relevant content, verify data and report gaps. For Git, `inventory --repo` pins the snapshot and normalizes exclusions. The researcher selects relevant areas from that snapshot.

**Existing reports.** Deep Recon preserves existing source tracks in `sources` and marks the report as a draft during updates. It restores `complete` after checking citations and claim counts. Refresh pins a new Git snapshot and uses today’s freshness windows, which can differ from earlier research packs. The `staleness` command lists undated claims separately for review.

**Updating existing overrides.** In `bmad-customize`, move `workflow.research_template` to `workflow.report_template`, `codebase_file_budget` to `file_budget`, and `codebase_history_budget` to `history_budget`. Review the file budget because it also applies to local documents. Remove `output_format`, `html_theme`, `audience`, and `research_types`. Reports use Markdown. Describe subject-specific questions and source preferences directly in the request instead of selecting a research type pack.

### bmad-forge-idea

Stress-tests an early idea one question at a time using contrasting personas until you can act on it or drop it with confidence.

**Output:** A `forge-report.html` keepsake plus `forge-<slug>.md`. See [Clarify the Idea](../clarify/clarify-the-idea.md#generate-or-pressure-test-an-idea).

### bmad-artifact

Turn a conversation, report or working document into one offline HTML snapshot. Tell BMad who will use it and what they need to understand or do. It reuses what you’ve supplied and asks one question at a time when a missing detail would change the result.

Try `/bmad-artifact Help our dispatchers see when a late delivery needs a call. Use the policy in dispatch.md.`

The same policy could become an interactive exercise for new dispatchers or a one-page explanation of what changed for supervisors. The snapshot labels added interpretations, assumptions and hypothetical examples. If an example exposes a gap in the policy, BMad brings the decision back to you. The source stays intact. Earlier snapshots stay as delivered unless you ask to revise one.

The facilitator can offer a view while a decision is open. Ask for HTML alone to turn a conversation into a snapshot without saving a Markdown draft. [Markdown only](configuration.md#markdown-only) disables offers and automatic views. You can still run `/bmad-artifact` whenever you want one.

### bmad-facilitate

Coaches you toward your goal and adapts as you work together. A template can guide the experience. Core Tools includes a template for creating document templates. Each module supplies its own domain templates.

- BMad Method ships 35 templates coached by Mary (`bmad-agent-analyst`), John (`bmad-agent-pm`), Sally (`bmad-agent-ux-designer`), and Winston (`bmad-agent-architect`), covering briefs, PRFAQs, PRDs, UX design, brand kits, system and epic architecture, RFCs, API designs, migrations, postmortems, ADRs, and security reviews.
- Founder ships 17 business templates coached by Nadia (`bmad-founder-agent-advisor`).
- Creative ships 8 creative and thinking templates coached by Clio (`bmad-creative-agent-director`).

See [Facilitation Templates](./document-templates.md) for the complete catalog and [Write a Facilitation Template](../customize/write-a-document-template.md) for adding or extending templates.

An experience can stay entirely in chat. For saved work, the template can specify the file format and any companion files. Documents default to `<id>-<slug>.md` in their own folder and can include a self-contained HTML view.

:::note[Example]
`bmad-facilitate coach me through a security review covering the OWASP Top 10, output to docs/owasp`
:::

### bmad-party-mode

Brings your installed agents or custom personas into one interactive discussion with optional memory, multiple execution modes (`session`, `subagent`, `agent-team`), and an optional HTML keepsake. See [Run Multi-Agent Discussions](../customize/run-multi-agent-discussions.md).

### bmad-shard-pro

Makes long documents (such as large PRDs, manuals, or specifications) fast for agents to inspect by either keeping them intact, adding a line-numbered contents table, or splitting them losslessly into a map and shards verified by script. See [Prepare Long Documents for Agents](../plan/prepare-long-documents-for-agents.md).

**Output:** A main index file, verified shards, and the frozen original in `.source/` (or an updated contents table in place).

### bmad-distill

Condenses whole transcripts, threads, reports and collections into numbered notes linked to the original passages. The lead states the conclusions and each heading gives a supporting takeaway. Mixed collections bring decisions and outstanding actions to the front of the overview. For targeted factual research use [Deep Recon](#bmad-deep-recon). To preserve every word use [Shard Pro](#bmad-shard-pro).

When you [combine multiple sources](../tips/large-input-ingest-and-single-file-indexing.md#combine-multiple-sources), you can request an overview, individual notes or both.

## BMad Method Workflow Skills

Alongside the six Method agents listed in [BMad Method Agents](#bmad-method-agents) (including `bmad-agent-dev`, which owns interactive and `auto` implementation), the BMad Method module ships these workflow skills:

| Skill | Purpose | See |
| --- | --- | --- |
| `bmad-project-context` | Set up, adopt, refresh, record pitfalls in, or audit `AGENTS.md` | [Set and Maintain Project Context](../existing-codebases/set-and-maintain-project-context.md) |
| `bmad-code-review` | Review a PR or change, verify prior fixes, or audit existing code at `low`, `medium` (default), or `high` depth. Apply verified patches or get a handoff. | [Review a Change](../build/review-a-change.md) |
| `bmad-walkthrough` | Guide a human review of a commit, PR, file, or directory one chunk at a time | [Walk Through a Change](../build/walk-through-a-change.md) |
| `bmad-retrospective` | Improve the coding agent environment (checks, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`, lean `AGENTS.md`, pruning, navigation, tooling) from any session, branch, epic, or project, plus compact epic verdicts | [Finish an Epic](../learn/finish-an-epic.md) |
| `bmad-build` | Deprecated interactive build compatibility alias for explicit by-name or wrapper invocation (use `bmad-agent-dev` for new sessions) | [Build a Change](../build/build-a-change.md) |
| `bmad-build-auto` | Deprecated autonomous build compatibility alias preserving `bmad-loop` output contracts (use `bmad-agent-dev` in `auto` mode for new sessions) | [Autonomous Development Loops](../build/autonomous-development-loops.md) |

## Toolsmith Skills

[BMad Toolsmith](../toolsmith/toolsmith.md) (`toolsmith`) helps you build and test AI skills and agents in any field. It requires Core Tools and works with or without BMad Method.

| Skill | Purpose | See |
| --- | --- | --- |
| `bmad-toolsmith` | Smithy, who builds, reviews, migrates, and packages skills, agents, and modules | [Toolsmith](../toolsmith/toolsmith.md) |
| `bmad-eval` | Design or run Single, Ghost and Trigger Evals on skills, agents and prompts, or review the evidence | [BMad Eval](../toolsmith/bmad-eval.md) |
| `bmad-optimize` | Compare candidate changes, trim instructions through ablation and tune skill discovery | [BMad Optimize](../toolsmith/bmad-optimize.md) |

## Retired Names

Earlier skill names (such as `bmad-create-prd`, `bmad-edit-prd`, `bmad-prd`, `bmad-product-brief`, `bmad-ux`, `bmad-architecture`, `bmad-market-research`, `bmad-document-project`, `bmad-generate-project-context`, and `bmad-checkpoint-preview`) were removed or renamed. `bmad setup` offers to delete retired skills still installed and migrates customization files for renamed skills.

## Naming and Modules

Official BMad skills use the `bmad-` prefix (`bmad-agent-dev`, `bmad-facilitate`, `bmad-code-review`). Custom modules use their own module code as a prefix; see [Add Modules](../customize/add-modules.md) and [Modules and Registration](../toolsmith/modules.md).

## Troubleshooting

- If skills do not appear after install, confirm skills are enabled in your coding tool's settings, then restart or reload the window.
- If expected skills are missing, re-run `npx skills add` with `--skill '*'` (for example, `npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'`), run `bmad setup`, and confirm the skill folders exist in your tool's skills directory.
- If skills from a module you no longer want still appear, ask `bmad` to [remove the module](../customize/add-modules.md#remove-a-module). `bmad setup` offers to delete retired official skills.
