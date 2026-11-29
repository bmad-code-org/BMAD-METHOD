---
title: "Validation Skills in Detail"
when: "code-review vs walkthrough vs qa e2e tests vs ux-audit vs retro"
tags: [validation, code-review, walkthrough, e2e-tests, retrospective, ux-audit, usability]
related: [method/review-choices, method/implementation-skills, method/artifact-lifetime, bmad-agent-ux-designer/ux-designer]
---

# Validation Skills in Detail

| Reviewer | Scope | Who drives | Fixes |
|---|---|---|---|
| Review inside `bmad-build` | The change just built | Agents | Clear findings itself |
| `bmad-code-review` | Any PR, branch, commit, or `in-review`/`done` ticket | Agents | What user chooses |
| `bmad-walkthrough` | Commit, PR, file, or directory (intent → broad → detail) | Human, guided | Nothing unless asked |
| Sally (`ux-audit`) | Existing UI, prototype, or frontend codebase | Sally (UX Designer) | Bounded fix slices for `bmad-build` / Sofia |
| `bmad-retrospective` | Whole finished epic folder against `Done when` | Agents | Proposes action items & ADRs |

## When to use each

- **`bmad-code-review`:** Use on non-`bmad-build` code, PRs/branches, after material fixes, or on `done` plans. Skip immediately after a `thorough` `bmad-build` review (same four lenses). Appends dated findings to the plan's `## Code Review` section without changing `status`.
- **`bmad-walkthrough`:** Use when a human must understand and sign off on unfamiliar code or someone else's PR; writes `walkthrough-<slug>/`.
- **`bmad-qa-generate-e2e-tests`:** Adds API/E2E tests for existing features using the project's test harness (never loosens assertions; keeps bug-exposing tests as known failures). For unit tests during active coding, use `bmad-build`; for risk-based test strategy, recommend an installed Test Architect module if present.
- **Sally (`ux-audit`):** Use when an existing UI, prototype, or frontend feels clunky or drifts from `DESIGN.md` / `EXPERIENCE.md`. Scores visual hierarchy, anti-slop craft, missing edge states, responsive/keyboard checks, and optional 3–5 goal-based usability tasks into bounded `bmad-build` fix slices.
- **`bmad-retrospective`:** Run once every epic ticket is `built`, `done`, or `dropped` (especially after unattended runs). Flags cross-story drift, duplication, and spec-vs-built gaps, writes `epic-<slug>-retrospective.md` + user-approved `adr-<slug>.md` files, and marks nothing `done` (Sofia closes the epic afterward).
