---
title: "Artifact Lifetime and Scale Hygiene"
when: "_bmad-output archival, code bloat, follow-ups, scale hygiene"
tags: [artifact-lifetime, archiving, hygiene, follow-ups, bloat, refactoring, scale, bmad-output]
related: [method/ticketing-and-epics, method/monorepo-and-polyrepo, method/preparing-a-repo-for-agents]
---

# Artifact Lifetime and Scale Hygiene

Long-running projects accumulate hundreds of planning files and oversized code files if nothing is closed, archived, or refactored. Keep live ticket state separate from retired reference docs.

## Ticket tree & `_bmad-output/` hygiene

- **Keep live plans with their epic:** `story-<slug>-plan.md` files are live ticket state even after a story is `done`; deleting plans turns finished entries back into planned work.
- **Close epics properly:** Run `bmad-retrospective`, handle findings, then ask Sofia to close the epic. Keep `epic-*`, `tickets.toml`, plans, leaf files, and the retrospective together.
- **Archive finished initiatives/epics:** Once an initiative or standalone epic is completely closed, move its folder to `_bmad-output/.archive/` (or point `core.active_initiative` strictly at the active container) and scope `AGENTS.md` reads to active containers so ordinary agent sessions never load stale 100-story history.
- **Version planning output in git:** Keep `_bmad-output/` in its own git repo (or tracked cleanly) so history survives archiving (`method/monorepo-and-polyrepo`).

## Code bloat & follow-up hygiene

- **Prevent oversized files & duplication:** Agent-built code drifts toward duplication and god-files across many stories. Enable diff-scoped hooks via `bmad-customize` (`_bmad/custom/hooks.toml`) to flag bloat early, and run explicit refactoring passes at epic boundaries (driven by `bmad-retrospective` drift findings) as dedicated `bmad-agent-dev` changes.
- **Track real follow-ups as real tickets:** Builds and reviews surface genuine out-of-scope pre-existing bugs as 1-line `Follow-ups:` bullets in the closing summary or `## Code Review` block. Promote anything worth fixing into `backlog/` or the next epic via Sofia (`bmad-agent-po`), and leave minor noise out of disk state.
