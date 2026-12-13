---
title: Autonomous Loop Orchestrator Contract
description: Machine-readable contract for orchestrators invoking bmad-agent-dev in auto mode, including invocation inputs, tickets.py interactions, plan frontmatter, exit states, and checkpoint handoffs.
sidebar:
  order: 9
---

This page specifies the exact machine contract between an external orchestrator (such as `bmad-loop`, a CI job, or a supervising AI session) and `bmad-agent-dev` running in `auto` mode. For the human overview and practical workflow guidance, see [Autonomous Development Loops](../build/autonomous-development-loops.md).

## Execution Model and Prerequisites

`bmad-agent-dev` in `auto` mode (`--set workflow.mode=auto` or passing `auto` / `unattended` in the prompt) executes one bounded implementation, refactor, debug, or E2E test iteration per invocation without interactive pauses, stopping cleanly at `ready-for-dev`, `built`, or `blocked`. It never picks the next ticket across a backlog or runs epic retrospectives on its own.

### Harness and Subagent Portability

Default `review = "quick"` runs inline in the session with zero subagents over all changes since `baseline_revision` (including staged and untracked files, honoring base-branch `REVIEW.md`), so headless CI and harnesses without nested subagent support execute cleanly without blocking. When configured with `review = "thorough"`, Amelia dispatches a single fresh-context blind reviewer subagent passing pointers only (diff from `baseline_revision`, named caller files, verbatim contract, `AGENTS.md`, and base-branch `REVIEW.md`). Use `review = "none"` when an external orchestrator runs `bmad-code-review` or a cross-model review loop outside the build session.

### Version Control and `NO_VCS`

Version control is recommended but optional:

- With VCS present, Amelia records the full starting commit SHA in `baseline_revision` (preserving an existing value on resume), commits locally on the current feature branch once checks pass, and never pushes to a remote automatically.
- Without VCS, `baseline_revision` is recorded as `NO_VCS`, commit steps are skipped, and final status is written directly to plan frontmatter.

## Invocation Contract

Pass `auto` (plus optional `max_loops=<n>`, `review=quick|thorough|none`) alongside one target:

| Input shape | How `bmad-agent-dev` (`auto`) handles it |
| --- | --- |
| Ticket from the tree | A ticket ref (`ticket 1.2` or `1.2`), ticket file path, or title resolved via `tickets.py find <ref>`. Always takes `HEAVY` tier and writes/updates the per-ticket plan file. |
| Existing plan file | A path to a plan file; verifies frontmatter `ticket:` matches before resuming from its current `status`. |
| Spec or intent file path | A path to a spec, prototype plan, or intent document. |
| Free-form change request | A bounded task description (`LIGHT` if localized low-risk with no ticket and no explicit ACs; `HEAVY` otherwise). |

Include `'Halt after planning.'` in the prompt when enforcing an external `plan_checkpoint`: Amelia writes the `ready-for-dev` plan file, leaves code and tests untouched, and exits cleanly.

### Ticket Tree Interactions (`tickets.py`)

`bmad-agent-dev` reads and updates ticket state strictly through `_bmad/method/scripts/tickets.py`:

| Interaction | Behavior |
| --- | --- |
| Resolution | Named tickets run `tickets.py find <ref>`, returning `covers`, `okrs`, `invariants`, `context`, entry fields, story/epic paths, and the canonical `plan` path. |
| Read-only ticket files | When `tickets.toml` exists, Amelia reads story/epic/companion files without editing them and never runs `tickets.py pull`. |
| Traceability verification | Orchestrators can run `tickets.py trace <dir>` before and after builds to verify requirement coverage, `OKR-N` mappings, `INV-N` claims, `context:` path existence, and plan alignment deterministically. |
| Forward handoff notes | On the repo store only, Amelia may append a one-line note to a downstream unstarted ticket via `tickets.py note <folder> <entry id> "<note>"`. |
| Status writes | Amelia runs `tickets.py mark <ref> in-progress` upfront (creating the per-ticket plan stub even for unfleshed `[[entry]]` tickets), then `tickets.py mark <ref> built` on success or `tickets.py mark <ref> blocked --blocked "<reason>"` on halt (never bare `mark blocked`, which clears `blocked_reason`). She never marks `done`. On external tracker stores (`tickets.py mark` exit code `2`), Sofia (`bmad-agent-po`) owns tracker status transitions. |
| Checkpoints (`plan_checkpoint` and `done_checkpoint`) | Amelia honors `plan_checkpoint = true` on new plans (pausing at `ready-for-dev`, matching `Halt after planning.`) and surfaces `done_checkpoint = true` at `built`; orchestrators enforce both flags externally across batches as well. |

