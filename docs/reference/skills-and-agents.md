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

Give Review a file or describe what to review. You can add a perspective, such as “`/bmad-review` Read this proposal as a CFO deciding whether to fund it.” Review asks one question if a missing detail about your audience, purpose or focus would change the review. For source code, changes or pull requests, it recommends [Code Review](../build/review-a-change.md) when installed.

Review gives you Markdown findings in chat. With BMad Artifact installed, it also offers a shareable interactive report. Accept the offer or request the report up front. BMad Artifact creates one self-contained HTML file that opens where supported. Inspect the evidence, select or dismiss findings, add notes and copy your selection into the current chat or a fresh one. The report leaves the source unchanged.

Ask for chat only or set `core.projections = false` to skip the offer. Reviews requested by another skill return findings to that skill. You can still request an interactive report explicitly.

A **lens** is a reusable review instruction. Ask “`/bmad-review` What reviews are available?” to see names and descriptions. The built-in lenses are `adversarial`, `edge-case-hunter`, `verification-gap`, `structure` and `prose`.

After a one-off review, you can ask to save just the parts you liked. For example, “Save how we checked the credits as a lens called end-credits.” You can adjust the criteria first. A standing preference such as “Keep all my reviews concise” belongs in `bmad-customize`.

Review sets up Git ignores in `_bmad/custom/personal/reviews/` on the first personal save. Before adding a personal file yourself, check its path with `git check-ignore`. For a team lens, ask Review to save it in `_bmad/custom/team/reviews/` or add a file such as `_bmad/custom/team/reviews/end-credits.md`. If Git ignores that folder, register a shared folder with `bmad-customize`.

```markdown
---
name: end-credits
description: Verify screen credits against the approved release sheet.
---

First check names and billing order. Then verify that each credit stays visible for at least two seconds. If only a transcript is available, report timing as unverified.
```

Use `/bmad-review titles.md end-credits` or ask for the lens by name in your own words. A topic alone never selects a lens. You can combine checks or ask for a separate reader where supported.

```text
/bmad-review Run end-credits and then prose on titles.md using release-sheet.md.
```

To suggest a format for an optional report, add `preset: editor-brief` to the lens frontmatter. Choose an [artifact preset](#bmad-artifact) your teammates can access. You can request a different format for one report.

Use `bmad-customize` to add folders with `workflow.lens_folders` or select `markdown` (default), `json` or `both` with `workflow.output_format`. Existing `workflow.lenses` entries override files with the same name. An empty instruction disables that lens. If a matching rule contains an invalid lens or folder, fix the reported setting before using the library. Reviews without a lens can continue. Personal files take priority over team files, then built-ins. The default reader and style guide apply only to the structure and prose lenses.

Facilitate checks its own work. Thorough also uses independent readers when available. To add a specialist review at Standard and Thorough depth, include `skill:bmad-review lenses=structure,prose` in the facilitator's `workflow.doc_standards`. [Amelia's built-in review](../build/build-a-change.md) and [standalone code review](../build/review-a-change.md) have their own settings.

### bmad-customize

Translates plain-English customization requests into team or personal files under `_bmad/custom/` (skill overrides, cross-skill rules, central and module settings, and template extensions), then verifies the merged output. See [Customize BMad](../customize/customize-bmad.md).

### bmad-brainstorming

