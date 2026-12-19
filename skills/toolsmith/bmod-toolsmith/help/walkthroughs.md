---
title: "Toolsmith Walkthroughs (Personal Skills, Converting, Reviewing, Memory Agents)"
when: "Build flows: personal, external convert, review, memory"
tags: [walkthrough, personal-skill, convert, review, memory-agent]
related: [toolsmith/modes-and-approaches, toolsmith/shapes, toolsmith/packaging-and-registration]
---

# Toolsmith Walkthroughs

- **Personal skill:** Describe what you need → Smithy mines gaps (consumer, triggers, near misses, registration, install location such as project skills dir or `~/.claude/skills` / `~/.agents/skills`) → approve one chat execution plan → Smithy writes the skill directly, tests on one sample, runs deterministic checks and a lean craft check, and offers a two-lens review or a `bmad-eval` conversation.
- **Converting external skill/rule/prompt:** Point Smithy at a Claude/Codex skill, `.mdc` Cursor rule, GPT, slash command, or pasted prompt → strips host-only mechanics (`globs`, `alwaysApply`, `$ARGUMENTS`, generic filler) → rebuilds beside source or upgrades in place with canonical description, `uv run` paths, and `bmod.toml`.
- **Reviewing a skill:** Point Smithy at any folder → runs `prepass.py` + 2 parallel lenses (**Craft** and **Structure**) → emits severity-ordered findings in chat + report without editing anything → apply via `edit` or `cut` mode (and `bmad-eval` in variant mode to verify cuts).
- **Memory agent:** Passes the 30-session accrual test (`toolsmith/shapes`) → confirms dominion areas and private-vs-shared repo → First Breath runs on initial wake (`memory/.born`) → update scripts via `edit` mode without touching sanctum memory.
