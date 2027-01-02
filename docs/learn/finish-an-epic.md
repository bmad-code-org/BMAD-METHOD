---
title: 'Finish an Epic'
description: Run bmad-retrospective after a session, story, branch, epic, or project to improve your agent environment, prune stale rules, and record an epic verdict.
sidebar:
  order: 2
---

Run `bmad-retrospective` after any body of work — your current session, a single large story, a branch or pull request, a oneshot or multi-story epic, or a whole repository — to turn real friction into durable improvements to your coding agent's environment. When run on a `tickets.toml` epic before asking [Sofia](../agents/sofia-po.md) to close it, it also writes a compact epic retrospective and acceptance verdict.

## Why Run a Retrospective

Isolated coding sessions and reviews fix the immediate task, yet the same environment friction repeats across sessions: a missing linter or unwired CI check lets the same bug slip through twice, `AGENTS.md` grows stale and bloated until agents ignore it, or every session burns turns hunting for hidden files and missing test logs. Running `bmad-retrospective` while the work is fresh fixes the environment itself instead of repeating the same cleanup next time.

## Five Ranked Self-Improvement Lenses

`bmad-retrospective` mines whatever primary sources exist for your chosen scope — the current session, discoverable session logs or transcripts on disk, result files (`*-result.md`), specs (`spec-*.md`), legacy build plans (`*-plan.md` / `plan-*.md`), `## Review` and `## Code Review` blocks, `Ruling:` lines, `NOT VERIFIED` AC proof rows, `blocked_reason` notes, `deferred-work.md`, friction notes, VCS history when present, and existing repo checks and standing docs (`AGENTS.md`, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`) — with or without Git and with or without `tickets.toml`. Every proposed change cites a real primary source; ungrounded claims are dropped.

Candidates are ranked in priority order, favoring subtraction over bloat:

1. **Automated checks first:** Mistakes a linter, typecheck, test, pre-commit hook, or CI gate could catch. Existing repo lint, test, and CI commands are inspected first so unwired or broken checks surface before inventing new ones.
2. **`REVIEW.md` vs `AGENTS.md`, `CONTRIBUTING.md`, `TESTING.md`, and `GLOSSARY.md`:** Mechanical patterns become deterministic checks; genuine judgment calls go to `REVIEW.md` (read during review under low context pressure, keeping the coding agent lean); workflow, Git, PR, and release guardrails go to `CONTRIBUTING.md`; test-harness conventions go to `TESTING.md`; domain vocabulary goes to `GLOSSARY.md`. Lines enter `AGENTS.md` only when a verified pitfall affects every coding session.
3. **Prune bloat and no-ops:** Actively hunts for stale, redundant, or ignored lines in `AGENTS.md`, `CONTRIBUTING.md`, `REVIEW.md`, or `TESTING.md` and proposes deleting them or moving heavy rules out of `AGENTS.md`.
4. **Navigation pointers:** Adds terse pointers only where the work actually burned turns hunting for files, entry points, or hidden dependencies.
5. **Tool economy and information access:** Surfaces clumsy or expensive CLI, MCP, or tool calls and missing feedback loops such as server logs, test output, or read-only service visibility.

Retrospectives stay focused on the agent environment: they never refactor production code mid-retro (noting any obvious cross-cutting code issue in one line as an optional follow-up for `bmad-agent-dev`), never generate ADRs, and never re-run code review.

When a check only matters for certain work, such as a launch announcement, the retrospective can offer to save it as a [reusable review lens](../reference/skills-and-agents.md#bmad-review). You choose whether to save it and when to run it.

## What You Get

- **Interactive runs:** Ranked environment improvement candidates with primary sources and exact proposed diffs. Nothing changes until you explicitly approve each diff (with `bmad-project-context` available for `AGENTS.md` updates), and committing stays up to you. Team discussion through [party mode](../customize/run-multi-agent-discussions.md) is off by default and runs only when you explicitly ask to discuss findings as a team.
- **Ticket-tree epics (`tickets.toml`):** In addition to environment improvements, `bmad-retrospective` checks `tickets.py status` for unfinished tickets (`pending_tickets`) and writes a compact `epic-<slug>-retrospective.md` inside the epic folder with machine-readable frontmatter (`verdict: accepted | accepted-with-open-items | rejected`). It never edits the epic spec, story files, result files, legacy plans, or ticket statuses (closing the epic stays Sofia's job).
- **Headless runs (`-H` / `--headless`):** Require an explicit scope (such as `-H <epic>`), skip prompts and party mode, propose environment updates without editing repository files, and write only `epic-<slug>-retrospective.md` (including an Assumptions section) when targeting an epic.

A ticket counts as finished once it reaches `built`, `done`, or `dropped`. Builds stop at `built`, and you mark stories done through Sofia. You can run the retrospective while stories are still at `built` (the report notes which ones are not marked done yet), or mark them done with Sofia beforehand.

:::note[Example: the room booker]
In the [room booker](../start/how-bmad-works.md#the-example-app), an office meeting-room app, epic 1 (door check-in) has all 3 stories built. You mark them done and run the retrospective:

**You:**

```text wrap
/bmad-agent-po mark stories 1.1, 1.2, and 1.3 done
```

```text wrap
/bmad-retrospective 1
```

**`bmad-retrospective`:** Verdict is `accepted-with-open-items`. Primary sources (`story-1.2-result.md` `## Review` and session logs) show two environment improvements: add a pre-commit check catching timezone-naive timestamps (automated check) and delete two stale API-path bullets in `AGENTS.md` (prune no-ops). Optional follow-up for `bmad-agent-dev`: add an offline tablet alert for facilities.

You approve both environment diffs, ask Sofia to log the follow-up bug, and close the epic:

**You:**

```text wrap
/bmad-agent-po File a bug: nothing alerts facilities when a door tablet goes offline.
```

```text wrap
/bmad-agent-po close the door check-in epic
```
:::

## When the Epic Verdict Is `rejected`

On a `tickets.toml` epic, any non-empty `pending_tickets` list forces the machine verdict to `rejected`, and unmet criteria with no human decision also stay `rejected` (you can override interactively). Finish any remaining ticket, resolve blocking gaps with `bmad-agent-dev`, or reconcile changed requirements with Sofia, then re-run `/bmad-retrospective` on the epic before asking Sofia to close it.

## Running It

Invoke `/bmad-retrospective` directly (or ask [Amelia](../agents/amelia-dev.md) to run it). Interactively with no argument, it retros the current session; pass a story, branch, PR, epic, or repo scope whenever you want to inspect a broader body of work.

| You want | Do this |
| --- | --- |
| Retro the current session | `/bmad-retrospective` |
| Retro a branch, PR, story, or repo | `/bmad-retrospective this branch` (or name the PR, story, or folder) |
| Retro a `tickets.toml` epic and record its verdict | `/bmad-retrospective 3` (or the epic's slug or folder) |
| Hold a multi-agent team discussion on cited findings | Ask to "discuss it as a team" to launch [party mode](../customize/run-multi-agent-discussions.md) (off by default) |
| Run unattended in automation | `/bmad-retrospective -H epic-3` (propose-only, writes `epic-<slug>-retrospective.md`, never edits repo files) |
