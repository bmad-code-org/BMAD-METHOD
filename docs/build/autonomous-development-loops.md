---
title: Autonomous Development Loops
description: Run well-specified stories unattended with bmad-agent-dev in auto mode, review results safely, and know when to stay interactive.
sidebar:
  order: 6
---

Once an epic's architecture and code patterns are settled, you do not have to babysit every routine story. [`bmad-agent-dev`](../agents/amelia-dev.md) (Amelia) supports `auto` mode natively: each invocation takes one story, plans it, implements it with behavior tests, runs bounded verification and review, records AC proof, commits locally, and stops cleanly with a clear terminal status (`built` or `blocked`) that you or an orchestrator can act on.

One `bmad-agent-dev` `auto` invocation handles a single story or request without looping over a backlog on its own. Invoke `bmad-agent-dev` directly in `auto` mode for one ticket, or plug it into an external orchestrator such as [`bmad-loop`](https://github.com/bmad-code-org/bmad-loop).

:::note[Building an external orchestrator?]
This page is a practical guide for running unattended builds. If you are wiring `bmad-agent-dev` (`auto` mode) into a custom script, CI runner, or orchestrator like `bmad-loop`, see the machine specification in [Autonomous Loop Contract](../reference/autonomous-loop-contract.md).
:::

## When Unattended Loops Work Well

Unattended runs succeed when the codebase and tickets leave no product guesswork behind:

| Mode | Best fit |
| --- | --- |
| `bmad-agent-dev` (`auto` mode) | Follow-on stories after foundational patterns are already in the repository, stories with atomic EARS requirements, invariants, and verification checks written by [Sofia](../agents/sofia-po.md) (legacy Given/When/Then stories also work cleanly), and well-scoped refactors or bug fixes |
| `bmad-agent-dev` (`interactive` mode) | The opening story of a new epic (which establishes patterns later stories copy), high-risk architectural changes, UI work where you want to steer the visual feel, and any story marked `hitl: true` |

Before starting an unattended batch, ask Sofia to double-check the epic's stories (`/bmad-agent-po review the stories`) so traceability, linked context files, and open questions are settled before nobody is at the keyboard (see [The Ticket Tree](../reference/ticket-tree.md)).

## Prerequisites and Safety Guardrails

Unattended execution enforces strict boundaries so a runaway loop cannot leave a broken repository behind:

- **Zero mandatory subagent requirement:** Default `review = "quick"` runs inline with zero subagents, so headless CI and harnesses without nested subagent support work cleanly (use `review=thorough` for a fresh-context blind reviewer, or `review=none` when your orchestrator runs `bmad-code-review` externally).
- **Clean local commits only:** Amelia commits locally on a feature branch when checks pass and never pushes to a remote automatically.
- **Repository ticket store:** Status transitions (`in-progress`, `built`, `blocked`) record directly in each story's build plan via `tickets.py mark`, keeping story files immutable.
- **Explicit human checkpoints:** Orchestrators skip `hitl: true` stories, and Amelia pauses new plans at `ready-for-dev` when `Halt after planning.` is passed or `plan_checkpoint = true` is set in `tickets.toml` (surfacing `done_checkpoint = true` at `built`).
- **Bounded loops:** After two failed fixes on the same check, the 2-strike brake investigates and tests the shared assumption instead of patching symptoms; if checks stay red after `max_loops` (default `2`), Amelia stops cleanly at `status: blocked`.
- **Opt-in lifecycle hooks:** When enabled in `_bmad/custom/hooks.toml` (`off`, `advisory`, or `block`), bounded `Stop` checks verify ticket status, plan invariants, and verbatim AC proof across Claude Code, Antigravity, Codex, and Cursor (capped by `max_loops` and an unchanged-tree circuit breaker so sessions cannot loop indefinitely), while compaction survival runs on Claude Code (`PreCompact` and `SessionStart`) and Codex (`SessionStart`).
- **Human acceptance:** Amelia never marks work `done`; she stops at `built`.

## Start an Unattended Run

### Run a single story in `auto` mode

Open a fresh chat on your epic's branch and invoke `bmad-agent-dev` with `auto` and the ticket reference:

```text wrap
/bmad-agent-dev auto ticket 2.3
```

If you want Amelia to draft the plan and pause for your review before writing code, include `Halt after planning.`:

```text wrap
/bmad-agent-dev auto ticket 2.3. Halt after planning.
```

Inspect the generated plan (`status: ready-for-dev`), and when it looks right, invoke `/bmad-agent-dev auto ticket 2.3` again to implement, verify, and review it.

### Drive a full epic with an orchestrator

For multi-story unattended runs across an epic or ticket tree, use an external deterministic loop such as [BMad Loop](https://github.com/bmad-code-org/bmad-loop) that queries `tickets.py next`, launches a fresh coding-agent session running `bmad-agent-dev` (`mode=auto`) per story, honors `plan_checkpoint` / `done_checkpoint` / `hitl`, and reads terminal frontmatter (`status: built | blocked`) from each story's plan file. Existing `bmad-loop` setups invoking `bmad-build-auto` continue to work through its deprecated compatibility alias (preserving `## Auto Run Result` and `followup_review_recommended`).

## Check Results and Handle Blocked Runs

When an unattended batch finishes, review three outputs before merging or moving to the next epic:

1. **Check built stories and AC proof:** Each finished story lands at `status: built` with a local commit and a `## Verification & AC Proof` table in its plan file mapping every traced ID to executed test evidence (and marking any unrun slow/external suite `NOT VERIFIED`). Run `bmad-code-review` (`thorough` or `cross-model`) if you want an extra blind review pass.
2. **Triage any `Follow-ups:` bullets:** Genuine pre-existing out-of-scope bugs appear as 1-line `Follow-ups:` bullets in the run summary (and same-epic seam notes are added via `tickets.py note`). Ask Sofia to file any real follow-up in `backlog/` or the next epic.
3. **Resolve any blocked stories:** A `blocked` status is a safety stop — triggered by an irreversible ambiguity, security/external decision, ungrounded spec, or checks still red after `max_loops`. Read `blocked_reason` in Sofia's `what's next?` summary or the story's plan, fix the gap (for example, update the story with Sofia), clear the block (`tickets.py mark <ref> draft` or `in-progress`), and re-run `bmad-agent-dev`.

Once you have verified the finished stories (or walked through them with `bmad-walkthrough`), tell Sofia which stories to mark `done`.

## Customize Unattended Behavior

Pass per-run flags directly in the prompt (`auto`, `max_loops=3`, `review=thorough`) or invoke `bmad-customize` to persist defaults in `_bmad/custom/bmad-agent-dev.toml` and `_bmad/custom/hooks.toml` (`off`, `advisory`, or `block`). For exact override files and settings, see [Configuration](../reference/configuration.md). For full machine-readable contracts and exit states for external orchestrators, see [Autonomous Loop Contract](../reference/autonomous-loop-contract.md).