Facilitates human-led brainstorming sessions starting on the first turn with a named creative technique and one open question, rotating lenses naturally every few exchanges while following favorites into deeper branches. Lets you browse or pick techniques on demand (using your tool's interactive picker or inline visual UI when available) and switch roles smoothly mid-session — from Facilitator (your ideas) to Creative Partner (trading ideas) or Ideate for me (handing your seed and constraints to the agent to drive multi-technique ideation) — plus full session resume.

**Output:** A lean, durable `ideas.md` session log (tracking authorship and constraints, finalized with a clear Final Summary and line-numbered table of contents indexing every section and technique phase for downstream skills), plus an optional bespoke `brainstorm.html` keepsake tailored to both the topic and techniques (with custom visuals, motion, optional Web Audio, and generated illustrations when supported) and an optional standalone `brainstorm-<topic>.md`. See [Clarify the Idea](../clarify/clarify-the-idea.md#generate-or-pressure-test-an-idea).

### bmad-deep-recon

Use Deep Recon to [frame a question](../clarify/clarify-the-idea.md#research-a-decision) or investigate an answer that would be expensive to reconstruct. You can start with an entire repository, book, dataset or market. For caller lists, simple explanations or reconciling two small CSV files, ask your assistant directly.

**Scope.** Deep Recon starts with your purpose and usually asks three or four questions, one at a time. A clear brief can shorten the conversation. A clue that could change the investigation may prompt another question.

Once Deep Recon can recommend a direction, it offers three research questions. One follows the direct approach, one challenges the main assumption and one tests an unexpected possibility. Compare the evidence each needs and review the recommendation. You can approve, redirect or skip ahead. If you only want help framing the question, Deep Recon stops before inspecting sources or writing a report.

**Sources.** Name the sources to use and any limits on access. Deep Recon keeps private details out of live web searches. It offers relevant services listed in `workflow.external_sources`, shows the proposed input and known cost and asks before sending anything.

**Report.** Each investigation saves a self-contained HTML page in `research-<topic>/research-<topic>.html` under the active initiative or output folder. The report links key claims to their sources and separates evidence, assumptions and modeled results. If the folder exists, both names get the same suffix, as in `research-refunds-2/research-refunds-2.html`. To update a report, point to the earlier HTML or Markdown file. The new report explains what changed and leaves the original intact.

**Presentation.** A decision brief opens with the answer, why it matters and what could change it. An explainer may invite a prediction first. For example, an engineer might predict where a retry fails, then step through the calls to check. The report closes with what the findings mean for your original goal. Set [`modules.core-tools.design_system`](./configuration.md) to use an existing brand guide or design system.

**Checks.** Deep Recon checks citations and reopens the report offline at desktop and phone widths. For a calculator, it checks the math independently and tries typical values and limits to see whether the figures and explanations agree.

**Code.** Use the same process for this project, another local checkout or a remote repository. Deep Recon reads the code without running or changing it, cites the revision and identifies local changes separately. A C4 diagram can show the system in context, its containers, components or code. A sequence diagram might better explain a retry.

**Reuse.** For code reports, Deep Recon automatically runs [Distill](#bmad-distill) on the saved HTML. You get a cited Markdown note beside the report. For other research, Deep Recon offers to create the note.

**Unattended runs.** Supply the scope and permissions up front. Deep Recon skips the interview and offers. Request a note explicitly for non-code research. The response is one JSON object with `status`, an `open_questions` array and the saved `report` and `note` paths when available. Missing required scope, access or consent sets the status to `blocked`. A finished run returns `complete`.

**Settings.** Use `bmad-customize` or edit `_bmad/custom/bmad-deep-recon.user.toml` for personal overrides. The team file is `_bmad/custom/bmad-deep-recon.toml`. For example, to keep research in one place across initiatives, use the following settings.

```toml
[workflow]
research_output_path = "{output_folder}/research"
run_folder_pattern = "research-{topic_slug}"
preferred_sources = ["Official release notes", "Primary studies"]
external_sources = ["Offer the team research service for market sizing"]
```

Use `banned_sources` to exclude sources. List services here even if you configured them in the project tooling settings.

**Upgrading.** Remove retired keys from both team and personal overrides.

- Remove `preset`, `subagents`, `subagent_models`, `max_sources_per_round`, `max_depth`, `file_budget` and `history_budget`. Describe limits in your request and set reasoning effort in your session.
- Remove `report_template`, `validation`, `red_team`, `use_workflows`, `doc_standards` and `external_handoffs`. Move any required review or publication steps to `on_complete`. For example, ask for a prose review and approval before sharing the report.

### bmad-forge-idea

Stress-tests an early idea one question at a time using contrasting personas until you can act on it or drop it with confidence.

**Output:** A `forge-report.html` keepsake plus `forge-<slug>.md`. See [Clarify the Idea](../clarify/clarify-the-idea.md#generate-or-pressure-test-an-idea).

### bmad-artifact

Turn a conversation, report or working document into one offline HTML snapshot. Tell BMad who will use it and what they need to understand or do. It reuses what you’ve supplied and asks one question at a time when a missing detail would change the result.

Try `/bmad-artifact Help our dispatchers see when a late delivery needs a call. Use the policy in dispatch.md.`

The same policy could become an interactive exercise for new dispatchers or a one-page explanation of what changed for supervisors. The snapshot labels added interpretations, assumptions and hypothetical examples. If an example exposes a gap in the policy, BMad brings the decision back to you. The source stays intact. Earlier snapshots stay as delivered unless you ask to revise one.

An **artifact preset** saves how to present something. Ask to keep the creative direction, require a particular layout and interactions, or derive a format from an example. Saving the format alone creates no new presentation.

```text
/bmad-artifact Save this as shift-training. Always ask the dispatcher to predict the outcome before revealing the rule. Adapt the layout to the scenario.
```

Try `/bmad-artifact revised-policy.md shift-training` in a new chat. You can also ask which presets are available. Only a named preset supplies instructions. A review lens can suggest one when you request a report.

Artifact sets up Git ignores in `_bmad/custom/personal/artifact-presets/` on the first personal save. Before adding a personal file yourself, check its path with `git check-ignore`. Ask for a team preset to save it in `_bmad/custom/team/artifact-presets/`. If Git ignores that folder, register a shared folder with `bmad-customize`.

Use the preset name as the filename, such as `shift-training.md`, with `name` and `description` in the frontmatter and presentation instructions in the body. Personal presets take priority. If the folder settings are invalid, you can still create an artifact without a preset. Use `bmad-customize` for extra `workflow.preset_folders` or standing `workflow.output_preferences`.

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

Condenses supplied transcripts, threads, PDFs, reports and collections into numbered notes linked to the original passages. The lead states the conclusions and each heading gives a supporting takeaway. Mixed collections bring decisions and outstanding actions to the front of the overview. Distill can flag conflicting claims in the material. To investigate which claims hold up, use [Deep Recon](#bmad-deep-recon). To preserve every word use [Shard Pro](#bmad-shard-pro).

Distill puts important visual evidence into words and cites the original figure. For example, a note can explain which service retries a request even when only the arrows in a diagram show it.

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