## Plan Artifact Schema

For a ticket from the tree, the plan lives at the `plan` path returned by `tickets.py find` (`<type>-<slug>-plan.md` inside the epic's `tickets/` folder or `backlog/`, with `-<id>` when another ticket already holds that name). For standalone `HEAVY` work, it lives at `{output_folder}/{active_initiative}/plan-<slug>.md` (or `{output_folder}/plan-<slug>.md` when no initiative is active).

### Frontmatter Keys

| Key | Type / Values | Meaning |
| --- | --- | --- |
| `title` | String | Concise work item title |
| `ticket` | String | Exact entry `id` from `tickets.toml` (e.g. `"1"`), file stem for a `backlog/` ticket, or `""` standalone |
| `status` | `draft`, `ready-for-dev`, `in-progress`, `in-review`, `built`, `done`, `blocked`, `dropped` | Primary machine-readable orchestration state |
| `baseline_revision` | Commit SHA or `NO_VCS` | Full `HEAD` SHA captured before edits (preserved on resume) |
| `context` | String array | `{project-root}`-relative story `context:` paths and governing UX/architecture contracts |
| `assignee`, `blocked_at`, `blocked_reason` | Strings | Optional ownership and block metadata written by `tickets.py mark` |

### Required Plan Sections

1. `## Intent & Invariants`: 1–3 sentences, binding invariants, and every traced ID (`REQ-*`, `CAP-*`, `INV-*`, `OKR-*`, `AC-*`) listed individually and verbatim (never range shorthand).
2. `## Design & Files`: paths, contracts, callers/blast radius, reused seams, and edge cases.
3. `## Acceptance Criteria`: verbatim story ACs or testable derived ACs.
4. `## Verification Plan`: exact scoped and cumulative lint, typecheck, and test commands.
5. `## Verification & AC Proof` (appended on finish): Markdown table (`| ID | Implementation (file:line) | Executed Test / Command | Observed Result |`) citing every traced ID verbatim with post-edit evidence (marking unrun slow/external suites `NOT VERIFIED`, with zero `TBD`/`TODO` placeholders).

## Exit States and Blocking Conditions

Every factory invocation terminates cleanly in one of three plan statuses:

| Terminal status | Meaning |
| --- | --- |
| `ready-for-dev` | Returned when the invocation requested `Halt after planning.`; code and tests remain untouched |
| `built` | Implementation, verification, bounded review, AC proof, and local commit succeeded |
| `blocked` | Unattended execution halted safely (`blocked_reason` recorded): irreversible action, security decision, external side effect, ungrounded spec, or checks still red after `max_loops` |

On completion, Amelia closes with one fenced `json` summary block matching the factory contract (plus 1-line `Follow-ups:` bullets for genuine pre-existing out-of-scope bugs):

```json
{
  "plan": "<plan path or null>",
  "status": "ready-for-dev | built | blocked",
  "changed_files": ["<repo-relative path>"],
  "blocked_reason": "<reason or null>",
  "unverified_risks": ["<risk or NOT VERIFIED suite>"]
}
```

## Deterministic Stop-Gate Hooks

Orchestrators and teams can pair `bmad-agent-dev` (`auto`) with lifecycle hooks in `_bmad/custom/hooks.toml` (synced via `_bmad/scripts/hooks/sync_hooks.py --write` across Claude Code, Antigravity, Codex, and Cursor). The `method` hook plugin (`_bmad/method/scripts/hooks/hook_checks_method.py`) deterministically verifies `status: built|blocked`, `baseline_revision`, and non-placeholder verbatim AC proof at `Stop` before the session exits, preserves active ticket state across compaction (`PreCompact` and `SessionStart`), and enforces bounded retry safety (`max_loops`).

## Orchestrator Responsibilities

- Dispatch one ticket (`ticket <ref>`) or one bounded intent per invocation in a fresh session.
- Pass the same ticket ref (or standalone plan path) on resume so status updates target the same plan.
- Read terminal state from plan frontmatter (`status`, `blocked_reason`) rather than scraping chat prose.
- Identify a ticket's commit range with `<baseline_revision>..<next ticket's baseline_revision>` (or `<baseline_revision>..HEAD`).
- Call `tickets.py mark <ref> done` (or transition via Sofia on tracker stores) once a `built` ticket is accepted.
- Enforce `hitl`, `plan_checkpoint`, and `done_checkpoint` externally.
- Clear a resolved block with `tickets.py mark <ref> draft` (or `in-progress`) before re-dispatching.
