---
title: Autonomous Development Loops
description: Run well-specified stories unattended with bmad-agent-dev in auto mode, review results safely, and know when to stay interactive.
sidebar:
  order: 6
---

Once an epic's architecture and code patterns are settled, you do not have to babysit every routine story. [`bmad-agent-dev`](../agents/amelia-dev.md) (Amelia) supports `auto` mode natively: each invocation takes one story, builds directly from its spec with behavior tests (no redundant upfront code plan), runs bounded verification and review, writes a compact `<slug>-result.md` file with AC proof, commits locally (unless `commit=none` or `NO_VCS`), and stops cleanly with a clear terminal status (`ready-for-dev`, `built`, or `blocked`) that you or an orchestrator can act on.

One direct `bmad-agent-dev` `auto` invocation (`orchestrator = false`) handles a single story or request without looping over a backlog on its own. For multi-story epics, either pass `orchestrate` (`workflow.orchestrator = true`) so Amelia coordinates fresh depth-1 workers in one parent session, or plug single-story `auto` invocations into an external deterministic orchestrator such as [`bmad-loop`](https://github.com/bmad-code-org/bmad-loop).

:::note[Building an external orchestrator?]
This page is a practical guide for running unattended builds. If you are wiring `bmad-agent-dev` (`auto` mode) or legacy `bmad-build-auto` into a custom script, CI runner, or orchestrator like `bmad-loop`, see the machine specification in [Autonomous Loop Contract](../reference/autonomous-loop-contract.md).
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

- **Configurable review levels & `review_model` (subagent-optional):** Default `review = "medium"` dispatches fresh-context reviewer subagent(s) scaled to change size, risk, and distinct subsystems (inspecting the diff cold before reading the spec path in Pass 2). For maximum recall on high-risk stories, pass `review=high` (4 parallel focused reviewers + 3-state verification + verified fix pass + post-fix fresh gap sweep; unresolved material `PLAUSIBLE` risks surface in `## Review` and `unverified_risks` without blocking); for headless CI or harnesses without nested subagents, pass `review=low` (inline two-pass review) or `review=none` (external review loop). Customize `[[workflow.review_levels]]` or set `review_model=<target>` (a level's own `model` overrides `review_model`).
- **Branch guard, defect repro & task-scoped local commits:** Amelia halts `status: blocked` if the current branch is `main` or `master` without explicit consent, if unexpected uncommitted changes touch target files, or if a reported bug lacks repro details or fails to reproduce on `HEAD`. When checks pass, she commits only task-scoped files locally (per `workflow.commit`) and never pushes automatically.
- **Full verification & live runtime proof:** Runs configured `verify_commands` or the full relevant test suite fresh after the final edit (plus live local app/UI/API/CLI boundary verification with seeded or demo data when user-visible behavior changes, marking unrun slow/external checks `NOT VERIFIED` and recording them in `unverified_risks`).
- **Repository ticket store & rulings:** Status transitions (`in-progress`, `built`, `blocked`) and `baseline_revision` record directly in each story's `<slug>-result.md` file (or existing legacy `*-plan.md`) via `tickets.py mark`, keeping ticket files immutable. Minor local judgment calls record as `Ruling: <decision> - <why> - <cost if wrong>`.
- **Explicit human checkpoints:** Orchestrators skip `hitl: true` stories; Amelia pauses at `ready-for-dev` when `'Halt after planning.'` is explicitly passed or `plan_checkpoint = true` applies to an unrefined entry (already-refined stories build directly unless halted explicitly), and flags `done_checkpoint = true` at `built`.
- **Single verified fix pass:** After review (and before `high`'s post-fix fresh gap sweep), confirmed in-scope findings are fixed in one pass (with regression tests for subtle defects), followed by fresh full verification checks; if a root cause stays unresolved, Amelia stops cleanly at `status: blocked`.
- **Human acceptance:** Amelia never marks work `done`; she stops at `built`.

## Start an Unattended Run

### Run a single story in `auto` mode

Open a fresh chat on your epic's branch and invoke `bmad-agent-dev` with `auto` and the ticket reference:

```text wrap
/bmad-agent-dev auto ticket 2.3
```

If you want Amelia to write a derived spec/checkpoint and pause for review before writing code, include `Halt after planning.`:

```text wrap
/bmad-agent-dev auto ticket 2.3. Halt after planning.
```

Inspect the generated `status: ready-for-dev` file, and when it looks right, invoke `/bmad-agent-dev auto ticket 2.3` again to implement, verify, and review it.

### Drive a full epic with built-in `ORCHESTRATE` or an external loop

You have two ways to run a multi-story sequence or epic unattended:

- **Built-in `ORCHESTRATE` (`/bmad-agent-dev auto orchestrate <epic>`):** Amelia stays a thin depth-1 conductor in one parent session, maintains a compaction-safe `epic-<slug>-result.md` live result file (`status: in-progress`) for safe resume, dispatches fresh `bmad-agent-dev` child workers (`interactive=false`, `orchestrator=false`, `on_complete=""`, `review=none`) on unblocked DAG frontiers (running independent items concurrently in isolated git worktrees with a merger subagent when `commit=local`, tightly coupled items sequentially on the integration branch, and `commit=none` / `NO_VCS` runs sequentially or soft-resetting merged worktrees), runs `low`/`medium` review once on the integration branch (or `high` per-item pre-merge + final whole-branch), and writes rolled-up AC proof at completion.
- **External deterministic loop (such as [BMad Loop](https://github.com/bmad-code-org/bmad-loop)):** Queries `tickets.py next`, launches a fresh top-level coding-agent session running `bmad-agent-dev` (`interactive=false` / `auto`) per story, honors `plan_checkpoint` / `done_checkpoint` / `hitl`, and reads terminal frontmatter (`status: built | blocked`) from each story's `<slug>-result.md` file (or legacy `*-plan.md`). Existing `bmad-loop` setups invoking `bmad-build-auto` continue to work through its deprecated compatibility alias (preserving `## Auto Run Result` and `followup_review_recommended`).

## Check Results and Handle Blocked Runs

When an unattended batch finishes, review three outputs before merging or moving to the next epic:

1. **Check built stories, AC proof, rulings & review:** Each finished story lands at `status: built` (with a local commit unless `commit=none` or `NO_VCS`) and a `<slug>-result.md` file holding `## Verification & AC Proof`, `## Review` (when review is enabled, including any non-blocking `PLAUSIBLE` risks on `high`), and any `Ruling:` calls (`ready-for-dev` checkpoints hold spec sections instead). For an independent review without code edits or prompts, pass the result file to [`bmad-code-review`](review-a-change.md) with `headless report-only`.
2. **Triage `deferred-work.md` & `Follow-ups:`:** Real out-of-scope findings (pre-existing bugs, unrelated issues, or follow-up ideas) are appended automatically to `{initiative_folder}/deferred-work.md` and listed as 1-line `Follow-ups:` bullets (same-epic seam notes are added via `tickets.py note`). Ask Sofia to promote any worth fixing into `backlog/` or the next epic.
3. **Resolve any blocked stories:** A `blocked` status is a safety stop — triggered by `main`/`master` branch guard, unexpected dirty target files, a non-reproducible bug, an irreversible ambiguity, security/external decision, ungrounded spec, or unresolved check failures after fixing. Read `blocked_reason` in Sofia's `what's next?` summary or the story's `<slug>-result.md` file, fix the gap (for example, update the story with Sofia), clear the block (`tickets.py mark <ref> draft` or `in-progress`), and re-run `bmad-agent-dev`. If the prior run blocked after editing files (leaving attempted edits on disk), inspect and either revert or commit those changes before retrying so the dirty-file guard does not block the retry.

Once you have verified the finished stories (or walked through them with `bmad-walkthrough`), tell Sofia which stories to mark `done`.

## Customize Unattended Behavior

Pass per-run flags directly in the prompt (`auto`, `orchestrate`, `review=low`, `review=high`, `review_model=<target>`, `commit=none`) or invoke `bmad-customize` to persist defaults in `_bmad/custom/bmad-agent-dev.toml`. For exact override files and settings, see [Configuration](../reference/configuration.md). For full machine-readable contracts and exit states for external orchestrators (`bmad-agent-dev` `auto` mode and legacy `bmad-build-auto`), see [Autonomous Loop Contract](../reference/autonomous-loop-contract.md).
