---
title: Autonomous Development Loops
description: Run well-specified stories unattended with bmad-agent-dev in auto mode, review results safely, and know when to stay interactive.
sidebar:
  order: 6
---

Once an epic's architecture and code patterns are settled, you do not have to babysit every routine story. [`bmad-agent-dev`](../agents/amelia-dev.md) (Amelia) supports `auto` mode natively: each invocation takes one story, builds directly from its spec with behavior tests (no redundant upfront code plan), runs bounded verification and review, writes a compact `<slug>-result.md` receipt with AC proof, commits locally, and stops cleanly with a clear terminal status (`built` or `blocked`) that you or an orchestrator can act on.

One `bmad-agent-dev` `auto` invocation handles a single story or request without looping over a backlog on its own. Invoke `bmad-agent-dev` directly in `auto` mode for one ticket, or plug it into an external orchestrator such as [`bmad-loop`](https://github.com/bmad-code-org/bmad-loop).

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

- **Configurable review effort & model (subagent-optional):** Default `review = "medium"` dispatches fresh-context pointer-only reviewer subagent(s) scaled to change size, risk, and distinct subsystems (inspecting the diff cold before reading the spec path in Pass 2, with scoped fix-round re-reviews). For maximum recall on high-risk stories, pass `review=high` (4 parallel mechanical finders + recall-first 3-state verification + clean-slate gap sweep); for headless CI or harnesses without nested subagent support, pass `review=low` (inline two-pass review with zero subagents) or `review=none` (when your orchestrator runs `bmad-code-review` externally). Optionally set `review_model=<model>` (empty default uses the session model) to dispatch `medium` or `high` reviewer subagents on a specific model or tool when supported.
- **Clean local commits only:** Amelia commits locally on a feature branch when checks pass and never pushes to a remote automatically.
- **Repository ticket store:** Status transitions (`in-progress`, `built`, `blocked`) and `baseline_revision` record directly in each story's `<slug>-result.md` receipt (or existing legacy `*-plan.md`) via `tickets.py mark`, keeping story files immutable.
- **Explicit human checkpoints:** Orchestrators skip `hitl: true` stories; Amelia pauses at `ready-for-dev` when `'Halt after planning.'` is explicitly passed or `plan_checkpoint = true` applies to an unrefined entry (already-refined stories build directly unless halted explicitly), and flags `done_checkpoint = true` at `built`.
- **Single verified fix pass:** After review, confirmed in-scope findings are fixed in one pass (with regression tests for subtle defects), followed by re-running verification checks and ensuring they pass; if a root cause stays unresolved, Amelia stops cleanly at `status: blocked`.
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

### Drive a full epic with an orchestrator

For multi-story unattended runs across an epic or ticket tree, use an external deterministic loop such as [BMad Loop](https://github.com/bmad-code-org/bmad-loop) that queries `tickets.py next`, launches a fresh coding-agent session running `bmad-agent-dev` (`interactive=false` / `auto`) per story, honors `plan_checkpoint` / `done_checkpoint` / `hitl`, and reads terminal frontmatter (`status: built | blocked`) from each story's `<slug>-result.md` receipt (or legacy `*-plan.md`). Existing `bmad-loop` setups invoking `bmad-build-auto` continue to work through its deprecated compatibility alias (preserving `## Auto Run Result` and `followup_review_recommended`).

## Check Results and Handle Blocked Runs

When an unattended batch finishes, review three outputs before merging or moving to the next epic:

1. **Check built stories and AC proof:** Each finished story lands at `status: built` with a local commit and a `## Verification & AC Proof` table in its `<slug>-result.md` receipt mapping every traced ID to executed test evidence (and marking any unrun slow/external suite `NOT VERIFIED`). Run `bmad-code-review` (`quick` or `thorough`) if you want an extra blind review pass.
2. **Triage any `Follow-ups:` bullets:** Genuine pre-existing out-of-scope bugs appear as 1-line `Follow-ups:` bullets in the run summary (and same-epic seam notes are added via `tickets.py note`). Ask Sofia to file any real follow-up in `backlog/` or the next epic.
3. **Resolve any blocked stories:** A `blocked` status is a safety stop — triggered by an irreversible ambiguity, security/external decision, ungrounded spec, or unresolved check failures after fixing. Read `blocked_reason` in Sofia's `what's next?` summary or the story's `<slug>-result.md` receipt, fix the gap (for example, update the story with Sofia), clear the block (`tickets.py mark <ref> draft` or `in-progress`), and re-run `bmad-agent-dev`.

Once you have verified the finished stories (or walked through them with `bmad-walkthrough`), tell Sofia which stories to mark `done`.

## Customize Unattended Behavior

Pass per-run flags directly in the prompt (`auto`, `orchestrate`, `review=low`, `review=high`, `review_model=<model>`) or invoke `bmad-customize` to persist defaults in `_bmad/custom/bmad-agent-dev.toml`. For exact override files and settings, see [Configuration](../reference/configuration.md). For full machine-readable contracts and exit states for external orchestrators (`bmad-agent-dev` `auto` mode and legacy `bmad-build-auto`), see [Autonomous Loop Contract](../reference/autonomous-loop-contract.md).
