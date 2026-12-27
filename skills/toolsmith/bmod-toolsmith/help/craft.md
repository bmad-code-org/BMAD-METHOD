---
title: "BMad Skill Craft Rules"
when: "Skill craft: disclosure, triggers, scripts, customize"
tags: [craft, progressive-disclosure, description, trigger, scripts, customization, subagents, canon]
related: [toolsmith/shapes, toolsmith/modes-and-approaches, bmad-eval/evals]
---

# BMad Skill Craft Rules

## Progressive disclosure & prose

- Ask what you would build today. Keep what helps a real consumer and give the model room to adapt. Check dependencies before removing existing steps, scripts or settings.
- Budget what one run loads. Keep shared instructions in `SKILL.md` and load branch guidance on demand.
- Preserve required sources, output shape, consent, recovery and stop conditions. Measure uncertain improvements on a real decision and a boundary case. Treat sentence count and voice as editorial choices.
- Explain surprising constraints. Order dependent actions. Use the user’s domain language and examples that teach a meaningful distinction.

## Descriptions & triggers

- Format: one concise third-person summary sentence + `Use when the user says '...'` with concrete user phrases (or observable context if unprompted); max 1024 chars. Add `Not for <sibling>` only when a sibling collision exists.
- Name the agent and its distinctive capabilities. Try natural requests and nearby requests that should reach other skills.
- Fix trigger failures by sharpening situations and boundaries, never by pasting failed test queries verbatim.

## Scripts vs. prose

The model can choose native tools or write temporary code for the input at hand. Supply an inline command when exact flags matter. Before shipping a helper, ask what would fail without it. When reviewing one, trace other callers and test the simpler approach if the tradeoff is unclear.

When a skill script reads or writes YAML frontmatter, copy Toolsmith's `frontmatter-template.py` into `scripts/frontmatter.py` unchanged and import sibling `frontmatter`. Run skill scripts via `uv run "{skill-root}/scripts/<name>.py"` and runtime scripts via `uv run "{project-root}/_bmad/scripts/<name>.py"`; never bare `scripts/` or `python3`.

## Customization & subagents

- **`customize.toml`:** Declare only fields actually read in the body (`{workflow.<key>}` / `{agent.<key>}`); avoid boolean feature flags (reserve `[workflow]` booleans for genuine binary execution modes like `interactive` and `orchestrator`, plus per-entry array-of-tables data). `resolve_customization.py` reads layers; `bmad-customize` writes `_bmad/custom/` (only memory agents write their own `[[agent.dominion]]`).
- **Subagents:** Use for context isolation, parallelization, or blind evaluation (`prepass`/index first so the parent does not read every file before delegating), writing strict-format outputs to known paths and providing a no-subagent fallback.
