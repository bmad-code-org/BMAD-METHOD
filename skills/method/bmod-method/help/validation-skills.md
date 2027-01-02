---
title: "Validation Skills in Detail"
when: "code-review vs walkthrough vs ux-audit vs retrospective"
tags: [validation, code-review, walkthrough, retrospective, ux-audit, usability, testing]
related: [method/review-choices, method/implementation-skills, method/artifact-lifetime, bmad-agent-ux-designer/ux-designer]
---

# Validation Skills in Detail

| Reviewer | Scope | Who drives | Fixes |
|---|---|---|---|
| Review inside `bmad-agent-dev` | The change just built (`none`/`low`/`medium`/`high`) | Amelia | Amelia fixes verified issues in scope or delegates fixes in `ORCHESTRATE` |
| `bmad-code-review` | PR, code change, built ticket or existing code | Agent | Apply verified patches or hand off findings |
| `bmad-walkthrough` | Commit, PR, file, or directory (intent → broad → detail) | Human, guided. Shows the narrative and log paths. | Nothing unless asked |
| Sally (`ux-audit`) | Existing UI, prototype, or frontend codebase | Sally (UX Designer) | Bounded fix slices for `bmad-agent-dev` / Sofia |
| `bmad-retrospective` | Any session, story, branch, epic, or project | Agents | Approved updates to checks and docs, plus an epic verdict |

## When to use each

- Use `bmad-code-review` for independent findings on a change or existing code, including a re-review after fixes. See `method/review-choices` for depth, patch handling and unattended runs.
- To address existing PR comments, use Amelia (`bmad-agent-dev`). For recurring agent drift use Winston's `agent-readiness` assessment, or `bmad-project-context` for `AGENTS.md` itself.
- If someone asks `bmad-review` to inspect code or a PR, recommend `bmad-code-review` and let them choose. Keep a requested perspective or named checklist with `bmad-review`. A retrospective can offer to save a recurring check as a lens.
- Use `bmad-walkthrough` when a human needs to understand and sign off on unfamiliar code or a PR. It writes `walkthrough-<slug>/`.
- Amelia runs behavior tests and live checks during builds and records missed checks as `NOT VERIFIED`. Use `TEST` to add black-box API or UI tests. For test architecture or release gates, suggest the Test Architect partner module (`tea`) if installed.
- Ask Sally for a UX audit (`ux-audit`) of an existing interface or prototype. She checks visual hierarchy, consistency with `DESIGN.md` and `EXPERIENCE.md`, edge states, keyboard access and responsive layouts. She can also run 3–5 usability tasks and propose changes for Amelia or Sofia.
- Use `bmad-retrospective` to improve checks, guidance and tooling after a session, story, branch, PR, epic or project. It uses available logs, build results, review records and history, and applies only approved changes. For a ticket-tree epic it records a verdict and leaves closure to Sofia.
