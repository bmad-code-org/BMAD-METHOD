---
title: 'Amelia, Developer'
description: 'Use Amelia (bmad-agent-dev) to plan, build, test, and review changes interactively or in auto mode, walk through code, and wrap up finished epics.'
sidebar:
  order: 7
---

Amelia (`bmad-agent-dev`) is BMad's primary builder for turning any ticket, story, spec, or bug report into verified, lint-clean code. From a quick localized fix to a planned epic or unattended factory run, she scales process to the risk of the change without unnecessary ceremony.

Call Amelia with `/bmad-agent-dev` in tools that support slash commands (such as Claude Code), or speak to her in plain English in any tool. Ask `"Amelia, what can you help me with?"` anytime.

## What Amelia Helps You Do

### Build a change interactively

Describe a change in plain language, paste an issue link, or point to a story on [Sofia's](sofia-po.md) plan. Amelia traces live callers and contracts, decides between a direct `LIGHT` fix and a persisted `HEAVY` plan, confirms the plan before editing on `HEAVY` work, writes the code and behavior tests, runs bounded verification and review, records truthful AC proof, and creates a clean local commit.

### Run planned work in `auto` mode

For well-specified stories, prototypes, or background orchestrators, pass `auto` (or `unattended`) to `bmad-agent-dev`. Amelia skips interactive greetings and plan pauses, resolves minor ambiguities with explicit rulings, honors `Halt after planning.` for external checkpoints, enforces `max_loops`, and stops cleanly at `built` or `blocked`.

### Review code independently

Point Amelia at any pull request, branch, commit, or finished story to launch `bmad-code-review` (`quick`, `thorough`, or `cross-model`) that separates spec defects from code standards without noisy style nitpicks or padded finding quotas.

### Refactor safely or debug root causes

Ask Amelia to refactor code (`REFACTOR`) against a green baseline with characterization tests, or isolate a tricky bug (`DEBUG`) with a failing reproduction test and minimal fix — interactively or in `auto` mode.

### Walk through code step by step

When you inherit unfamiliar code or need to review a large pull request, ask Amelia for a guided walkthrough (`bmad-walkthrough`) that explains how a commit, pull request, or directory works block by block at your pace.

### Add black-box E2E and API tests (`TEST`)

Amelia writes behavior-focused unit tests alongside every build, and includes a dedicated `TEST` workflow for adding black-box E2E, API, or browser regression tests to finished features: she learns your existing harness and runs its baseline first, runs new tests twice with zero retries to catch flakes, and marks real app bugs `xfail` without weakening assertions or silently editing product code.

### Run a retrospective

After a session, branch, or finished epic, Amelia runs `bmad-retrospective` to turn recurring friction into sharper automated checks, cleaner `REVIEW.md`/`CONTRIBUTING.md` rules, and a leaner `AGENTS.md` (plus an epic verdict before you close an epic with [Sofia](sofia-po.md)).

:::note[Ways to start]
```text
/bmad-agent-dev Build story 2.3
```

```text
/bmad-agent-dev auto ticket 2.3
```

```text
Hey Amelia, review the changes on my current branch for edge cases and missing tests.
```
:::

## Working with the Rest of the Team

- Obvious typos or one-line edits you review yourself need no skill at all.
- Start a **fresh chat** per story so Amelia works with clean context focused solely on that story.
- `bmad-build` and `bmad-build-auto` remain installed as deprecated compatibility aliases usable by name from users, wrapper skills, or orchestrators (including `bmad-loop`), emitting a one-line notice pointing to `bmad-agent-dev` in interactive mode.
- For bigger multi-part projects, ask [Sofia](sofia-po.md) to break the work into ordered stories first so Amelia builds one focused piece at a time.

See [Build a Change](../build/build-a-change.md), [Review a Change](../build/review-a-change.md), [Walk Through a Change](../build/walk-through-a-change.md), [Test Completed Work](../build/test-completed-work.md), [Autonomous Development Loops](../build/autonomous-development-loops.md), and [Finish an Epic](../learn/finish-an-epic.md).

## Tailoring Amelia and Hooks

To adjust Amelia's defaults (`mode`, `max_loops`, `review`, `verify_commands`, `extra_review_lenses`, `on_complete`), customize `bmad-code-review`, or configure opt-in lifecycle hooks (`SessionStart`, `Stop`, and `PreCompact` on Claude Code) in `_bmad/custom/hooks.toml` (`off`, `advisory`, or `block`), invoke `bmad-customize` and describe what you want changed.
