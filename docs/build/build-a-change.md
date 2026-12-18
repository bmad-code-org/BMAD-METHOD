---
title: 'Build a Change'
description: Use bmad-agent-dev (Amelia) to draft a quick spec when needed, build directly from specs or tickets, verify and review per your settings, and emit compact result receipts.
sidebar:
  order: 2
---

The core implementation skill is `bmad-agent-dev` (Amelia). Give her a ticket, spec, issue link, or plain-English request and she inspects your code first, builds directly from specs or tickets without upfront code planning, drafts a quick spec with you when no spec is supplied, implements with behavior tests, runs your configured review pass, records truthful AC proof in a compact `<slug>-result.md` receipt, and commits locally.

:::note[Compatibility aliases]
`bmad-build` and `bmad-build-auto` remain installed as deprecated compatibility aliases that users, wrapper skills, and orchestrators (including `bmad-loop`) can still invoke by name (both emitting a one-line notice pointing to `bmad-agent-dev`). New sessions and docs should invoke `bmad-agent-dev` directly, where all dev capabilities (`BUILD`, `SIMPLIFY`, `REFACTOR`, `DEBUG`, `TEST`, `REVIEW`, `WALKTHROUGH`, `RETRO`) live.
:::

## Size the Work

Use the smallest amount of process that safely fits the change. If your request is a clear fix, refined story, or single bounded feature, hand it to `bmad-agent-dev`. If it spans multiple capabilities, unsettled multi-screen UX, or major architectural decisions, Amelia will flag that during recon and offer the right specialist ([Sofia](../agents/sofia-po.md), [Sally](../agents/sally-ux-designer.md), [Mary](../agents/mary-analyst.md), [John](../agents/john-pm.md), or [Winston](../agents/winston-architect.md)) in a fresh chat — or let you scope one bounded slice with her directly.

For a tiny edit you are comfortable reviewing yourself (like fixing a typo), skip skills and ask your coding agent directly.

## Run `bmad-agent-dev`

![The bmad-agent-dev run](/diagrams/build-run.svg)

### 1. Start a Fresh Chat

Open a **fresh chat** in your AI coding tool. Reusing a long conversation from another task mixes unrelated context and degrades both spec drafting and code review.

### 2. Give Amelia Your Input

Describe what you want, paste an issue link, point to a `spec-*.md` or user intent file, pass a ticket reference (`2.3`), or resume an existing result/plan file.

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
/bmad-agent-dev auto ticket 2.3 review=high
```

You can steer a single run in plain words or explicit options: `auto` / `unattended`, `orchestrate` (or `orchestrator=true|false`), `review=none|low|medium|high` (or any custom `review_levels` code), `review_model=<target>`, and `commit=local|none`.

### 3. Recon and Spec Readiness (No Upfront Code Plans)

Amelia reads any named ticket (`tickets.py find <ref>`), story, `spec-*.md`, existing `*-result.md`/`*-plan.md`, or intent file, linked `context:`/`references:`/`companions:`, plus `TESTING.md` and any relevant repo guides (`ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `docs/adr/`) if present. She traces callers and contracts first, then separates **spec readiness** from **review rigor**:

| Input state | What Amelia does | Files written |
| --- | --- | --- |
| **Ticket, story, `spec-*.md`, or user intent file** | Builds directly without an upfront code plan; pauses only if the code contradicts the spec or material requirements are open | Compact `<slug>-result.md` receipt at completion (spec/ticket stays immutable) |
| **Plain prompt with no ticket or spec** (`interactive`) | Loads `references/spec.md`: offers any fitting specialist skill if deeper discovery/slicing/UX/architecture fits better, skips Q&A when already clear (or asks concise defaults when open), writes `spec-<slug>.md`, and waits for your go-ahead | `spec-<slug>.md` (input) + `spec-<slug>-result.md` (output after build) |
| **Clear unambiguous prompt** (`auto`) | Proceeds directly to implementation without pausing | Local commit + summary (`status: blocked` if ambiguous) |

In `auto` mode, an ungrounded or ambiguous prompt with no ticket or spec halts cleanly with `status: blocked` and `blocked_reason`.

