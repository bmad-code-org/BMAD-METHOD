---
title: "Review Depth and Choices"
when: "bmad-agent-dev (quick/thorough/none) and bmad-code-review (quick/thorough/cross-model) depths"
tags: [review, depth, quick, thorough, cross-model, lenses, code-review, walkthrough, customize, hooks]
related: [method/validation-skills, method/implementation-skills]
---

# Review Choices

## Built-in review (`bmad-agent-dev`)

- **`quick` (default):** Inline adversarial 8-lens pass against `git diff`, skipping anything linters already enforce. Zero subagents, zero padded finding quotas ("an adequate change needs no findings").
- **`thorough`:** One fresh-context blind reviewer subagent given pointers only (`git diff`, named caller files, ticket/plan contract — no author summary) for large or high-stakes diffs.
- **`none`:** Skips built-in review (throwaway prototypes, or external orchestrators/factories that run `bmad-code-review` or cross-model review loops externally).

## Standalone review (`bmad-code-review`)

- **`quick` (default):** Inline 8-lens pass against `git diff`, callers, `AGENTS.md`, base-branch `REVIEW.md`, and advisories with zero subagents and zero padded finding quotas.
- **`thorough`:** One blind fresh-context reviewer subagent given pointers only (`git diff`, named caller files, `AGENTS.md` and base-branch `REVIEW.md`, ticket/plan contract — no author summary).
- **`cross-model`:** Same blind pointer-only review dispatched to a second model family when available.
- Verified in-scope defects are fixed when `fixes` allows edits; `fixes=report` and `fixes=handoff` stay read-only. Genuine out-of-scope pre-existing bugs appear as 1-line `Follow-ups:` bullets in the summary or `## Code Review` block.

## Another pass & when to stop

- Re-run standalone review on any PR, branch, commit, or `built`/`done` plan with `bmad-code-review` (supply the ticket/plan/intent so it separates spec/contract bugs from code standards).
- Stop when findings are minor corner cases. Real findings after `max_loops` point to a weak spec or inconsistent repo rules — fix those upstream instead of looping review.
- **Lifecycle hooks:** Pair standalone review with opt-in `_bmad/custom/hooks.toml` checks (via `bmad-customize`) so ticket status, plan invariants, and verbatim AC proof are verified at `Stop` when the build turn ends, before standalone review or merge.
- **Human review and retrospectives:** Use `bmad-walkthrough` for guided human comprehension/sign-off; use `bmad-retrospective` after any session, story, branch, or epic to improve automated checks, `REVIEW.md`, `CONTRIBUTING.md`, and `AGENTS.md` (plus record an epic verdict).
- **Customize:** `bmad-customize` sets default `review`, `max_loops`, `extra_review_lenses`, `fixes`, `presentation`, and hook profiles per project or user.
