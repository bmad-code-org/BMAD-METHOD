---
title: 'Build a Change'
description: Use bmad-agent-dev (Amelia) to turn a request, issue, spec, or ticket into planned, implemented, tested, and reviewed code.
sidebar:
  order: 2
---

The core implementation skill is `bmad-agent-dev` (Amelia). Give her any expression of what you want — a sentence, an issue link, a spec, or a ticket from your tree — and she investigates your codebase and contracts, right-sizes the process (`LIGHT` or `HEAVY`), implements the change with behavior tests, verifies and reviews the result, and commits locally.

:::note[Compatibility aliases]
`bmad-build` and `bmad-build-auto` remain installed as deprecated compatibility aliases that users, wrapper skills, and orchestrators (including `bmad-loop`) can still invoke by name (emitting a one-line notice pointing to `bmad-agent-dev` in interactive mode only). New sessions and docs should invoke `bmad-agent-dev` directly, where all dev capabilities (`BUILD`, `SIMPLIFY`, `REFACTOR`, `DEBUG`, `TEST`, `REVIEW`, `WALKTHROUGH`, `RETRO`) live.
:::

## Size the Work

Use the smallest amount of process that safely fits the change. If your request spans one story, feature, or bug fix, hand it to `bmad-agent-dev`. If it spans multiple capabilities or shared contracts, plan it first with [Sofia](../agents/sofia-po.md) or [John](../agents/john-pm.md); see [How BMad Works](../start/how-bmad-works.md).

For a tiny edit you are comfortable reviewing yourself (like fixing a typo), skip skills and ask your coding agent directly.

## Run `bmad-agent-dev`

![The bmad-agent-dev run](/diagrams/build-run.svg)

### 1. Start a Fresh Chat

Open a **fresh chat** in your AI coding tool. Reusing a long conversation from another task mixes unrelated context and degrades planning and review quality.

### 2. Give Amelia Your Intent

Describe what you want before, with, or after the command. A rough paragraph, a GitHub issue link, a spec path, an existing plan path, or a ticket reference all work.

```text
/bmad-agent-dev Fix the login validation bug that allows empty passwords.
```

```text
/bmad-agent-dev Fix https://github.com/org/repo/issues/42.
```

```text
/bmad-agent-dev build 2.3
```

```text
/bmad-agent-dev auto ticket 2.3 review=thorough
```

You can steer a single run in plain words or explicit options: `auto` / `unattended`, `max_loops=<n>`, and `review=quick|thorough|none`.

### 3. Recon and `LIGHT` vs. `HEAVY` Triage

