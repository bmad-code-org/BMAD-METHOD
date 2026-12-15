---
title: "Project Context and AGENTS.md"
when: "Setup/adopt/refresh/record/audit & lean AGENTS.md with standards pointers"
tags: [project-context, agents-md, rules, conventions, brownfield, pitfalls, standards]
related: [method/greenfield-vs-brownfield, method/preparing-a-repo-for-agents]
---

# Project Context and AGENTS.md

`bmad-project-context` directly creates, adopts, refreshes, and audits a lean `{project-root}/AGENTS.md` (~60–120 lines) with no splice markers — always showing the exact proposed diff and requiring explicit user approval before modifying any file (never committing).

## Intents

| Intent | Use when |
|---|---|
| `setup` | No meaningful instruction file exists yet. |
| `adopt` | An existing `AGENTS.md` or vendor rule file (`CLAUDE.md`, `.cursorrules`) needs folding in cleanly. |
| `refresh` | Codebase or repo-native standards evolved since the last verified commit. |
| `record` | An agent repeated a costly mistake that needs a concrete rule or automated check. |
| `audit` | `AGENTS.md` feels stale or bloated (always ends equal or smaller). |

## What belongs vs. what stays out

- **Include:** Policies code cannot show (branch/release/security rules), 1-line trigger-gated pointers under `## Where things are` to existing Tier 1 & Tier 2 repo-native standards (`CONTRIBUTING.md`, `REVIEW.md`, `ARCHITECTURE.md`, `DESIGN.md`, `SECURITY.md`, `CODEOWNERS`, `docs/adr/` or `docs/decisions/`, `.github/PULL_REQUEST_TEMPLATE.md`, `.env.example`), non-obvious run/test caveats (`Makefile`, `justfile`, `.pre-commit-config.yaml`), conventions differing from defaults, observed pitfalls, and cross-component invariants.
- **Exclude:** Copied prose from those standards, Tier 3 human-facing files (`README.md`, `CHANGELOG.md`, `llms.txt`), repo overviews, directory trees, stack lists, obvious commands, pasted code, and plans.
- **Maintenance:** Prefer automated checks (`.pre-commit-config.yaml`, linters, CI, `_bmad/custom/hooks.toml`) over prose. Delete an existing rule only when its target is gone, mechanically enforced, contradictory, or explicitly retired by the user. See `method/greenfield-vs-brownfield` for broader onboarding.
