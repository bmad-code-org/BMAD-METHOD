---
title: "Review Depth and Choices"
when: "Review depths for bmad-agent-dev and bmad-code-review"
tags: [review, depth, effort, none, low, medium, high, quick, thorough, review-model, lenses, code-review]
related: [method/validation-skills, method/implementation-skills]
---

# Review Choices

## Built-in review (`bmad-agent-dev`)

All active levels in `[[workflow.review_levels]]` stay selectable per run or mid-session; `workflow.review` sets the default (`medium`), and teams can override levels by `code`, disable a level (`prompt = ""`), or add new levels (such as `xhigh`):

- **`none`:** Skips built-in review (throwaway prototypes, or external orchestrators/factories that run `bmad-code-review` or external review loops).
- **`low`:** Inline two-pass review over `git diff` with zero subagents (cold diff check first, then spec and repo standards), skipping anything automated checks already enforce.
- **`medium` (default):** Fresh-context reviewer subagent(s) scaled to change size, risk, distinct subsystems, and current depth/effort — one fresh reviewer for a focused diff, or parallel reviewers assigned distinct diff-specific angles for large or multi-domain changes. Given only file paths and git refs (review protocol, `baseline_revision` diff, affected callers, `AGENTS.md`, `REVIEW.md` if present, verification results, and the spec/ticket path unread until Pass 2 — no author summary), inspecting the diff cold first before checking the spec and repo standards. Confirmed findings are fixed in one pass with regression tests and re-verified.
- **`high`:** 4 parallel fresh focused reviewers (`Enclosing-Function & Control-Flow` and `Removed-Behavior & Cross-File Callers/Callees` run cold; `Verification & Test Gaps` and `Spec/Contract & Standards` run with contract/test context) + recall-first 3-state verification (`CONFIRMED`/`PLAUSIBLE`/`REFUTED`) + one verified fix pass ensuring checks pass + 1 post-fix fresh gap sweep over the final diff (no padding).
- **Reviewer model or dispatch target (`workflow.review_model` / per-level `model`):** Optional override for subagent reviews (empty `""` default uses default host subagents on the current session model). Enter any model name, alias, family, or runtime/CLI target (a level's own `model` overrides `workflow.review_model`; falls back cleanly to default host subagents with a note if unavailable). Pairing `high` (or `ORCHESTRATE` with `high`) with a faster model keeps 4-angle + gap-sweep recall while avoiding long wall times and higher token cost.

## Standalone review (`bmad-code-review`)

- **`thorough` (default):** Multi-lens subagent review (edge cases, verification gaps, and claims/deletion checks) over the diff, plan, and repo standards.
- **`quick`:** Single-lens context-free subagent review over the diff, ticket/plan, and repo standards.
- Verified findings can be applied in-session (`fixes = "apply"`) or emitted as a coding-agent handoff (`fixes = "handoff"`). Set `interactive = false` for bots/CI.

## Another pass & when to stop

- Re-run standalone review on any PR, branch, commit, or `built`/`done` result receipt (or legacy plan) with `bmad-code-review` (supply the ticket, spec/intent file, or receipt so its `quick` and `intent-alignment` lenses check implementation against requirements and acceptance criteria).
- Stop when findings are minor corner cases. Persistent defects after a verified fix pass point to a weak spec or inconsistent repo rules — fix those upstream instead of looping review.
- **Human review and retrospectives:** Use `bmad-walkthrough` for guided human comprehension/sign-off; use `bmad-retrospective` after any session, story, branch, or epic to improve automated checks, `REVIEW.md`, `CONTRIBUTING.md`, and `AGENTS.md` (plus record an epic verdict).
- **Customize:** `bmad-customize` sets defaults per project or user (`review`, `review_model`, `review_levels`, `orchestrator`, and `extra_review_lenses` on `bmad-agent-dev`; `review`, `fixes`, `interactive`, `handoff_format`, `handoff_delivery`, and `quick_lenses`/`thorough_lenses` on `bmad-code-review`).
