---
title: 'Build a Change'
description: Use bmad-agent-dev (Amelia) to draft a quick spec when needed, build directly from specs or tickets, verify and review per your settings, and emit compact result files.
sidebar:
  order: 2
---

The core implementation skill is `bmad-agent-dev` (Amelia). Give her a ticket, spec, issue link, or plain-English request and she inspects your code first, builds directly from specs or tickets without upfront code planning, drafts a quick spec with you when no spec is supplied, implements with behavior tests, runs your configured review pass, records truthful AC proof in a compact `<slug>-result.md` file, and commits locally.

:::note[Compatibility aliases]
`bmad-build` and `bmad-build-auto` remain installed solely as deprecated compatibility aliases for existing by-name scripts or legacy `bmad-loop` harnesses (both emit a one-line notice pointing to `bmad-agent-dev`). Always use `bmad-agent-dev` for new sessions, where all dev capabilities (`BUILD`, `ORCHESTRATE`, `SIMPLIFY`, `REFACTOR`, `DEBUG`, `TEST`, `REVIEW`, `WALKTHROUGH`, `RETRO`, `CUSTOMIZE`) live.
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

Amelia reads the request, any named spec or intent file, the existing result or plan, `TESTING.md` and relevant repo guides. For tickets, she uses `tickets.py find <ref>` to read the story or entry and its epic. She checks for completed work and traces the affected code.

She reads the ticket's `context:` and follows references and companions that set a rule or a check for this change. A design listed in both `sources:` and `companions:` can still be essential. She skips background reading. If links or rules are missing, she looks for relevant research and decisions in the epic and initiative. If a required contract is unavailable, she asks you in interactive mode or reports `blocked` in auto mode.

| Input state | What Amelia does | Files written |
| --- | --- | --- |
| **Ticket, story, `spec-*.md`, or user intent file** | Builds directly without an upfront code plan; pauses only if the code contradicts the spec or material requirements are open | Compact `<slug>-result.md` file at completion (spec/ticket stays immutable) |
| **Plain prompt with no ticket or spec** (`interactive`) | Loads `references/spec.md`: offers any fitting specialist skill if deeper discovery/slicing/UX/architecture fits better, skips Q&A when already clear (or asks concise defaults when open), writes `spec-<slug>.md`, and waits for your go-ahead | `spec-<slug>.md` (input) + `spec-<slug>-result.md` (output after build) |
| **Clear unambiguous prompt** (`auto`) | Proceeds directly to implementation without pausing | Local commit + summary (`status: blocked` if ambiguous) |

In `auto` mode, an ungrounded or ambiguous prompt with no ticket or spec halts cleanly with `status: blocked` and `blocked_reason`.

### 4. Draft a Quick Spec (Interactive Only)

Amelia searches and drafts in the folder you name for this change. If you omit it, she uses the active folder or, if none is selected, the project output folder. She waits for your approval before editing source or tests.

1. **Scope check & bug repro:** If recon shows the work needs deeper discovery, multi-story slicing, UX/design, architecture, or stress-testing first, she says so plainly and lets you choose between a fresh chat with a fitting installed specialist skill or scoping a single bounded slice with her. When speccing a reported bug, she confirms how it manifests and checks reproduction on `HEAD` at the closest real path first (stopping with observed evidence if expected behavior already holds, or asking whether to gather details, spec from indirect evidence, or stop when locally unreproducible).
2. **Code-grounded clarification:** If no material decisions are open, she skips questions and writes a brief spec straight away; otherwise she asks only unblocked frontier decisions as a short numbered list with code-informed defaults, probing relevant boundary/failure classes and flagging any conflict with existing ADRs or reusable helpers.
3. **Spec and Ready Fork:** Once unresolved decisions clear, she writes a concise `spec-<slug>.md` (with `references:` frontmatter citing pulled-in recon docs, `## Intent & Invariants` including `Out of scope`, `## Requirements`, and `## Verification` naming public test seams and live runtime checks — no file-level code essay) and offers three explicit choices:
   - **Keep refining** anything in the spec
   - **Fresh-session handoff (recommended after a long discussion):** prints a copy-ready `/bmad-agent-dev <spec-path>` command (adding `orchestrate` when continuing an orchestrated build) and stops without editing code
   - **Build now** in the current session

### 5. Implement, Verify, and Review

Before editing, Amelia checks `git status` and current branch (asking before modifying files on `main`/`master` interactively, or halting `blocked` in `auto` mode without explicit consent) and records the full `HEAD` SHA as `baseline_revision` (calling `tickets.py mark <ref> in-progress --baseline <sha>` for ticketed work, keeping ticket files, `spec-*.md`, and user-supplied intent files immutable). On reported bugs, she confirms how the defect manifests and checks reproduction at the real symptom seam before editing production code (stopping if expected behavior already holds, asking interactively how to proceed if locally unreproducible, or halting `blocked` in `auto` mode). She builds in vertical slices, runs scoped checks while iterating, reuses existing seams without refactoring unrelated legacy debt, records minor local judgment calls as `Ruling: <decision> - <why> - <cost if wrong>`, and writes independent behavior tests against real code without weakening prior tests.

