---
title: "Review Depth and Choices"
when: "bmad-agent-dev (quick/thorough/none) and bmad-code-review (terse/fresh-context/cross-model) depths"
tags: [review, depth, quick, thorough, terse, fresh-context, cross-model, lenses, code-review, walkthrough, customize, hooks]
related: [method/validation-skills, method/implementation-skills]
---

# Review Choices

## Built-in review (`bmad-agent-dev`)

- **`quick` (default):** Inline adversarial 8-lens pass against `git diff`, skipping anything linters already enforce. Zero subagents, zero padded finding quotas ("an adequate change needs no findings").
- **`thorough`:** One fresh-context blind reviewer subagent given pointers only (`git diff`, named caller files, ticket/plan contract — no author summary) for large or high-stakes diffs.
- **`none`:** Skips built-in review (throwaway prototypes, or external orchestrators/factories that run `bmad-code-review` or cross-model review loops externally).

## Standalone review (`bmad-code-review`)

- **`terse` (default):** Inline 8-lens pass against `git diff`, callers, and advisories with zero subagents and zero padded finding quotas.
- **`fresh-context`:** One blind reviewer subagent given pointers only (`git diff`, named caller files, ticket/plan contract — no author summary).
- **`cross-model`:** Same blind pointer-only review dispatched to a second model family when available.
- Verified in-scope defects are fixed now; genuine out-of-scope pre-existing bugs appear as 1-line `Follow-ups:` bullets in the summary or `## Code Review` block.

## Another pass & when to stop

- Re-run standalone review on any PR, branch, commit, or `built`/`done` plan with `bmad-code-review` (supply the ticket/plan/intent so it separates spec/contract bugs from code standards).
- Stop when findings are minor corner cases. Real findings after `max_loops` point to a weak spec or inconsistent repo rules — fix those upstream instead of looping review.
- **Lifecycle hooks:** Pair review with `_bmad/custom/hooks.toml` (via `bmad-customize`) so ticket status, plan invariants, and verbatim AC proof are verified deterministically at `Stop` before review starts.
- **Human review:** Use `bmad-walkthrough` for guided human comprehension/sign-off; `bmad-retrospective` runs whole-epic review at epic end.
- **Customize:** `bmad-customize` sets default `review`, `max_loops`, `extra_review_lenses`, `fixes`, `presentation`, and hook profiles per project or user.
