---
title: "Deprecated bmad-build-auto"
when: "Legacy bmad-loop alias only (use bmad-agent-dev auto)"
tags: [deprecated, legacy-alias, bmad-build-auto]
related: [method/implementation-skills, method/review-choices, method/multi-engineer-teams]
---

# Legacy Unattended Builds (Deprecated `bmad-build-auto`)

`bmad-build-auto` is a deprecated compatibility alias preserving the legacy `bmad-loop` single-ticket contract for existing factories and unattended loop harnesses. For new factories or direct runs, use `bmad-agent-dev` (`interactive=false` / `auto` for unattended runs, default `interactive=true` for direct work).

## Preconditions & fit

- **Use when:** Maintaining an existing orchestrator or `bmad-loop` harness that parses the legacy `bmad-build-auto` output contract (patterns settled, stories clearly specified, subagents available, clean git working tree).
- **Avoid when:** Building a new factory, interacting directly, or working on foundational/ambiguous stories (use `bmad-agent-dev` instead).

## Status lifecycle & halts

| Plan `status` | Resume behavior |
|---|---|
| `draft` | Plans. |
| `ready-for-dev` / `in-progress` | Implements (`"Halt after planning"` stops at `ready-for-dev`). |
| `in-review` | Reviews. |
| `built` / `done` | A follow-up keeps the handoff if code is unchanged. Accepted plans stay `done`. On reopen, review reconsiders findings deferred only because the plan was accepted. |
| `blocked` | Halts immediately; inspect `blocked_reason` / `Auto Run Result`, fix cause, then reset via `tickets.py mark <ref> <status>` before retrying. |

- **Intent-gap halt:** Saves a patch beside the plan and reverts code. Apply patch and mark `in-review` if intent matches, or fix the ticket and restart.
- **Post-run checks:** Inspect `status` (`built` awaits human/orchestrator `done`), `followup_review_recommended`, `risk`, and `deferred` frontmatter. Commit is local only. Run `bmad-retrospective` once all epic tickets finish.