Every `BUILD`, `ORCHESTRATE`, `DEBUG`, and `REFACTOR` run executes repo checks and one review + verified fix pass using the requested review level (or your configured `workflow.review` default):

- **Deterministic repo checks & live runtime proof:** Runs configured `verify_commands` (replacing automatic discovery when set) or the full relevant repo verification suite fresh after the final edit, plus real running boundary checks (local app/UI/API/CLI with seeded or demo data) whenever user-visible or cross-layer behavior changes (recording unrun checks as `NOT VERIFIED`).
- **Bounded review levels (`workflow.review` defaults to `medium`; all active `[[workflow.review_levels]]` remain selectable per run or mid-session):**

| Level | What runs | Best for |
| --- | --- | --- |
| `none` | Skips built-in review (repo checks only) | Throwaway spikes or external review loops |
| `low` | Two passes over the change, direct dependencies and any exposed behavior. Amelia reviews inline or delegates to one reviewer in `ORCHESTRATE`. | Small changes |
| `medium` (default) | One fresh reviewer reads code before intent. Larger changes split by area with explicit checks across boundaries. | Everyday stories, features and fixes |
| `high` | Four focused reviewers, specialists for uncovered risks, verified fixes and one fresh check of the final diff. | High-risk changes or pre-merge checks |

Amelia checks the files and callers each pass covered, including the final sweep at `high`. She retries missing independent work once. If an independent review remains incomplete, interactive runs pause and unattended runs record `blocked`. See [how to resume a blocked review](autonomous-development-loops.md). With multi-item `high`, each item and the integrated result get the full review. To reduce repeated work, explicitly request medium per item and high at integration.

- **Standards, `review_model`, and `PLAUSIBLE` risks:** Non-cold reviewers inspect `AGENTS.md`, `REVIEW.md`, `CODE_REVIEW_GUIDELINES.md`, `CODING_STANDARDS.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`, `GLOSSARY.md`, and `docs/adr/` (reading modified rule files at `baseline_revision` so diffs cannot weaken rules), report `Cannot verify from diff` for runtime-only invariants, and surface unresolved material `PLAUSIBLE` risks on `high` in `## Review` (and `unverified_risks` in `auto`) without blocking once checks and `CONFIRMED` defects are clean. Customize levels by `code` (or add levels such as `xhigh`), or set `workflow.review_model` (or per-level `model`, which overrides `workflow.review_model`) for any subagent review level. Confirmed in-scope findings are fixed in one pass followed by fresh full verification.
- **Unresolved failures:** If verification checks still fail on an unresolved root cause after fixing, Amelia stops and reports the failure (recording `status: blocked` via `tickets.py mark <ref> blocked --blocked "<reason>"` in non-interactive runs).
- **Orchestrated builds (`ORCHESTRATE` / `workflow.orchestrator`):** Pass `orchestrate` (or set `orchestrator = true`) — interactively or in `auto` mode — for a large story, multi-story sequence, or epic so Amelia keeps parent context small as a conductor (`references/build-orchestrated.md`) — delegating exploration, depth-1 workers (`interactive=false`, `orchestrator=false`, `review=none`) in isolated worktrees with a merger subagent on independent DAG frontiers when `commit=local` (running tightly coupled items sequentially on the integration branch, and `commit=none` or `NO_VCS` runs sequentially or soft-resetting merged worktrees), and post-review fixes while tracking live progress for compaction-safe resume and rolled-up AC proof in `<stem>-result.md` (or `epic-<slug>-result.md`) kept for `bmad-retrospective`. On multi-item runs, `low`/`medium` review runs once over the integration branch; `high` runs per-item pre-merge gates plus a final whole-branch review.

For an independent check, give [`bmad-code-review`](review-a-change.md) the result file, branch, or PR. It has its own depth and fix settings.

### 6. Result File, Commit, and Inspect

Amelia uses the result path attached to a BMad ticket. For a spec or intent file anywhere under `{output_folder}/`, she writes `<slug>-result.md` beside that file, even when another initiative is active. She resumes an existing plan or result in place. For outside files and remote inputs, results go in `{initiative_folder}/`.

