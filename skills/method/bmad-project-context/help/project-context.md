---
title: "Project Context and AGENTS.md"
when: "Setup/adopt/refresh/record/audit & lean AGENTS.md"
tags: [project-context, agents-md, rules, conventions, brownfield, pitfalls]
related: [method/greenfield-vs-brownfield, method/preparing-a-repo-for-agents]
---

# Project Context and AGENTS.md

`bmad-project-context` maintains a concise, verified rules block in `{project-root}/AGENTS.md` between `<!-- bmad:context -->` markers (asking approval before every edit, never committing).

## Intents

| Intent | Use when |
|---|---|
| `setup` | No meaningful instruction file exists yet. |
| `adopt` | An existing `AGENTS.md` or `CLAUDE.md` needs folding in cleanly. |
| `refresh` | Codebase evolved significantly since the block was written. |
| `record` | An agent repeated a costly mistake that needs a concrete rule. |
| `audit` | The instruction block feels stale or bloated (always ends equal or smaller). |

## What belongs vs. what stays out

- **Include:** Policies code cannot show (branch/release/security rules), non-obvious run/test requirements, conventions differing from ecosystem defaults, observed pitfalls, and cross-component invariants.
- **Exclude:** Repo overviews, directory trees, stack lists, obvious commands, pasted code, and plans (coding agents read code better than prose summaries, and bloated `AGENTS.md` files degrade adherence across every session).
- **Maintenance:** Delete a rule only when its target is gone, enforced by a hook/CI check, or explicitly retired. Do not add a `CLAUDE.md` or other vendor file that only imports `@AGENTS.md`; tools read `AGENTS.md` directly. See `method/greenfield-vs-brownfield` for broader onboarding.
