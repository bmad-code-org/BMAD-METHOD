---
title: "Multi-Engineer Teams and Parallel Autonomous Runs"
when: "Multi-engineer worktrees, pods, parallel autonomous runs"
tags: [multi-engineer, parallel, worktrees, branching, pods, auto, baseline, team-coordination]
related: [method/epic-sizing-and-inception, method/monorepo-and-polyrepo, core-tools/team-adoption]
---

# Multi-Engineer Teams and Parallel Autonomous Runs

- **Epic ownership:** Agree who owns each delivery and any interfaces other teams need. Check for overlapping writes before work begins (`method/epic-sizing-and-inception`).
- **Branching & git worktrees:** Use a separate git worktree or checkout on a short-lived branch per parallel epic/story (never run parallel writers against one shared checkout), and isolate shared test resources such as databases or ports so writers do not clobber each other's files or test state.
- **Parallel delivery.** Build the first story interactively with `bmad-agent-dev` when it establishes a pattern. For well-specified follow-ups, use `auto`, the built-in `ORCHESTRATE` workflow or an installed external orchestrator. Limit parallel work to what the team can review. When context fills up, compact or resume from the active ticket or spec and the result file for that run.
- **Weekly baseline loop:** Engineers test tweaks in gitignored `_bmad/custom/*.user.toml` files and review weekly (30 minutes) to promote proven rules into committed `_bmad/custom/*.toml` and `AGENTS.md` (`core-tools/team-adoption`).
