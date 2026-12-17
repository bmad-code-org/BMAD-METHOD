---
title: "Monorepo and Polyrepo Workspaces"
when: "Monorepo vs polyrepo, worktrees, AGENTS.md"
tags: [monorepo, polyrepo, workspace, worktrees, git, multi-repo]
related: [method/ticketing-setup, method/artifact-lifetime, method/multi-engineer-teams]
---

# Monorepo and Polyrepo Workspaces

## Monorepo

Install BMad once at the repository root (`_bmad/` and `output_folder` sit at the root). One session reaches all packages and the entire ticket tree.

## Polyrepo (multi-repo workspace)

1. **Install at the workspace root** holding every repo side by side — not inside individual repos — and launch AI sessions from that workspace root so one session reaches planning and all codebases.
2. **Keep `output_folder` at the workspace root** (`_bmad-output` by default) and initialize it as **its own git repository**, committing as planning progresses (`method/artifact-lifetime`).
3. **Use bare repos + git worktrees** per project so parallel epic branches never collide in a single checkout. Name target repos in each ticket so `bmad-agent-dev` acts in the right repo/worktree.
4. **Scope `AGENTS.md`:** Repo-specific rules go in each repo's `AGENTS.md`; workspace-wide conventions go in a root `AGENTS.md`.
5. **Migration:** `bmad migrate method` asks up front whether to make the store its own git repo or configure a polyrepo/worktree workspace before moving v6 artifacts.
