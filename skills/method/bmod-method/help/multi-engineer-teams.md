---
title: "Multi-Engineer Teams and Parallel Autonomous Runs"
when: "Multi-engineer worktrees, pods, parallel autonomous runs"
tags: [multi-engineer, parallel, worktrees, branching, pods, build-auto, baseline, team-coordination]
related: [method/epic-sizing-and-inception, method/monorepo-and-polyrepo, core-tools/team-adoption, bmad-build-auto/unattended-builds]
---

# Multi-Engineer Teams and Parallel Autonomous Runs

- **Epic ownership:** Assign one engineer or two-person pod per large-boulder epic with non-overlapping code boundaries (`method/epic-sizing-and-inception`).
- **Branching & git worktrees:** Use short-lived branches or isolated git worktrees per epic/story (or feature flags off `main`) so engineers and parallel agents never overwrite each other's files or test state.
- **Autonomy cadence:** Build pattern-setting stories interactively with `bmad-build` first; move to `bmad-build-auto` only once repo conventions are proven, capping concurrent autonomous epics around 2–4 so human review and `deferred-work.md` triage keep pace.
- **Weekly baseline loop:** Engineers test tweaks in gitignored `_bmad/custom/*.user.toml` files and review weekly (30 minutes) to promote proven rules into committed `_bmad/custom/*.toml` and `AGENTS.md` (`core-tools/team-adoption`).