Amelia reads any named ticket (`tickets.py find <ref>`), story file, existing plan (verifying its `ticket:` matches before resuming), `AGENTS.md`, governing `context:`/`companions:`, triggered repo-native contracts (`CONTRIBUTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `SECURITY.md`, `CODEOWNERS`), and prior sibling plans' intent and design sections. She traces live callers, DI/event bindings, and shared helpers before deciding how much process the change warrants:

| Tier | When it applies | What it does |
| --- | --- | --- |
| `LIGHT` | Localized, low-risk fix with **no ticket**, **no explicit ACs**, and **no planning checkpoint** | Skips plan files and built-in review; fixes directly, adds a regression test, runs configured `verify_commands` or scoped checks, commits locally, and reports concisely |
| `HEAVY` | **Any ticket** (`tickets.toml` entry, fleshed or unfleshed), **any explicit ACs**, `CODEOWNERS`-protected paths, planning checkpoints, or risky/ambiguous work (persistence, concurrency, auth/security, migrations, public APIs, CI/test-harness or review-policy edits, brownfield blast radius, one-way doors, or compiler-unverifiable invariants) | Writes a persistent `<type>-<slug>-plan.md` (or `plan-<slug>.md` standalone) with verbatim traced IDs, pauses for plan approval in `interactive` mode, implements, simplifies, verifies, reviews, records AC proof and review results, and updates plan status |

`LIGHT` ratchets permanently up to `HEAVY` if risk or broader blast radius emerges mid-work; a `HEAVY` run never downgrades.

### 4. Approve the Plan (`HEAVY`, Interactive Mode)

For a new `HEAVY` plan, Amelia writes frontmatter (`title`, exact `ticket` ID, `status: ready-for-dev`, full `baseline_revision` SHA, verbatim `context:`). When a refined PO story already defines Intent, Invariants, ACs, and Verification, she keeps the plan thin (traced IDs, touched seams, and verification commands); otherwise she writes four concise sections:

- `## Intent & Invariants`: 1–3 sentences, binding invariants, `Must not change` boundaries, every traced ID (`REQ-*`, `CAP-*`, `INV-*`, `OKR-*`, `AC-*`) listed individually and verbatim, and a compact contract-only `I/O & Edge-Case Matrix` when behavior has non-trivial inputs, boundaries, or errors
- `## Design & Files`: paths, contracts, callers/blast radius, reused seams, and edge cases
- `## Acceptance Criteria`: verbatim story ACs or testable derived ACs
- `## Verification Plan`: exact scoped and cumulative lint, typecheck, and test commands

In `interactive` mode (the default), Amelia leaves code and tests untouched, reports the plan path, asks one open question if the core goal is still unclear or batches independent owner-decisions as numbered concrete proposals with affirmative defaults, and waits for your approval. In `auto` mode, she proceeds straight to implementation unless the prompt requests `Halt after planning.` or `tickets.toml` sets `plan_checkpoint = true` on a new plan.

### 5. Implement, Verify, and Review

Once approved, Amelia marks ticketed work `in-progress` via `tickets.py mark <ref> in-progress` (keeping story files immutable), reuses existing seams without refactoring unrelated legacy debt, and writes behavior tests at public seams without weakening prior-story tests.

She then runs up to `max_loops` (default `2`) verification and review passes with a 2-strike brake:

- **Deterministic checks and hooks:** Runs `verify_commands` or repository check, lint, type, and test commands from `AGENTS.md` or project config plus cumulative tests. When enabled in `_bmad/custom/hooks.toml` (`off`, `advisory`, or `block`), bounded `Stop` checks verify ticket status, plan invariants, verbatim AC proof, review record presence, added-diff hygiene (skipped tests, stubs, unexplained `src/` suppressions), and fast touched-file lint checks across Claude Code, Antigravity, Codex, and Cursor, while compaction context survival runs on Claude Code (`PreCompact` and `SessionStart`) and Codex (`SessionStart`).
- **Pre-review simplify & bounded review (`review` selector):** Once checks pass, Amelia scans the code diff for dead code, leftovers from earlier attempts, code that only made sense earlier in the change, duplicated logic to share, or shortcuts taken, simplifies what she finds, and re-runs checks. Built-in review defaults to `quick` (inline review over all changes since `baseline_revision`, honoring base-branch `REVIEW.md`, zero subagents, zero padded finding quotas). Set `thorough` for a single pointer-only fresh-context blind reviewer, or `none` for throwaway spikes and external orchestrator review loops. Every finding is fixed or accounted for with a 1-line pushback and code refutation.
- **Exhausted loops:** If checks stay red after `max_loops`, Amelia records `status: blocked` via `tickets.py mark <ref> blocked --blocked "<reason>"` (with failing output) and stops.

For a standalone review of a PR, another branch, or an extra pass, see [Review a Change](review-a-change.md).

### 6. AC Proof, Commit, and Inspect

On `HEAVY` runs, Amelia appends `## Verification & AC Proof` (`| ID | Implementation (file:line) | Executed Test / Command | Observed Result |`) citing every traced ID verbatim with post-edit evidence (including executed or distinct rendered non-default UI state checks for error/empty/guard ACs, marking unrun slow/external suites `NOT VERIFIED`) and `## Review` (mode, verdict, and any 1-line pushbacks), marks `status: built` via `tickets.py mark <ref> built`, commits locally without pushing, and closes concisely with changed files, split diff stats (`prod +N/-M | tests +N/-M`), any unverified risk or pushbacks, and 1-line `Follow-ups:` bullets for genuine pre-existing out-of-scope bugs.

:::caution[If Something Breaks]
If a commit causes unexpected problems, use `git revert HEAD` to undo it cleanly, then start a fresh chat and run `bmad-agent-dev` again with a revised approach.
:::

## What You Get

- Modified source files implementing the change
- Passing behavior tests (and cumulative prior-story tests)
- A clean local Git commit ready to push
- On `HEAVY` work: a persisted build plan with `baseline_revision`, traced IDs, and `## Verification & AC Proof`, left at `status: built` until you mark the ticket done

To add dedicated API, E2E, or broader test suites after implementation, see [Test Completed Work](test-completed-work.md).

## Follow-Ups Instead of Sidecar Ledgers

Amelia fixes every verified in-scope defect during the run. When she spots a genuine pre-existing bug outside the current scope, she surfaces it as a 1-line `Follow-ups:` bullet in the closing summary (and uses `tickets.py note` when a later ticket in the same epic depends on a seam decision). Promote follow-ups worth tracking into `backlog/` or the next epic with Sofia rather than accumulating stale sidecar files.

## When to Plan First

Step up to Sofia, John, [Sally](../agents/sally-ux-designer.md), or [Winston](../agents/winston-architect.md) before running `bmad-agent-dev` when:

- The work spans multiple systems or needs coordinated changes across many epics
- Scope is still fuzzy and stakeholders need to align on requirements first
- The team needs shared UX specs or technical contracts written down before coding
- Clarifying the request keeps uncovering contradictions one session cannot resolve

Bigger features become an ordered chain of builds, one per story. Use `bmad-agent-dev` interactively for early, risky, or pattern-setting stories; once patterns are settled, run `bmad-agent-dev` in `auto` mode for well-specified follow-on stories (see [Autonomous Development Loops](./autonomous-development-loops.md)).

## Implementation and Verification Skills

| Skill | Purpose | Produces |
| --- | --- | --- |
| `bmad-agent-dev` | Plan, implement, test, and review any change or story interactively or in `auto` mode (this page) | Plan (on `HEAVY`), code, tests, AC proof, local commit |
| `bmad-code-review` | Review any diff, PR, or branch with `quick`, `thorough`, or `cross-model` review ([Review a Change](./review-a-change.md)) | Triaged findings, `## Code Review` record, optional fixes |
| `bmad-walkthrough` | Walk through a commit, PR, file, or directory step by step ([Walk Through a Change](./walk-through-a-change.md)) | Guided walkthrough and optional notes |
| `bmad-agent-po` | Replan after a mid-flight scope change ([Learn and Adjust](../learn/learn-and-adjust.md#a-change-mid-flight)) | Updated requirements and stories |
| `bmad-retrospective` | Improve agent checks, `REVIEW.md`, `CONTRIBUTING.md`, and lean `AGENTS.md` from any session, branch, or epic ([Finish an Epic](../learn/finish-an-epic.md)) | Approved check/doc diffs; compact epic retro & verdict |

## Tailoring Builds and Hooks

Use `bmad-customize` to override `[workflow]` defaults in `_bmad/custom/bmad-agent-dev.toml` (`mode`, `max_loops`, `review`, `verify_commands`, `extra_review_lenses`, `on_complete`) or configure deterministic repository hooks in `_bmad/custom/hooks.toml` (`off`, `advisory`, or `block`). See [Customize BMad](../customize/customize-bmad.md).
