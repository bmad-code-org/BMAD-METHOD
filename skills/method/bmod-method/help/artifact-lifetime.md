---
title: "Artifact Lifetime and Scale Hygiene"
when: "_bmad-output archival, code bloat, follow-ups, scale hygiene"
tags: [artifact-lifetime, archiving, hygiene, follow-ups, bloat, refactoring, scale, bmad-output]
related: [method/ticketing-and-epics, method/monorepo-and-polyrepo, method/preparing-a-repo-for-agents]
---

# Artifact Lifetime and Scale Hygiene

Long-running projects accumulate hundreds of planning files and oversized code files if nothing is closed, archived, or refactored. Keep live ticket state separate from retired reference docs.

## Ticket tree & `_bmad-output/` hygiene

- **Keep live result receipts with their epic:** `<type>-<slug>-result.md` (`story-*`, `bug-*`, `spike-*`, plus legacy `*-plan.md`) files are live ticket state even after a ticket is `done`; deleting them turns finished entries back into planned work.
- **Close epics properly:** Run `bmad-retrospective`, handle findings, then ask Sofia to close the epic. Keep `epic-*`, `tickets.toml`, result receipts (and legacy plans), leaf files, and the retrospective together.
- **Archive finished initiatives/epics:** Once an initiative or standalone epic is completely closed, move its folder to `_bmad-output/.archive/` (or point `core.active_initiative` strictly at the active container) and scope `AGENTS.md` reads to active containers so ordinary agent sessions never load stale 100-story history.
- **Version planning output in git:** Keep `_bmad-output/` in its own git repo (or tracked cleanly) so history survives archiving (`method/monorepo-and-polyrepo`).

## Code bloat & follow-up hygiene

- **Prevent oversized files & duplication:** Agent-built code drifts toward duplication and oversized files across many stories. Keep review focused on cohesion, use `bmad-retrospective` to sharpen checks and prune bloated rules, and run explicit code refactoring passes as dedicated `bmad-agent-dev` (`REFACTOR`) changes.
- **Track real follow-ups as real tickets:** When an interactive `bmad-agent-dev` review surfaces an optional incidental pre-existing bug, Amelia asks whether to ignore it, record it in `<slug>-result.md` or `deferred-work.md`, fix it now, or spin a follow-up stacked PR (`auto` logs a 1-line `Follow-ups:` bullet). Standalone `bmad-code-review` appends `[Review][Defer]` items to `deferred-work.md`. Promote items worth fixing into `backlog/` or the next epic via Sofia (`bmad-agent-po`).
