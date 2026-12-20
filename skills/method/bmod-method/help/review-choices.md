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

Routes into dedicated playbooks for pull requests (`mode-pr.md`), local changes/tickets (`mode-change.md`), and existing-code slice or multi-wave repo campaigns (`mode-audit.md`), backed by `stage_review.py` (hooks-disabled detached cleanroom `git worktree` checkouts for cross-branch/PR targets, head-line-numbered diffs, 3-tier ticket resolution ladder, base-pinned `AGENTS.md`/`REVIEW.md`/standards + 1-hop pointer loading, and `churn × LOC` campaign ranking). Uses 3-direction `N+2` DAG traversal, zero-quota evidence bars, existing-code reuse/duplication and related-doc sync checks, `Checked:` coverage gates, recall-first 3-state verification (including live test-gap verification), `[Spec conflict]` routing, and `[Claim]` falsification. Levels act as minimum isolation/rigor floors (authorizing extra cluster, seam, and domain subagents):

- **`low`:** Inline two-pass floor (zero subagents, `+1` DAG neighbors).
- **`medium` (default):** Fresh-context two-pass floor scaled across `clusters[]` with full `N+2` DAG tracing and seam checks on large/audit targets.
- **`high`:** Parallel focused reviewers (`[[workflow.high_lenses]]`: `enclosing-flow`, `cross-file-history`, adaptive `verification-gap`, isolated `intent-alignment`, `standards-and-context`, and adaptive `security-concurrency` plus cluster/seam scaling) + recall-first 3-state verification + deep-dive probes + 1 bounded gap sweep (in triage on `handoff`/zero-action runs, else after interactive choices resolve and any patches pass checks).
- Legacy aliases `quick` (`medium`) and `thorough` (`high`) still work in `workflow.review` and `--set`.
- Verified patches apply locally on active trees (leaving edits uncommitted unless asked to commit, honoring `verify_commands`) or promoted cleanroom worktrees. Interactive PR runs can preview and post comments via `gh pr review`; untrusted forks and unattended cross-branch runs emit a handoff (`fixes = "handoff"`, aliases `no-code`/`read-only`/`report`/`report-only`). Inline `focus on <topic>` reaches all lenses (including cold ones), and `incremental`/`re-review` verifies prior `## Code Review` items. For macro agentic-readiness diagnosis, use Winston (`bmad-agent-architect` `agent-readiness`) or `bmad-project-context`.

## Another pass & when to stop

- Re-run standalone review on any PR, branch, commit, file audit, or `built`/`done` result file (or legacy plan) with `bmad-code-review` (supply the ticket, spec/intent file, or result file so non-cold passes check traced IDs and acceptance criteria).
- Stop when findings are minor corner cases. Persistent defects after a verified fix pass point to a weak spec or inconsistent repo rules — fix those upstream instead of looping review.
- **Human review and retrospectives:** Use `bmad-walkthrough` for guided human comprehension/sign-off; use `bmad-retrospective` after any session, story, branch, or epic to improve automated checks, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`, and `AGENTS.md` (plus record an epic verdict).
- **Customize:** `bmad-customize` sets defaults per project or user (`review`, `review_model`, `review_levels`, `extra_review_lenses`, `verify_commands`, plus `orchestrator` on `bmad-agent-dev`, and `medium_lenses`, `high_lenses`, `fixes`, `interactive`, `handoff_format`, `handoff_delivery` on `bmad-code-review`). Both skills apply `extra_review_lenses` to non-cold passes while keeping cold angles (and `bmad-code-review`'s `intent-alignment`) spec-blind; `medium_lenses` and `high_lenses` let teams disable individual lenses or add external CLI reviewers by `id`.
