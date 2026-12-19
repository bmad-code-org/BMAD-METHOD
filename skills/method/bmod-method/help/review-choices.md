---
title: "Review Depth and Choices"
when: "Review depths for bmad-agent-dev and bmad-code-review"
tags: [review, depth, effort, none, low, medium, high, quick, thorough, review-model, lenses, code-review]
related: [method/validation-skills, method/implementation-skills]
---

# Review Choices

## Built-in review (`bmad-agent-dev`)

All active levels in `[[workflow.review_levels]]` stay selectable per run or mid-session; `workflow.review` sets the default (`medium`), and teams can override levels by `code`, disable a level (`prompt = ""`), or add new levels (such as `xhigh`):

- **`none`:** Skips built-in review (throwaway prototypes, or external orchestrators that run `bmad-code-review` separately).
- **`low`:** Fast inline two-pass diff review with zero subagents (light fixes, or hosts without nested subagents; in `ORCHESTRATE`, delegates to one lightweight read-only subagent so diffs stay out of parent context).
- **`medium` (default):** Scales fresh-context reviewer subagent(s) to diff size and risk — cold code check first, then spec and repo standards, followed by one verified fix pass. Best default for everyday stories and features.
- **`high`:** 4 parallel focused reviewers (2 cold + 2 contract/verification), 3-state verification (`CONFIRMED`/`PLAUSIBLE`/`REFUTED`), one verified fix pass, and 1 post-fix fresh gap sweep; material unresolved `PLAUSIBLE` risks surface without blocking once checks and confirmed defects are clean. On multi-item `ORCHESTRATE` runs, gates each item before merge plus one whole-branch review. Choose for high-risk, security-sensitive, or multi-domain changes.
- **Reviewer model or dispatch target (`workflow.review_model` / per-level `model`):** Optional override for subagent review levels (`medium`, `high`, or custom levels; empty uses default host subagents on the session model, and a level's own `model` overrides `review_model` with clean fallback if unavailable). Pairing `high` with a faster model preserves recall while cutting wall time and cost.

## Standalone review (`bmad-code-review`)

- **`thorough` (default):** Multi-lens subagent review (edge cases, verification gaps, and claims/deletion checks) over the diff, plan, and repo standards.
- **`quick`:** Single-lens context-free subagent review over the diff, ticket/plan, and repo standards.
- Verified findings can be applied in-session (`fixes = "apply"`) or emitted as a coding-agent handoff (`fixes = "handoff"`). Set `interactive = false` for bots/CI.

## Another pass & when to stop

- Re-run standalone review on any PR, branch, commit, or `built`/`done` result file (or legacy plan) with `bmad-code-review` (supply the ticket, spec/intent file, or result file so its `quick` and `intent-alignment` lenses check implementation against requirements and acceptance criteria).
- Stop when findings are minor corner cases. Persistent defects after a verified fix pass point to a weak spec or inconsistent repo rules — fix those upstream instead of looping review.
- **Human review and retrospectives:** Use `bmad-walkthrough` for guided human comprehension/sign-off; use `bmad-retrospective` after any session, story, branch, or epic to improve automated checks, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`, and `AGENTS.md` (plus record an epic verdict).
- **Customize:** `bmad-customize` sets defaults per project or user (`review`, `review_model`, `review_levels`, `orchestrator`, and `extra_review_lenses` — applied to non-cold passes while keeping `high`'s two cold angles spec-blind — on `bmad-agent-dev`; `review`, `fixes`, `interactive`, `handoff_format`, `handoff_delivery`, and `quick_lenses`/`thorough_lenses` on `bmad-code-review`).
