---
title: "Validation Skills in Detail"
when: "code-review vs walkthrough vs ux-audit vs retrospective"
tags: [validation, code-review, walkthrough, retrospective, ux-audit, usability, testing]
related: [method/review-choices, method/implementation-skills, method/artifact-lifetime, bmad-agent-ux-designer/ux-designer]
---

# Validation Skills in Detail

| Reviewer | Scope | Who drives | Fixes |
|---|---|---|---|
| Review inside `bmad-agent-dev` | The change just built | Amelia | Verified in-scope findings itself |
| `bmad-code-review` | Any PR, branch, commit, or `in-review`/`done` ticket | Agent | Per `fixes` (`prompt`, `apply`, `handoff`, `report`) |
| `bmad-walkthrough` | Commit, PR, file, or directory (intent → broad → detail) | Human, guided | Nothing unless asked |
| Sally (`ux-audit`) | Existing UI, prototype, or frontend codebase | Sally (UX Designer) | Bounded fix slices for `bmad-agent-dev` / Sofia |
| `bmad-retrospective` | Any session, story, branch, epic, or project | Agents | User-approved check/doc/pruning updates; compact epic verdict |

## When to use each

- **`bmad-code-review`:** Use on PRs, branches, external changes, after material fixes, or on `done` plans. Supports `quick` (default inline 8-lens pass), `thorough` (one fresh-context blind reviewer subagent), and `cross-model` blind reviews with zero padded finding quotas. Reads `AGENTS.md` and base-branch `REVIEW.md`, checks implementation and tests against traced `REQ`, `INV`, and `OKR` IDs, and appends dated findings to the plan's `## Code Review` section when applying fixes (leaving files untouched on `fixes=report|handoff`) without changing `status` or editing ticket files.
- **`bmad-walkthrough`:** Use when a human must understand and sign off on unfamiliar code or someone else's PR; writes `walkthrough-<slug>/`.
- **Tests (unit, integration, E2E):** `bmad-agent-dev` writes behavior-focused tests alongside implementation and provides `TEST` for black-box API/UI E2E tests (run twice with zero retries and 3-way failure classification); for comprehensive test architecture and release gates, recommend the Test Architect partner module (`tea`) if installed.
- **Sally (`ux-audit`):** Use when an existing UI, prototype, or frontend feels clunky or drifts from `DESIGN.md` / `EXPERIENCE.md`. Scores visual hierarchy, anti-slop craft, missing edge states, responsive/keyboard checks, and optional 3–5 goal-based usability tasks into bounded `bmad-agent-dev` fix slices.
- **`bmad-retrospective`:** Scope-agnostic agent-environment retrospective for any session, story, branch/PR, epic, or project (with or without git or `tickets.toml`). Mines real session logs, build plans, `## Code Review` blocks, blockers, and VCS history across five ranked anti-bloat lenses (automated checks first, `REVIEW.md` vs `AGENTS.md`/`CONTRIBUTING.md`, pruning stale/ignored rules, navigation pointers, tool economy and info access), applying only user-approved diffs (never refactoring production code or writing ADRs). For a `tickets.toml` epic (or `-H <epic>`), checks `tickets.py status`, writes compact `epic-<slug>-retrospective.md` with frontmatter `verdict` (`pending_tickets` forces `rejected`), and marks nothing `done` (Sofia closes the epic afterward).
