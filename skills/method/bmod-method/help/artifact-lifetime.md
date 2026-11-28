---
title: "Artifact Lifetime, Scale Hygiene, and Deferred Work"
when: "_bmad-output archival, code bloat, deferred-work"
tags: [artifact-lifetime, archiving, hygiene, deferred-work, bloat, refactoring, scale, bmad-output]
related: [method/ticketing-and-epics, method/monorepo-and-polyrepo, method/preparing-a-repo-for-agents]
---

# Artifact Lifetime and Scale Hygiene

Long-running projects accumulate hundreds of planning files, oversized code files, and deferred items if nothing is closed, archived, or refactored. Keep live ticket state separate from retired reference docs.

## Ticket tree & `_bmad-output/` hygiene

- **Keep live plans with their epic:** `story-<slug>-plan.md` files are live ticket state even after a story is `done`; deleting plans turns finished entries back into planned work.
- **Close epics properly:** Run `bmad-retrospective`, handle findings, then ask Sofia to close the epic. Keep `epic-*`, `tickets.toml`, plans, leaf files, and the retrospective together.
- **Archive finished initiatives/epics:** Once an initiative or standalone epic is completely closed, move its folder to `_bmad-output/.archive/` (or point `core.active_initiative` strictly at the active container) and scope `AGENTS.md` reads to active containers so ordinary agent sessions never load stale 100-story history.
- **Version planning output in git:** Keep `_bmad-output/` in its own git repo (or tracked cleanly) so history survives archiving (`method/monorepo-and-polyrepo`).

## Code bloat & `deferred-work.md` triage

- **Prevent 1,500+ line files:** Agent-built code drifts toward duplication and oversized files across 30–50+ stories. Run an explicit refactoring pass at the end of each epic (driven by `bmad-retrospective` drift findings) as its own `bmad-build` task with E2E/unit tests in place.
- **Triage `deferred-work.md` regularly:** Review deferred items at epic boundaries (or between autonomous runs): promote real work into `backlog/` or the next epic via Sofia, and drop noise before hundreds of stale notes accumulate.
