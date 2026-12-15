---
title: Make a Small Change
description: 'Scenario: one clear, self-contained change handed straight to bmad-agent-dev with no planning documents.'
sidebar:
  order: 1
---

Use this route when you know what needs to change and the work is one clear, self-contained behavior with no shared decisions across multiple features. Most everyday fixes and small additions fit here and need no planning documents.

The example uses the [room booker](../start/how-bmad-works.md#the-example-app), an office meeting-room app. You want the room list to display each room's seating capacity next to its name.

![Make a Small Change: describe the change to bmad-agent-dev, answer what only you know, let it build, review and commit, then check the result. Every step is in Build and verify](/diagrams/scenario-small-change.svg)

## Steps

1. Hand the change to `bmad-agent-dev` in a fresh chat inside the repository, starting from a clean Git working tree.

   ```text wrap
   /bmad-agent-dev show each room's capacity next to its name in the room list
   ```

2. Answer only the product choices it cannot read from code, such as whether capacity should display as a plain number or alongside an icon; it inspects the repository for everything else.
3. Let it build: localized, low-risk fixes with no ticket or explicit acceptance criteria take the `LIGHT` tier and go straight to code with no plan file, whereas larger, riskier, ambiguous, or `CODEOWNERS`-protected changes take `HEAVY`, write a local `plan-<slug>.md`, and pause once at the Plan Gate for your approval before editing code.
4. Review what it reports once it writes the change and its tests, reviews its own diff, commits locally, and offers to open a pull request if the repository has a Git remote.
5. Verify the result yourself; because this change has no ticket on a board, there is nothing to mark done afterward.

[Build a Change](../build/build-a-change.md) walks through every step of a run. If you want to change when `bmad-agent-dev` pauses for plan approval or always require a plan, invoke `bmad-customize` and describe the rule you want; see [Customize BMad](../customize/customize-bmad.md).

## What You Have at the End

One local commit containing the change and its tests — plus a local `plan-<slug>.md` recording what was verified if the run took the `HEAVY` tier (`LIGHT` runs skip plan files). No initiative, epic, or story was created because the change did not need one.

## Want a Ticket First or Tracker Sync? (Sofia → Amelia)

If you want a quick change without an initiative, epic, or PRD — but still want to settle requirements before touching code or track the work on a board — start with [Sofia](../agents/sofia-po.md) (`bmad-agent-po`) before handing off to [Amelia](../agents/amelia-dev.md) (`bmad-agent-dev`).

Sofia creates a standalone ticket under `_bmad-output/backlog/story-<slug>.md` (or your configured Obeya folder, such as `_bmad-obeya/backlog/`) with zero initiative, epic, or PRD overhead. Use it when you want to work out requirements and edge cases first before editing code, or hand off a clean spec to a fresh interactive or headless (`auto`) Amelia session.

:::note[Tracker and Obeya Sync]
Amelia's local `*-plan.md` stays strictly local and is never pushed to an external tracker (Jira, Linear, or GitHub Issues). Creating a standalone ticket file through Sofia is how a quick change appears in your Obeya board and syncs to your configured tracker alongside Amelia's local build plan; see [Map Your Tracker to the Ticket Tree](../reference/map-your-tracker.md).
:::

| Route | Best for | Artifacts created | Tracker / Obeya sync |
| --- | --- | --- | --- |
| **Straight to Amelia** (`bmad-agent-dev`) | Clear, self-contained fix or small addition you want built right away | Code, tests, and local commit; local `plan-<slug>.md` on `HEAVY` runs only (`LIGHT` skips plans) | None (local plans are never pushed to external trackers) |
| **Sofia Standalone Ticket → Amelia** (`bmad-agent-po` → `bmad-agent-dev`) | Quick change where you want to work out requirements and edge cases first, hand off to `auto` mode, or track the work | `_bmad-output/backlog/story-<slug>.md` (or your Obeya folder) plus Amelia's local `<story-stem>-plan.md` | Tracked in your Obeya board; synced to Jira, Linear, or GitHub Issues via Sofia when an external tracker is configured |
| **Full Epic / Initiative Route** | Multi-feature work with shared UX, architecture, or cross-story dependencies | Initiative or epic spec, `tickets.toml`, refined story files, and per-story build plans | Yes — full hierarchy synced to your configured tracker |

## Skip Ahead When

The edit is a typo, a renamed label, or a minor formatting adjustment. Ask your AI coding tool directly; `bmad-agent-dev` stays out of obvious, low-risk edits.

## When It Turns Out Bigger

If the change touches multiple connected features, requires shared UX or technical decisions, or raises open questions only stakeholders can settle, stop before writing code. Switch to [Build from a Conversation](./build-from-a-conversation.md) or [Plan the Work](../plan/plan-the-work.md).

New to BMad? Follow [Build Your First Change](../start/build-your-first-change.md) to run your first build in an empty project.
