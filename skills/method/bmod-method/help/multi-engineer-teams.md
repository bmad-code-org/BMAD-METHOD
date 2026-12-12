---
title: "Multi-Engineer Teams and Parallel Autonomous Runs"
when: "Multi-engineer worktrees, pods, parallel autonomous runs"
tags: [multi-engineer, parallel, worktrees, branching, pods, auto, baseline, team-coordination]
related: [method/epic-sizing-and-inception, method/monorepo-and-polyrepo, core-tools/team-adoption]
---

# Multi-Engineer Teams and Parallel Autonomous Runs

- **Epic ownership:** Assign one engineer or two-person pod per large-boulder epic with non-overlapping code boundaries (`method/epic-sizing-and-inception`).
- **Branching & git worktrees:** Use a separate git worktree or checkout on a short-lived branch per parallel epic/story (never run parallel writers against one shared checkout), and isolate shared test resources such as databases or ports so writers do not clobber each other's files or test state.
- **Session hygiene & loops:** Start a fresh chat (or compact context) between stories so conventions stay sharp; build pattern-setting stories interactively with `bmad-agent-dev` first, then run well-specified follow-up stories in `bmad-agent-dev` `auto` mode (or via an orchestrator like `bmad-loop` if installed), capping concurrent parallel epics around 2–4 so human review keeps pace.
- **Weekly baseline loop:** Engineers test tweaks in gitignored `_bmad/custom/*.user.toml` files (including `hooks.user.toml`) and review weekly (30 minutes) to promote proven rules into committed `_bmad/custom/*.toml` and `AGENTS.md` (`core-tools/team-adoption`).