- **Frontmatter:** `title`, `ticket`, optional `source` (when unticketed), `status: built` (or `blocked` with `blocked_reason`), `interactive`, `review`, optional `review_model` (whenever a subagent reviewer target is used), and `baseline_revision`
- **`## Verification & AC Proof`:** `| ID | Implementation (file:line) | Executed Test / Command | Observed Result |` citing every traced ID verbatim with post-edit evidence (marking unrun slow/external suites `NOT VERIFIED`)
- **`## Review`:** Executed review level, reviewer target (and any fallback), verdict, unresolved material `PLAUSIBLE` risks (on `high`), and any rejected findings with 1-line reasons (when `review != "none"`)

Amelia updates the existing ticket result in place and reads back the saved evidence before marking a verified ticket `built`. She follows `workflow.commit` for local commits. Interactive replies link changed files and report diff statistics. A clean unattended reply links the result and summarizes verification before the five-key JSON. Both modes surface decisions, risks, rejected findings and follow-ups.

:::caution[If Something Breaks]
If a commit causes unexpected problems, use `git revert HEAD` to undo it cleanly, then start a fresh chat and run `bmad-agent-dev` again with a revised approach.
:::

## What You Get

- Modified source files implementing the change
- Passing behavior tests (and cumulative prior-story tests)
- A clean local Git commit ready to push
- For ticketed or specced runs: an immutable spec alongside a compact `<slug>-result.md` file carrying `baseline_revision`, `## Verification & AC Proof`, and `## Review`, left at `status: built` until you mark the ticket done

To add dedicated API, E2E, or broader test suites after implementation, see [Test Completed Work](test-completed-work.md).

## Out-of-Scope Findings and Follow-Ups

Amelia fixes defects in the requested change, including older bugs that prevent it from meeting a requirement. A clean review needs no findings. If coding or review reveals a separate, verified problem, she shares the evidence and impact at closeout.

In an interactive run, choose whether to include the fix now, defer it or leave it alone. Amelia verifies and reviews an approved fix, updates the results and follows the same commit setting. In `auto`, she reports the issue in the reply and any result file and continues without waiting. Only on request, she records deferrals in `deferred-work.md` in the named work folder, falling back to `{initiative_folder}/` if needed. She skips duplicates. The parent handles this once across workers.

## When to Plan First

Step up to Sofia, John, [Sally](../agents/sally-ux-designer.md), or [Winston](../agents/winston-architect.md) before running `bmad-agent-dev` when:

- The work spans multiple systems or needs coordinated changes across many epics
- Scope is still fuzzy and stakeholders need to align on requirements first
- The team needs shared UX specs or technical contracts written down before coding
- Clarifying the request keeps uncovering contradictions one session cannot resolve

Bigger features become an ordered chain of builds, one per story. Use `bmad-agent-dev` interactively for early, risky, or pattern-setting stories; once patterns are settled, run `bmad-agent-dev` in `auto` mode for well-specified follow-on stories (see [Autonomous Development Loops](./autonomous-development-loops.md)).

## Amelia Capabilities and Companion Skills

| Capability / Skill | Purpose | Produces |
| --- | --- | --- |
| `bmad-agent-dev` (`BUILD` / `ORCHESTRATE`) | Draft a quick spec when needed, build directly or orchestrate a large story or epic, triage PR comments, verify, and review interactively or in `auto` mode | `spec-<slug>.md` (when drafted), code, tests, `<slug>-result.md` / `epic-<slug>-result.md`, local commit |
| `bmad-agent-dev` (`DEBUG` / `REFACTOR` / `SIMPLIFY` / `TEST`) | Repro-first root-cause debugging (`DEBUG`), green-baseline refactoring (`REFACTOR`), post-build diff cleanup (`SIMPLIFY`), and black-box E2E/API test authoring (`TEST`) | Verified fixes, clean diffs, black-box E2E tests |
| `bmad-code-review` | [Review a change](./review-a-change.md) or audit existing code | Findings in chat or under `## Code Review` in a linked result or plan, plus optional fixes or a handoff |
| `bmad-walkthrough` | Walk through a commit, PR, file, or directory step by step ([Walk Through a Change](./walk-through-a-change.md)) | Guided walkthrough and optional notes |
| `bmad-agent-po` | Replan after a mid-flight scope change ([Learn and Adjust](../learn/learn-and-adjust.md#a-change-mid-flight)) | Updated requirements and stories |
| `bmad-retrospective` | Improve automated checks, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`, and lean `AGENTS.md` from any session, branch, or epic ([Finish an Epic](../learn/finish-an-epic.md)) | Approved check/doc diffs; compact epic retro & verdict |

## Tailoring Builds

Use `bmad-customize` to override `[workflow]` defaults in `_bmad/custom/bmad-agent-dev.toml` (`interactive`, `orchestrator`, `review`, `review_model`, `review_levels`, `commit`, `verify_commands`, `extra_review_lenses`, `on_complete`). See [Customize BMad](../customize/customize-bmad.md).
