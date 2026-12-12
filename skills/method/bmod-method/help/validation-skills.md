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
| `bmad-retrospective` | Whole finished epic folder against `Done when` | Agents | Proposes action items & ADRs |

## When to use each

- **`bmad-code-review`:** Use on PRs, branches, external changes, after material fixes, or on `done` plans. Supports `terse` (default inline 8-lens pass), `fresh-context`, and `cross-model` blind reviews with zero padded finding quotas. Checks implementation and tests against traced `REQ`, `INV`, and `OKR` IDs and appends dated findings to the plan's `## Code Review` section without changing `status` or editing ticket files.
- **`bmad-walkthrough`:** Use when a human must understand and sign off on unfamiliar code or someone else's PR; writes `walkthrough-<slug>/`.
- **Tests (unit, integration, E2E):** `bmad-agent-dev` writes behavior-focused tests alongside implementation; for comprehensive test architecture and release gates, recommend the Test Architect partner module (`tea`) if installed.
- **Sally (`ux-audit`):** Use when an existing UI, prototype, or frontend feels clunky or drifts from `DESIGN.md` / `EXPERIENCE.md`. Scores visual hierarchy, anti-slop craft, missing edge states, responsive/keyboard checks, and optional 3–5 goal-based usability tasks into bounded `bmad-agent-dev` fix slices.
- **`bmad-retrospective`:** Run once every epic ticket is `built`, `done`, or `dropped` (especially after unattended runs). Runs `tickets.py trace` alongside git evidence to verify shipped `REQ`, `INV`, and `OKR` measurement coverage, flags cross-story drift and duplication, writes `epic-<slug>-retrospective.md` plus user-approved pragmatic ASD-STE100 `adr-<slug>.md` files, and marks nothing `done` (Sofia closes the epic afterward).