### 4. Draft a Quick Spec (Interactive Only)

When `references/spec.md` runs, Amelia never edits source or test files until you explicitly tell her to build:

1. **Scope check:** If recon shows the work needs deeper discovery, multi-story slicing, UX/design, architecture, or stress-testing first, she says so plainly and lets you choose between a fresh chat with a fitting installed specialist skill or scoping a single bounded slice with her.
2. **Code-grounded clarification:** If no material decisions are open, she skips questions and writes a brief spec straight away; otherwise she asks only the high-leverage unresolved decisions as a short numbered list with concrete recommended defaults grounded in the code.
3. **Spec and Ready Fork:** Once unresolved decisions clear, she writes a concise `spec-<slug>.md` (`## Intent & Invariants`, `## Requirements`, `## Verification` — no file-level code essay) and offers three explicit choices:
   - **Keep refining** anything in the spec
   - **Fresh-session handoff (recommended after a long discussion):** prints a copy-ready `/bmad-agent-dev <spec-path>` command and stops without editing code
   - **Build now** in the current session

### 5. Implement, Verify, and Review

Before editing, Amelia checks `git status` and current branch (asking before modifying files on `main`/`master` interactively, or halting `blocked` in `auto` mode without explicit consent) and records the full `HEAD` SHA as `baseline_revision` (calling `tickets.py mark <ref> in-progress --baseline <sha>` for ticketed work, keeping ticket files, `spec-*.md`, and user-supplied intent files immutable). She builds in vertical slices, runs scoped checks while iterating, reuses existing seams without refactoring unrelated legacy debt, and writes independent behavior tests against real code without weakening prior tests.

Every `BUILD`, `ORCHESTRATE`, `DEBUG`, and `REFACTOR` run executes repo checks and one review + verified fix pass using the requested review level (or your configured `workflow.review` default):

- **Deterministic repo checks & live runtime proof:** Runs configured `verify_commands` (replacing automatic discovery when set) or the full relevant repo verification suite fresh after the final edit, plus real running boundary checks (local app/UI/API/CLI with seeded or demo data) whenever user-visible or cross-layer behavior changes.
- **Bounded review (`review`, `review_levels`, and `review_model`):** All active levels in `[[workflow.review_levels]]` remain selectable per run or mid-session while `workflow.review` sets the default (`medium`): `medium` dispatches fresh-context reviewer subagent(s) scaled to the change's size, risk, and distinct subsystems (cold diff Pass 1 before spec/standards Pass 2, with zero finding quotas); `low` runs a fast inline two-pass review (zero subagents); `high` runs 4 parallel focused reviewers (2 cold + 2 contract/verification), recall-first 3-state verification, one verified fix pass, and 1 post-fix fresh gap sweep over the final diff; `none` skips review for throwaway spikes or external orchestrators. Customize levels by `code` (including per-level `model` targets, disabling a level, or adding new levels such as `xhigh`), or set top-level `workflow.review_model` (empty default uses default host subagents on the session model) to any model name, alias, family, or runtime/CLI dispatch target. Confirmed in-scope findings are fixed in one pass (with regression tests for subtle defects), followed by re-running verification checks and ensuring they pass. Run Amelia's dedicated `SIMPLIFY` command anytime for a post-build cleanup pass.
- **Unresolved failures:** If verification checks still fail on an unresolved root cause after fixing, Amelia stops and reports the failure (recording `status: blocked` via `tickets.py mark <ref> blocked --blocked "<reason>"` in non-interactive runs).
- **Orchestrated builds (`ORCHESTRATE` / `workflow.orchestrator`):** Pass `orchestrate` (or set `orchestrator = true`) for a large story, multi-story sequence, or epic so Amelia keeps parent context small as a conductor (`references/build-orchestrated.md`) — delegating exploration, fresh worker sessions/subagents (in isolated worktrees with a merger subagent on unblocked DAG frontiers), and post-review fixes while tracking progress and rolled-up AC proof in a durable `<stem>-result.md` receipt kept for `bmad-retrospective`. On multi-item runs, `low`/`medium` review runs once over the integration branch; `high` runs per-item review gates plus a final whole-branch review.

