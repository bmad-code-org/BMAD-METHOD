---
title: 'Amelia, Developer'
description: 'Use Amelia (bmad-agent-dev) to draft quick specs, build or orchestrate changes, simplify, refactor, debug, test, and review interactively or in auto mode, walk through code, and wrap up finished epics.'
sidebar:
  order: 7
---

Amelia (`bmad-agent-dev`) is BMad's primary builder for turning any ticket, story, spec, or bug report into verified, lint-clean code. From a quick localized fix to a planned epic or unattended factory run, she scales process to the risk of the change without unnecessary ceremony.

Call Amelia with `/bmad-agent-dev` in tools that support slash commands (such as Claude Code), or speak to her in plain English in any tool. Ask `"Amelia, what can you help me with?"` anytime.

## What Amelia Helps You Do

### Build a change interactively (`BUILD`)

Describe a change in plain language, paste an issue link, point to a spec or [Sofia](sofia-po.md) story, or pass external PR comments. Amelia reads relevant code, linked `context:`/`references:` docs (auto-discovering unlinked `<folder>/<folder>.md` primary docs such as `research-*/` reports in your initiative or epic folder), and repo guides (`TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `docs/adr/`) first. If you bring a spec, ticket, or intent file, she builds directly with no upfront code plan; if you start from a plain prompt without one, she drafts a quick `spec-<slug>.md` with you (skipping unnecessary questions when already clear, or offering a specialist in a fresh chat if scope is bigger) and lets you refine, grab a fresh-session handoff prompt, or build now. On reported bugs, she confirms how the defect manifests and checks reproduction on `HEAD` at the real symptom seam before speccing or editing code (stopping with observed evidence if expected behavior already holds, asking interactively how to proceed when it cannot be reproduced locally, or halting `blocked` in `auto` mode).

Before editing, Amelia guards `main`/`master` (asking once whether to cut a feature branch) and checks `git status`. She implements in vertical slices with independent behavior tests, runs the full relevant verification suite fresh plus live local app/UI/API/CLI boundary verification with seeded or demo data when user-visible behavior changes (recording unrun checks as `NOT VERIFIED`), runs your configured review pass (`none`, `low`, `medium` default, `high`, or custom `[[workflow.review_levels]]`, with optional `review_model`), writes a compact `<slug>-result.md` file for ticketed/specced work (with `## Verification & AC Proof`, `## Review` when review runs, and any `Ruling:` calls), commits task-scoped files locally per `workflow.commit` (never pushing), and asks how to handle any out-of-scope `Follow-ups:` at the end.

### Orchestrate large stories or epics (`ORCHESTRATE`)

Pass `orchestrate` (or set `orchestrator = true`) — interactively or in `auto` mode — when you want Amelia to act as a conductor across a large story, multi-story sequence, or epic while keeping parent context small. She tracks progress in a live `<stem>-result.md` (or `epic-<slug>-result.md`) result file for compaction-safe resume, delegates work to depth-1 child workers (`interactive=false`, `orchestrator=false`, `review=none`), runs independent DAG frontier items concurrently in isolated git worktrees with a merger subagent when `commit=local` (or sequentially / soft-resetting merged worktrees when `commit=none`), runs single-gate (`low`/`medium`) or per-item + whole-branch (`high`) review, and writes rolled-up AC proof at closeout.

### Run planned work in `auto` mode

For well-specified stories, prototypes, or background orchestrators, pass `auto` (or `unattended` / `interactive=false`) to `bmad-agent-dev`. Amelia skips interactive greetings and pauses, enforces the `main`/`master` branch guard and defect repro gate (halting `status: blocked` if unmet), records minor local judgment calls as `Ruling:` entries, honors `Halt after planning.` and `plan_checkpoint` / `done_checkpoint`, reports any separate verified issues and writes to `deferred-work.md` only on request, runs one review + verified fix pass, and stops cleanly at `ready-for-dev` (on planning checkpoints), `built`, or `blocked` with a 5-key JSON summary.

### Review code independently (`REVIEW`)

Ask Amelia to run [`bmad-code-review`](../build/review-a-change.md) on a pull request, local change, or built story, or to audit existing code. Choose `low`, `medium` (default), or `high`. To act on comments someone has already left, give those comments to Amelia with `BUILD`.

### Simplify diffs, refactor safely, or debug root causes (`SIMPLIFY`, `REFACTOR`, `DEBUG`)

- **`SIMPLIFY`:** Audits a completed working diff or branch diff for dead code, leftover shortcuts, and unnecessary indirection without changing behavior or weakening tests, leaving simplified edits uncommitted for review.
- **`REFACTOR`:** Verifies a green baseline first, adds characterization tests where coverage is missing, and refactors in small behavior-preserving steps before verification and review.
- **`DEBUG`:** Confirms how a bug manifests and checks reproduction on `HEAD` at the real symptom seam before forming theories or editing code (stopping if expected behavior already holds, asking interactively when locally unreproducible, or halting `blocked` in `auto` mode), tests 2–4 ranked hypotheses, writes a regression test, escalates after 3 failed fix attempts, and re-runs the original un-minimized repro.

### Walk through code step by step (`WALKTHROUGH`)

When you inherit unfamiliar code or need to review a large pull request, ask Amelia for a guided walkthrough (`bmad-walkthrough`) that explains how a commit, pull request, or directory works block by block at your pace.

### Add black-box E2E and API tests (`TEST`)

Amelia writes behavior-focused unit tests alongside every build, and includes a dedicated `TEST` workflow for adding black-box E2E, API, or browser regression tests to finished features: she keeps tickets read-only, learns your existing harness and runs its baseline first, guards `main`/`master`, runs new tests twice with zero retries to catch flakes, and marks real app bugs `xfail` without weakening assertions or silently editing product code.

### Run a retrospective (`RETRO`)

After a session, branch, or finished epic, Amelia runs `bmad-retrospective` to turn recurring friction into sharper automated checks, cleaner `REVIEW.md`/`CONTRIBUTING.md`/`TESTING.md`/`GLOSSARY.md` rules, and a leaner `AGENTS.md` (plus an epic verdict before you close an epic with [Sofia](sofia-po.md)).

:::note[Ways to start]
```text
/bmad-agent-dev Build story 2.3
```

```text
/bmad-agent-dev orchestrate epic-checkout review=high
```

```text
/bmad-agent-dev auto ticket 2.3
```

```text
/bmad-agent-dev debug why invoice rounding fails on negative tax rates
```

```text
/bmad-agent-dev simplify my current branch diff
```

```text
Hey Amelia, review the changes on my current branch for edge cases and missing tests.
```
:::

## Working with the Rest of the Team

- Obvious typos or one-line edits you review yourself need no skill at all.
- Start a **fresh chat** per story so Amelia works with clean context focused solely on that story.
- `bmad-build` and `bmad-build-auto` remain installed solely as deprecated compatibility aliases for existing by-name scripts or legacy `bmad-loop` harnesses (both emit a notice pointing to `bmad-agent-dev`). Always use `bmad-agent-dev` for new sessions.
- For bigger multi-part projects, ask [Sofia](sofia-po.md) to break the work into ordered stories first so Amelia builds one focused piece at a time.

See [Build a Change](../build/build-a-change.md), [Review a Change](../build/review-a-change.md), [Walk Through a Change](../build/walk-through-a-change.md), [Test Completed Work](../build/test-completed-work.md), [Autonomous Development Loops](../build/autonomous-development-loops.md), and [Finish an Epic](../learn/finish-an-epic.md).

## Tailoring Amelia

To adjust Amelia's defaults (`interactive`, `orchestrator`, `review`, `review_model`, `review_levels`, `commit`, `verify_commands`, `extra_review_lenses`, `on_complete`) or customize `bmad-code-review`, invoke `bmad-customize` and describe what you want changed.
