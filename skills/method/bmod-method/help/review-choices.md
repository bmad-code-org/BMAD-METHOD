---
title: "Review Depth and Choices"
when: "Review depths for bmad-agent-dev and bmad-code-review"
tags: [review, depth, quick, thorough, cross-model, lenses, code-review]
related: [method/validation-skills, method/implementation-skills]
---

# Review Choices

## Built-in review (`bmad-agent-dev`)

- **`thorough` (default):** Fresh-context reviewer subagent(s) scaled to change size, risk, distinct subsystems, and current depth/effort — one fresh reviewer for a focused diff, or parallel reviewers assigned distinct diff-specific angles for large or multi-domain changes. Given pointers only (review protocol, `git diff`, affected callers, `AGENTS.md`, base-branch `REVIEW.md`, raw test output, and the spec/ticket path unread until Pass 2 — no author summary), inspecting the diff cold first before checking the spec and repo standards. Subtle findings are proved with a failing test before adding guards, and fix-round re-reviews stay scoped to the fix diff and prior findings.
- **`quick`:** Inline two-pass review over `git diff` (cold diff check first, then spec and repo standards), skipping anything automated checks already enforce.
- **`cross-model`:** Same scaled fresh-context reviewer(s) dispatched to a second model family when the host supports model selection (falls back cleanly to `thorough`).
- **`none`:** Skips built-in review (throwaway prototypes, or external orchestrators/factories that run `bmad-code-review` or cross-model review loops externally).

## Standalone review (`bmad-code-review`)

- **`thorough` (default):** Multi-lens subagent review (edge cases, verification gaps, and claims/deletion checks) over the diff, plan, and repo standards.
- **`quick`:** Single-lens context-free subagent review over the diff, ticket/plan, and repo standards.
- Verified findings can be applied in-session (`fixes = "apply"`) or emitted as a coding-agent handoff (`fixes = "handoff"`). Set `interactive = false` for bots/CI.

## Another pass & when to stop

- Re-run standalone review on any PR, branch, commit, or `built`/`done` result receipt (or legacy plan) with `bmad-code-review` (supply the ticket, spec/intent file, or receipt so its `quick` and `intent-alignment` lenses check implementation against requirements and acceptance criteria).
- Stop when findings are minor corner cases. Real findings after `max_loops` point to a weak spec or inconsistent repo rules — fix those upstream instead of looping review.
- **Human review and retrospectives:** Use `bmad-walkthrough` for guided human comprehension/sign-off; use `bmad-retrospective` after any session, story, branch, or epic to improve automated checks, `REVIEW.md`, `CONTRIBUTING.md`, and `AGENTS.md` (plus record an epic verdict).
- **Customize:** `bmad-customize` sets defaults per project or user (`review`, `max_loops`, and `extra_review_lenses` on `bmad-agent-dev`; `review`, `fixes`, `interactive`, `handoff_format`, `handoff_delivery`, and `quick_lenses`/`thorough_lenses` on `bmad-code-review`).
