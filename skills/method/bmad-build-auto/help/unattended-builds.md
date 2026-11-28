---
title: "Unattended Builds with bmad-build-auto"
when: "Building a custom factory or loop harness (like bmad-loop)"
tags: [build-auto, unattended, automation, blocked, loop, retry, intent-gap]
related: [method/implementation-skills, method/review-choices, method/multi-engineer-teams]
---

# Unattended Builds with `bmad-build-auto`

`bmad-build-auto` is an internal single-ticket worker for teams building their own custom factory or unattended loop harness (similar to `bmad-loop`). It is **not recommended for direct interactive invocation** — use `bmad-build` instead.

## Preconditions & fit

- **Use when:** Driving headless single-ticket runs from a custom orchestrator or loop harness when patterns are settled, stories are clearly specified, subagents are available, and the git working tree is clean.
- **Avoid when:** A human is interacting directly or the story is foundational/ambiguous (`bmad-build` handles all direct user builds).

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
