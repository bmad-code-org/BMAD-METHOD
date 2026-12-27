---
title: "Toolsmith Walkthroughs (Personal Skills, Converting, Reviewing, Memory Agents)"
when: "Build flows: personal, external convert, review, memory"
tags: [walkthrough, personal-skill, convert, review, memory-agent]
related: [toolsmith/modes-and-approaches, toolsmith/shapes, toolsmith/packaging-and-registration]
---

# Toolsmith Walkthroughs

- **Personal skill:** Describe a job and a costly mistake. Smithy checks existing work and tests the result with the project rules and skills you rely on.
- **Shared skill:** Smithy recommends a cleanroom so a fresh install reveals anything that only works in your project. If the audience is unclear, he asks who will use the skill and explains why.
- **Converting a skill or prompt:** Point Smithy at the original. He traces how it works and rebuilds beside it by default. Ask for improvements too if you want him to research alternatives.
- **Reviewing a skill or module:** Point Smithy at a skill, module folder, or skill diff at `low`, `medium` (default), or `high` depth. He runs `prepass.py` plus fresh lenses (`Craft`, `Structure`, plus `Cold Consumer`, `Scripts & Tests`, `Ecosystem & Evals`, and a gap sweep on `high`), verifies every candidate live, and routes findings into `decision-needed`, `fix`, and `measure` without editing files.
- **Memory agent:** Identify what should carry across sessions and who owns it. First Breath checks privacy and asks permission before saving or resuming setup. Use `edit` to update scripts while preserving memory.

Try “My review got shorter. Compare my override with the team setting without changing the skill.” Start with `bmad-eval` inspection. If a narrower override wins, apply it with `bmad-customize` and verify it on the next update.
