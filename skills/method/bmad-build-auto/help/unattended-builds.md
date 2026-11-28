---
title: "Unattended Builds with bmad-build-auto"
when: "Unattended runs, resume rules, halts, checks"
tags: [build-auto, unattended, automation, blocked, loop, retry, intent-gap]
related: [method/implementation-skills, method/review-choices, method/multi-engineer-teams]
---

# Unattended Builds with `bmad-build-auto`

`bmad-build-auto` plans, implements, and reviews **one** named ticket (or approved `prototype-plan` / intent) non-interactively, never asking questions and never picking its own next ticket.

## Preconditions & fit

- **Use when:** Decisions and patterns are settled, stories are clearly specified, subagents are available, the git working tree is clean on the right branch, and a human/orchestrator reviews outputs.
- **Avoid when:** A human is present for interactive work or the story is foundational/ambiguous (`bmad-build` instead).

## Status lifecycle & halts

| Plan `status` | Resume behavior |
|---|---|
| `draft` | Plans. |
| `ready-for-dev` / `in-progress` | Implements (`"Halt after planning"` stops at `ready-for-dev`). |
| `in-review` | Reviews. |
| `built` / `done` | Runs a fresh follow-up review pass. |
| `blocked` | Halts immediately; inspect `blocked_reason` / `Auto Run Result`, fix cause, then reset via `tickets.py mark <ref> <status>` before retrying. |

- **Intent-gap halt:** Saves a patch beside the plan and reverts code. Apply patch and mark `in-review` if intent matches, or fix the ticket and restart.
- **Post-run checks:** Inspect `status` (`built` awaits human/orchestrator `done`), `followup_review_recommended`, `risk`, and `deferred` frontmatter. Commit is local only. Run `bmad-retrospective` once all epic tickets finish.
