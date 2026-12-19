---
title: "Validation Skills in Detail"
when: "code-review vs walkthrough vs ux-audit vs retrospective"
tags: [validation, code-review, walkthrough, retrospective, ux-audit, usability, testing]
related: [method/review-choices, method/implementation-skills, method/artifact-lifetime, bmad-agent-ux-designer/ux-designer]
---

# Validation Skills in Detail

| Reviewer | Scope | Who drives | Fixes |
|---|---|---|---|
| Review inside `bmad-agent-dev` | The change just built (`none`/`low`/`medium`/`high`) | Amelia | Verified in-scope findings itself (or delegated fix worker in `ORCHESTRATE`) |
| `bmad-code-review` | Any PR, branch, commit, or `built`/`done` ticket | Agent | Per `fixes` (`apply`, `handoff`) |
| `bmad-walkthrough` | Commit, PR, file, or directory (intent → broad → detail) | Human, guided | Nothing unless asked |
| Sally (`ux-audit`) | Existing UI, prototype, or frontend codebase | Sally (UX Designer) | Bounded fix slices for `bmad-agent-dev` / Sofia |
| `bmad-retrospective` | Any session, story, branch, epic, or project | Agents | User-approved check/doc/pruning updates; compact epic verdict |

## When to use each

- **`bmad-code-review`:** Use on PRs, branches, external changes, after material fixes, or on `built`/`done` result files and legacy plans. Supports `thorough` (default multi-lens subagent review) and `quick` (single context-free subagent review). Reads `AGENTS.md`, checks implementation and tests against traced `REQ`, `INV`, and `OKR` IDs (or source specs/intent files), and applies verified fixes (`fixes=apply`) or hands findings off (`fixes=handoff`) without editing ticket files or status.
- **`bmad-walkthrough`:** Use when a human must understand and sign off on unfamiliar code or someone else's PR; writes `walkthrough-<slug>/`.
- **Tests (unit, integration, live runtime & E2E):** `bmad-agent-dev` writes independent behavior tests alongside implementation, runs the full relevant suite plus live local app/UI/API/CLI boundary verification with seeded or demo data when user-visible or cross-layer behavior changes (marking unrun checks `NOT VERIFIED`), and provides `TEST` for black-box API/UI E2E suites (run twice with zero retries and 3-way failure classification); for comprehensive test architecture and release gates, recommend the Test Architect partner module (`tea`) if installed.
- **Sally (`ux-audit`):** Use when an existing UI, prototype, or frontend feels clunky or drifts from `DESIGN.md` / `EXPERIENCE.md`. Scores visual hierarchy, anti-slop craft, missing edge states, responsive/keyboard checks, and optional 3–5 goal-based usability tasks into bounded `bmad-agent-dev` fix slices.
- **`bmad-retrospective`:** Scope-agnostic agent-environment retrospective for any session, story, branch/PR, epic, or project (with or without git or `tickets.toml`). Mines real session logs, result files (`*-result.md`), specs (`spec-*.md`), legacy build plans, `## Review` and `## Code Review` blocks, `Ruling:` lines, `NOT VERIFIED` AC proof rows, `deferred-work.md`, blockers, friction notes, and VCS history across five anti-bloat lenses (routing improvements to automated checks, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`, and lean `AGENTS.md`), applying only user-approved diffs (never refactoring production code or writing ADRs). For a `tickets.toml` epic (or `-H <epic>`), checks `tickets.py status`, writes compact `epic-<slug>-retrospective.md` with frontmatter `verdict` (`pending_tickets` forces `rejected`), and leaves closing the epic to Sofia.
