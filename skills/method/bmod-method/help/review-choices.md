---
title: "Review Depth and Choices"
when: "Review depths for bmad-agent-dev and bmad-code-review"
tags: [review, depth, quick, thorough, cross-model, lenses, code-review]
related: [method/validation-skills, method/implementation-skills]
---

# Review Choices

## Built-in review (`bmad-agent-dev`)

- **`thorough` (default):** One fresh-context blind reviewer subagent given pointers only (`review-lenses.md` path, `git diff`, named caller files, ticket/plan contract, `AGENTS.md`, base-branch `REVIEW.md`, raw test output — no author summary or paraphrased diff).
- **`quick`:** Inline review against `git diff` across Spec and Standards lenses (including bounded dead-code/simplicity checks), skipping anything linters already enforce.
- **`cross-model`:** Same blind pointer-only reviewer dispatched to a second model family when the host supports model selection (falls back cleanly to `thorough`).
- **`none`:** Skips built-in review (throwaway prototypes, or external orchestrators/factories that run `bmad-code-review` or cross-model review loops externally).

## Standalone review (`bmad-code-review`)

- **`thorough` (default):** Multi-lens subagent review (edge cases, verification gaps, and claims/deletion checks) over the diff, plan, and repo standards.
- **`quick`:** Single-lens context-free subagent review over the diff, ticket/plan, and repo standards.
- Verified findings can be applied in-session (`fixes = "apply"`) or emitted as a coding-agent handoff (`fixes = "handoff"`). Set `interactive = false` for bots/CI.

## Another pass & when to stop

- Re-run standalone review on any PR, branch, commit, or `built`/`done` plan with `bmad-code-review` (supply the ticket/plan/intent so it separates spec/contract bugs from code standards).
- Stop when findings are minor corner cases. Real findings after `max_loops` point to a weak spec or inconsistent repo rules — fix those upstream instead of looping review.
- **Lifecycle hooks:** Pair standalone review with opt-in `_bmad/custom/hooks.toml` checks (via `bmad-customize`) so ticket status, plan invariants, and verbatim AC proof are verified at `Stop` when the build turn ends, before standalone review or merge.
- **Human review and retrospectives:** Use `bmad-walkthrough` for guided human comprehension/sign-off; use `bmad-retrospective` after any session, story, branch, or epic to improve automated checks, `REVIEW.md`, `CONTRIBUTING.md`, and `AGENTS.md` (plus record an epic verdict).
- **Customize:** `bmad-customize` sets default `review`, `max_loops`, `extra_review_lenses`, `fixes`, `presentation`, and hook profiles per project or user.
