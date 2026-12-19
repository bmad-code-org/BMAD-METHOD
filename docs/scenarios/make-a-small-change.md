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

1. Hand the change to `bmad-agent-dev` in a fresh chat inside the repository, starting from a clean feature branch (Amelia checks `git status` and asks once before modifying files directly on `main` or `master`).

   ```text wrap
   /bmad-agent-dev show each room's capacity next to its name in the room list
   ```

2. Answer only the behavior choices it cannot read from code, such as whether capacity should display as a plain number or alongside an icon; it inspects the repository for everything else.
3. Let it build: supplied specs or tickets go straight to code, tests, review, and commit without an upfront file-level code plan. For a plain prompt with no spec, Amelia drafts a concise `spec-<slug>.md` with you first (skipping unnecessary questions when already clear, then offering to keep refining, grab a fresh-session handoff prompt, or build now). On reported bugs, she confirms how the defect manifests and checks reproduction on `HEAD` before speccing or editing code (stopping if expected behavior already holds, or asking how to proceed when it cannot be reproduced locally).
4. Review what it reports once it writes the change and its tests, runs your configured review pass, and commits task-scoped files locally (without pushing): clickable result and changed file paths, split diff stats (`prod +N/-M | tests +N/-M`), verification results, any `Ruling:` calls, and `Follow-ups:`.
5. Verify the result yourself; because this change has no ticket on a board, there is nothing to mark done afterward.

[Build a Change](../build/build-a-change.md) walks through every step of a run (plus `DEBUG`, `REFACTOR`, `SIMPLIFY`, `TEST`, and `ORCHESTRATE`). Pass per-run flags inline (`review=none|low|medium|high`, `review_model=<target>`, `commit=none`), or invoke `bmad-customize` to persist defaults and custom `review_levels`; see [Customize BMad](../customize/customize-bmad.md).

## What You Have at the End

One local commit containing the change and its tests — plus `spec-<slug>.md` and a compact `spec-<slug>-result.md` file when drafting a spec together. No initiative, epic, or story was created because the change did not need one.

## Want a Ticket First or Tracker Sync? (Sofia → Amelia)

If you want a quick change without an initiative, epic, or PRD — but still want formal EARS requirements or board tracking — start with [Sofia](../agents/sofia-po.md) (`bmad-agent-po`) before handing off to [Amelia](../agents/amelia-dev.md) (`bmad-agent-dev`).

Sofia creates a standalone ticket under `_bmad-output/backlog/story-<slug>.md` (or your configured Obeya folder, such as `_bmad-obeya/backlog/`) with zero initiative, epic, or PRD overhead. Use it when you want to track the work on your Obeya board or hand a refined story directly to an interactive or headless (`auto`) Amelia session.

:::note[Tracker and Obeya Sync]
Amelia's local `spec-<slug>.md` and `*-result.md` result files stay strictly local and are never pushed to an external tracker (Jira, Linear, or GitHub Issues). Creating a standalone ticket file through Sofia is how a quick change appears in your Obeya board and syncs to your configured tracker alongside Amelia's local result file; see [Map Your Tracker to the Ticket Tree](../reference/map-your-tracker.md).
:::

| Route | Best for | Artifacts created | Tracker / Obeya sync |
| --- | --- | --- | --- |
| **Straight to Amelia** (`bmad-agent-dev`) | Clear fix or single-slice feature you want specified and built without board tracking | Code, tests, and local commit (plus `spec-<slug>.md` and `spec-<slug>-result.md` when drafting a spec) | None (local files are never pushed to external trackers) |
| **Sofia Standalone Ticket → Amelia** (`bmad-agent-po` → `bmad-agent-dev`) | Quick change you want formally refined in `backlog/`, tracked on a board, or handed to `auto` mode | `_bmad-output/backlog/story-<slug>.md` (or your Obeya folder) plus Amelia's local `<story-stem>-result.md` | Tracked in your Obeya board; synced to Jira, Linear, or GitHub Issues via Sofia when an external tracker is configured |
| **Full Epic / Initiative Route** | Multi-feature work with shared UX, architecture, or cross-story dependencies | Initiative or epic spec, `tickets.toml`, refined story files, and per-story result files | Yes — full hierarchy synced to your configured tracker |

## Skip Ahead When

The edit is a typo, a renamed label, or a minor formatting adjustment. Ask your AI coding tool directly; `bmad-agent-dev` stays out of obvious, low-risk edits.

## When It Turns Out Bigger

If the change touches multiple connected features, requires shared UX or technical decisions, or raises open questions only stakeholders can settle, stop before writing code. Switch to [Build from a Conversation](./build-from-a-conversation.md) or [Plan the Work](../plan/plan-the-work.md).

New to BMad? Follow [Build Your First Change](../start/build-your-first-change.md) to run your first build in an empty project.