For a standalone review of a PR, another branch, or an extra pass, see [Review a Change](review-a-change.md).

### 6. Result Receipt, Commit, and Inspect

Whenever building against a ticket, `spec-*.md`, or user intent file, Amelia writes a compact `<slug>-result.md` receipt (beside tickets or specs inside `{initiative_folder}/`, or under `{initiative_folder}/` for repo docs outside the output folder and remote inputs; resuming an existing `*-plan.md` updates that file cleanly):

- **Frontmatter:** `title`, `ticket`, `status: built` (or `blocked` with `blocked_reason`), `interactive`, `review`, optional `review_model` (when set on `medium` or `high`), and `baseline_revision`
- **`## Verification & AC Proof`:** `| ID | Implementation (file:line) | Executed Test / Command | Observed Result |` citing every traced ID verbatim with post-edit evidence (marking unrun slow/external suites `NOT VERIFIED`)
- **`## Review`:** Review effort, reviewer model (when overridden on `medium` or `high`), verdict, and any 1-line pushbacks (when `review != "none"`)

Amelia marks ticketed work `status: built` via `tickets.py mark <ref> built`, commits only task files locally without pushing (per `workflow.commit`), and closes concisely with the receipt path, changed files, split diff stats (`prod +N/-M | tests +N/-M`), any `Ruling:` calls, any unverified risk or pushbacks, and 1-line `Follow-ups:` bullets for genuine pre-existing out-of-scope bugs.

:::caution[If Something Breaks]
If a commit causes unexpected problems, use `git revert HEAD` to undo it cleanly, then start a fresh chat and run `bmad-agent-dev` again with a revised approach.
:::

## What You Get

- Modified source files implementing the change
- Passing behavior tests (and cumulative prior-story tests)
- A clean local Git commit ready to push
- For ticketed or specced runs: an immutable spec alongside a compact `<slug>-result.md` receipt carrying `baseline_revision`, `## Verification & AC Proof`, and `## Review`, left at `status: built` until you mark the ticket done

To add dedicated API, E2E, or broader test suites after implementation, see [Test Completed Work](test-completed-work.md).

## Out-of-Scope Findings and Follow-Ups

Amelia fixes every verified in-scope defect during the run without hunting through untouched code or interrupting mid-build. When coding or review surfaces out-of-scope findings (pre-existing bugs, unrelated issues, or follow-up ideas), interactive runs list them as 1-line `Follow-ups:` at the end and ask whether to tackle any next, append them to `{initiative_folder}/deferred-work.md`, or ignore them; `auto` runs append real ones to `{initiative_folder}/deferred-work.md` and list them in `<slug>-result.md` and the closing summary (using `tickets.py note` when a later ticket depends on an interface or design decision).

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
| `bmad-agent-dev` | Draft a quick spec when needed, implement, test, and review any change or story interactively or in `auto` mode (this page) | `spec-<slug>.md` (when drafted), code, tests, `<slug>-result.md`, local commit |
| `bmad-code-review` | Review any diff, PR, or branch with `quick` or `thorough` review ([Review a Change](./review-a-change.md)) | Triaged findings, `## Code Review` record, optional fixes |
| `bmad-walkthrough` | Walk through a commit, PR, file, or directory step by step ([Walk Through a Change](./walk-through-a-change.md)) | Guided walkthrough and optional notes |
| `bmad-agent-po` | Replan after a mid-flight scope change ([Learn and Adjust](../learn/learn-and-adjust.md#a-change-mid-flight)) | Updated requirements and stories |
| `bmad-retrospective` | Improve agent checks, `REVIEW.md`, `CONTRIBUTING.md`, and lean `AGENTS.md` from any session, branch, or epic ([Finish an Epic](../learn/finish-an-epic.md)) | Approved check/doc diffs; compact epic retro & verdict |

## Tailoring Builds

Use `bmad-customize` to override `[workflow]` defaults in `_bmad/custom/bmad-agent-dev.toml` (`interactive`, `orchestrator`, `review`, `review_model`, `review_levels`, `commit`, `verify_commands`, `extra_review_lenses`, `on_complete`). See [Customize BMad](../customize/customize-bmad.md).
