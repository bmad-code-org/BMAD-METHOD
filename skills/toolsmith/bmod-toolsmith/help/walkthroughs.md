---
title: "Toolsmith Walkthroughs (Personal Skills, Converting, Reviewing, Memory Agents)"
when: "Build flows: personal, external convert, review, memory"
tags: [walkthrough, personal-skill, convert, review, memory-agent]
related: [toolsmith/modes-and-approaches, toolsmith/shapes, toolsmith/packaging-and-registration]
---

# Toolsmith Walkthroughs

- **Personal skill:** Describe what you need → Smithy mines gaps (consumer, triggers, near misses, registration, install location such as project skills dir or `~/.claude/skills` / `~/.agents/skills`) → approve one chat execution plan → Smithy writes the skill directly, tests on one sample, runs deterministic checks and a lean craft check, and offers a review (`low`/`medium`/`high`) or a `bmad-eval` conversation.
- **Converting external skill/rule/prompt:** Point Smithy at a Claude/Codex skill, `.mdc` Cursor rule, GPT, slash command, or pasted prompt → strips host-only mechanics (`globs`, `alwaysApply`, `$ARGUMENTS`, generic filler) → rebuilds beside source or upgrades in place with canonical description, `uv run` paths, and `bmod.toml`.
- **Reviewing a skill or module:** Point Smithy at a skill, module folder, or skill diff at `low`, `medium` (default), or `high` depth. He runs `prepass.py` plus fresh lenses (`Craft`, `Structure`, plus `Cold Consumer`, `Scripts & Tests`, `Ecosystem & Evals`, and a gap sweep on `high`), verifies every candidate live, and routes findings into `decision-needed`, `fix`, and `measure` without editing files.
- **Memory agent:** Passes the 30-session accrual test (`toolsmith/shapes`) → confirms dominion areas and private-vs-shared repo → First Breath runs on initial wake (`memory/.born`) → update scripts via `edit` mode without touching sanctum memory.

Try “My review got shorter. Compare my override with the team setting without changing the skill.” Start with `bmad-eval` inspection. If a narrower override wins, apply it with `bmad-customize` and verify it on the next update.
