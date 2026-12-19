---
title: "BMad Skill Craft Rules"
when: "Skill craft: disclosure, triggers, scripts, customize"
tags: [craft, progressive-disclosure, description, trigger, scripts, customization, subagents, canon]
related: [toolsmith/shapes, toolsmith/modes-and-approaches, bmad-eval/evals]
---

# BMad Skill Craft Rules

## Progressive disclosure & prose

- Budget what **one run loads**, not total repo bytes. Keep `SKILL.md` focused on what every run needs; move branch-only procedures into flat `references/` loaded on demand (`one level deep` — a reference never loads another).
- Never repeat "when to use" inside the body; cut anything a capable model does unasked; keep one topic per paragraph and one-sentence leads. State concrete actors, conditions, and actions plainly — no LLM slop, coined jargon, gratuitous metaphors, or hollow aphorisms. Every prompt file (`SKILL.md`, `references/`, model-read templates, and agent `customize.toml` persona fields) faces the same bar.
- Apply pragmatic ASD-STE100 clarity inside prompts (active voice naming the actor, direct verbs over nominalizations, concrete bounds over `gracefully`/`as needed`, explicit nouns over ambiguous `it`/`this`) and observable EARS-style triggers (`When`/`While`/`If`) on hard failure rules without forcing `shall` across whole skills. Recommend full EARS + pragmatic ASD-STE100 as the output contract for skills that emit specs, requirements, or policies — never for narrative or creative outputs.

## Descriptions & triggers

- Format: one concise third-person summary sentence + `Use when the user says '...'` with concrete user phrases (or observable context if unprompted); max 1024 chars. Add `Not for <sibling>` only when a sibling collision exists.
- **Agents:** Keep summary short; list phrases for every *internal* capability in `Use when` (skills invoked via menu trigger themselves). Slash-only utilities can set `disable-model-invocation: true`.
- Fix trigger failures by sharpening situations and boundaries, never by pasting failed test queries verbatim.

## Scripts vs. prose

Climb three rungs only as high as the job requires:

1. **Goal-only prose:** For routine file reads, code searches, or repo test runs, state the goal and let the model pick native tools or shell.
2. **Inline 1-line shell command:** When exact flags or output shape prevent drift or wasted turns (`git diff --stat`, `gh pr view --json`, `rg`, `jq`), put the exact one-line command directly in prose with zero script maintenance.
3. **Bundled PEP 723 Python script (`scripts/*.py`):** Bundle a Python 3.11+ script (`--help`, JSON stdout, non-zero exit with reason, `unittest` under `tests/`, zero hardcoded model IDs) only when exact machine transforms, strict cross-machine/CI contracts, large-scale fan-out, or repeated non-trivial helper code beat prose and shell. Never wrap simple CLIs or regex-parse semi-structured prose.

When a skill script reads or writes YAML frontmatter, copy Toolsmith's `frontmatter-template.py` into `scripts/frontmatter.py` unchanged and import sibling `frontmatter`. Run skill scripts via `uv run "{skill-root}/scripts/<name>.py"` and runtime scripts via `uv run "{project-root}/_bmad/scripts/<name>.py"`; never bare `scripts/` or `python3`.

## Customization & subagents

- **`customize.toml`:** Declare only fields actually read in the body (`{workflow.<key>}` / `{agent.<key>}`); avoid boolean feature flags (reserve `[workflow]` booleans for genuine binary execution modes like `interactive` and `orchestrator`, plus per-entry array-of-tables data). `resolve_customization.py` reads layers; `bmad-customize` writes `_bmad/custom/` (only memory agents write their own `[[agent.dominion]]`).
- **Subagents:** Use for context isolation, parallelization, or blind evaluation (`prepass`/index first so the parent does not read every file before delegating), writing strict-format outputs to known paths and providing a no-subagent fallback.
