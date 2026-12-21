---
title: Build and Verify
description: 'The Build and verify activity: work with Amelia (bmad-agent-dev) and verification skills to turn planned stories and direct requests into reviewed, committed code.'
sidebar:
  order: 1
---

Use this page to see how a planned story, a multi-story epic, or a direct request with no ticket becomes reviewed, committed code. Every change runs through the same verify-and-review loop, either one story at a time (`BUILD`) or orchestrated across fresh workers (`ORCHESTRATE`).

| | Build and verify |
| --- | --- |
| **You start with** | One change a person can verify end to end, or a ready story from your ticket tree |
| **You produce** | Updated code and behavior tests, a local Git commit, and (for ticketed or specced runs) a compact `<slug>-result.md` file with AC proof and status |
| **It is done when** | You check the result and mark the story done; the build itself stops at `built` |
| **Skip it when** | The edit is tiny and low risk: ask your AI coding tool directly |
| **What comes next** | The next ready story, or [Learn and Adjust](../learn/learn-and-adjust.md) when an epic finishes |

## Start with Amelia (or Pick a Verification Skill)

Start a fresh chat with [Amelia, Developer](../agents/amelia-dev.md) (`bmad-agent-dev`) for all implementation work — interactive or unattended — or invoke a focused verification skill directly:

| You want | Skill | Page |
| --- | --- | --- |
| Draft a quick spec when needed, implement, test, and review a story or direct change | `bmad-agent-dev` (`BUILD`) | [Build a Change](./build-a-change.md) |
| Orchestrate a large story, multi-story sequence, or epic via fresh workers/worktrees | `bmad-agent-dev` (`ORCHESTRATE`) | [Build a Change](./build-a-change.md) |
| Run ready stories unattended (`auto` mode) | `bmad-agent-dev` (`auto`) | [Autonomous Development Loops](./autonomous-development-loops.md) |
| Repro-first debugging, safe refactoring, or post-build diff cleanup | `bmad-agent-dev` (`DEBUG` / `REFACTOR` / `SIMPLIFY`) | [Amelia, Developer](../agents/amelia-dev.md) |
| Review a PR or built story, recheck fixes, or audit existing code | `bmad-code-review` | [Review a Change](./review-a-change.md) |
| Understand a change or unfamiliar code block by block | `bmad-walkthrough` | [Walk Through a Change](./walk-through-a-change.md) |
| Add black-box E2E, API, or browser test coverage | `bmad-agent-dev` (`TEST`) or TEA | [Test Completed Work](./test-completed-work.md) |

## Build One Story at a Time

Start a fresh chat on a feature branch with a clean Git working tree (Amelia guards `main`/`master` before editing and asks interactively — or halts `blocked` in `auto` mode — rather than landing work directly on `main`). Then name the story you want to build, such as the first story of epic 2:

```text wrap
/bmad-agent-dev build 2.1
```

When you name a story directly, Amelia builds it even if an earlier story has not finished yet. Ask [Sofia](../agents/sofia-po.md) `what's next?` first to see what is ready, or describe any change directly without a ticket. See [Build a Change](./build-a-change.md) for how spec readiness, quick spec drafting, verification, review, and `<slug>-result.md` result files work inside a run.

As a ticketed story progresses, its local result file (`story-<slug>-result.md`, or legacy `*-plan.md`) records its status so you can pause and resume in a fresh chat anytime:

| Status | Meaning |
| --- | --- |
| `draft` | Legacy draft status (from `bmad-build` / `bmad-build-auto`) |
| `ready-for-dev` | Spec/checkpoint written and awaiting approval (or ready for implementation in a fresh chat) |
| `in-progress` | Code and tests are being written |
| `in-review` | Legacy review status written by `bmad-build` / `bmad-build-auto` while review fixes are underway |
| `built` | Implementation, tests, review, AC proof, and local commit finished; waiting for your acceptance |
| `blocked` | Halted on an unresolved blocker or check failure, with `blocked_reason` recorded |

Amelia runs a `medium` two-pass fresh-context review by default (scaling reviewer subagents to change size, risk, and distinct subsystems, with `none`, `low`, `high`, and customizable `[[workflow.review_levels]]`, plus optional `review_model` / per-level `model` targets for subagent review levels). After any session, branch, or finished epic, `bmad-retrospective` turns recurring friction into better automated checks, rules, and context (plus an epic verdict when wrapping up an epic).

Once you have verified the result, tell Sofia to mark the story done:

```text wrap
/bmad-agent-po mark story 2.1 done
```

A build never marks its own story done; acceptance stays your call. A story at `built` already unblocks dependent stories so work keeps moving while you review. Keep the result files (`story-<slug>-result.md`, or legacy `*-plan.md`) in your store because they hold each story's status and the evidence the epic retrospective reads later.

:::note[Example: the room booker]
In the [room booker](../start/how-bmad-works.md#the-example-app), an office meeting-room app:

**You:**

```text wrap
/bmad-agent-dev build story 1.2
```

**Amelia (`bmad-agent-dev`):** Reads `story-door-check-in.md` and live room-check-in callers, spots one edge-case gap the story did not specify (may anyone at the door check in, or only invited guests?), and asks before editing.

**You:** Anyone at the door. Go ahead.

**Amelia (`bmad-agent-dev`):** Marks `in-progress` with `baseline_revision`, implements the change and independent behavior tests, runs the full relevant verification suite fresh plus live runtime boundary checks and `medium` review, writes `story-door-check-in-result.md` (`## Verification & AC Proof` and `## Review`), commits task-scoped files locally, and marks `status: built`.

After testing on a tablet, you tell Sofia:

```text wrap
/bmad-agent-po mark story 1.2 done
```
:::

## Branches and Pull Requests

`bmad-agent-dev` checks `git status` and current branch before editing (asking once interactively or halting `blocked` in `auto` mode if `main`/`master` is checked out without consent), commits only task-scoped files locally, and never pushes without your permission:

| Strategy | How it works |
| --- | --- |
| One branch per epic (most common) | Create a branch for the epic (`epic/door-check-in`), build its stories in order on that branch, and open one pull request per epic (or rebase/cherry-pick) after running the retrospective |
| One branch and PR per story | For larger stories or teams that prefer small PRs, branch per story (`story/1.2-door-check-in`) and open a PR right after each story finishes |
| Parallel epics with worktrees | When two engineers or two agents work on independent epics at the same time, use separate Git worktrees (one branch per worktree) so each session keeps a clean working tree without colliding |

Once you are happy with a finished build, ask your agent to push the branch and open a pull request, or run `bmad-walkthrough` first to inspect the diff step by step.

## Run Stories Unattended

Build the early, foundational stories interactively with `bmad-agent-dev` so you set the code patterns carefully. Once those patterns are settled and the remaining stories have clear acceptance criteria, run `bmad-agent-dev` in `auto` mode (directly one story per invocation, via built-in `ORCHESTRATE` to coordinate an epic across fresh depth-1 workers and git worktrees, or via an external orchestrator such as `bmad-loop`).

Ask Sofia to review the story set before starting an unattended batch, because nobody answers questions mid-run. Any story marked as needing a human step (`hitl: true`) is skipped by orchestrators, and `Halt after planning.` (or `plan_checkpoint = true` on unrefined entries) pauses at `ready-for-dev` for human approval. If a run hits an irreversible ambiguity, a non-reproducible bug, or an unresolved check failure, it marks the story `blocked` with `blocked_reason` so you can fix the gap and resume.

For a practical walkthrough of running unattended loops with Amelia and inspecting their output, see [Autonomous Development Loops](./autonomous-development-loops.md).
