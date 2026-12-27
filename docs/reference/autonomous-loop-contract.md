---
title: Autonomous Loop Orchestrator Contract
description: Machine-readable contracts for orchestrators invoking bmad-agent-dev (auto mode) or legacy bmad-build-auto, including invocation inputs, tickets.py interactions, plan frontmatter, exit states, and recovery.
sidebar:
  order: 8
---

This page specifies the exact machine contracts between an external orchestrator (such as a loop script, CI job, or supervising AI session) and BMad's unattended builders: **`bmad-agent-dev` (`auto` mode)** (current) and **`bmad-build-auto`** (deprecated compatibility alias). For the human overview and practical workflow guidance, see [Autonomous Development Loops](../build/autonomous-development-loops.md).

## `bmad-agent-dev` (`auto` Mode) Factory Contract

New orchestrators should invoke `bmad-agent-dev` with `workflow.interactive=false` (or pass `auto` in the prompt). Supported `--set` overrides on `render_skill.py` are `workflow.interactive=false|true`, `workflow.orchestrator=true|false`, `workflow.review=none|low|medium|high|<custom>`, `workflow.review_model=<target>` (overridden by a level's own `model` when configured), and `workflow.commit=local|none`. Each direct `BUILD` invocation (`orchestrator=false`) executes one bounded story or request — build directly from the spec (no upfront code plan), verify, review (unless `review=none`), write a compact `<slug>-result.md` file with AC proof (ad-hoc unticketed requests with no spec, intent file, or live result skip the result file and return `"result": null`), commit task-scoped files locally (unless `commit=none` or `NO_VCS`), and exit cleanly without picking the next ticket.

### Key Behavior and Checkpoints

- **Review & subagent modes:** All active `[[workflow.review_levels]]` remain selectable; `review = "medium"` is the default (preflights `baseline_revision` excluding pulled-in upstream commits if merged, and scales fresh-context reviewer subagent(s) to change size, risk, and distinct subsystems — cold Pass 1 before spec/standards Pass 2). `review=high` runs 4 parallel focused reviewers (2 cold + 2 contract/verification), recall-first 3-state verification, one verified fix pass, and 1 post-fix fresh gap sweep (unresolved material `PLAUSIBLE` risks surface in `## Review` and `unverified_risks` without blocking once checks and `CONFIRMED` defects are clean; runtime-only invariants report `Cannot verify from diff`). Harnesses without nested subagents should pass `review=low` (inline two-pass review) or `review=none` (external review loop). Teams can customize levels or add new ones (such as `xhigh`) and set `review_model` or per-level `model`.
- **Orchestrated multi-item runs (`workflow.orchestrator=true`):** Keeps parent context small at strict depth 1, maintains a compaction-safe `<stem>-result.md` / `epic-<slug>-result.md` live result file (`status: in-progress`, recording starting `baseline_revision`) for resume, blocks `hitl` tickets before dispatch, dispatches fresh `bmad-agent-dev` child workers with `workflow.interactive=false`, `workflow.orchestrator=false`, `workflow.on_complete=""`, and `workflow.review=none` (or asks children to avoid nested subagent reviews when the `none` level is disabled), runs independent DAG frontier items in isolated git worktrees with a merger subagent when `commit=local` (or runs sequentially / soft-resets merged worktrees when `commit=none`), avoids fallback wakeup timers in headless sessions, caps fix retries at 2, and runs `low` (delegated to 1 lightweight read-only subagent) / `medium` once on the integration branch or `high` per-item pre-merge + final whole-branch plus live boundary verification on the final integrated state.
- **Safety halts & guardrails (`status: blocked`):** Halts cleanly before modifying code and emits the 5-key JSON summary whenever: (1) the current branch is `main` or `master` (even before an initial commit) without explicit caller consent, or unexpected uncommitted changes touch target files; (2) a new bug report lacks repro details or fails to reproduce on `HEAD`; (3) a spec or ticket contradiction is found before editing; or (4) an unticketed prompt is ambiguous. If a spec contradiction is discovered after edits have started, or verification checks remain red on an unresolved root cause after edits or a fix pass, the run stops, marks the work `status: blocked` (leaving attempted edits on disk without rolling them back), and emits the 5-key JSON summary. Minor local ambiguities record as `Ruling: <decision> - <why> - <cost if wrong>`.
- **Retry after missing review.** Retain the result file and original `baseline_revision`. When only review was blocked, Amelia verifies a retained bug fix against that revision and the current code. An orchestration parent checks landed commits or retained edits and resumes unfinished work, including integration review across the original range.
- **Verification & out-of-scope handling:** Runs `verify_commands` or the full relevant repo test suite fresh after the final edit plus live local app/UI/API/CLI boundary verification with seeded or demo data when user-visible behavior changes (recording unrun slow/external checks as `NOT VERIFIED` and in `unverified_risks`). Reports separate verified issues in the reply and any result file. Adds them to `{initiative_folder}/deferred-work.md` only on request, skipping duplicate entries.
- **Checkpoints honored natively:**
  - **Spec checkpoint (`plan_checkpoint`):** When `'Halt after planning.'` is explicitly passed, or when `plan_checkpoint = true` applies to an unrefined ticket (`refined: false` in `tickets.py find`) with no existing `status: ready-for-dev` result file or spec yet, Amelia saves the ticket checkpoint as `draft`. She verifies the traced IDs and context in the saved file before setting `ready-for-dev`. Code and tests stay untouched. Already-refined stories (`refined: true`) and resumed `status: ready-for-dev` checkpoints proceed directly to implementation unless `'Halt after planning.'` is explicitly passed.
  - **`done_checkpoint`:** When `tickets.toml` sets `done_checkpoint = true`, Amelia stops at `status: built` and flags the checkpoint for human sign-off.
  - **Already `done` tickets:** Unless explicitly reopening or running a follow-up review pass, Amelia leaves code and status untouched and reports `status: blocked` (`blocked_reason`: ticket is already `done`).
- **Ticket results.** Amelia uses `tickets.py mark` with `--baseline <sha>` when starting and `--blocked "<reason>"` on a block. A planning checkpoint keeps the ticket’s `context` list in frontmatter. She checks the saved proof before marking `built`. For shared results the parent does this after integration passes.
- **Tracker writes.** Amelia adds `--receipt-only` to `mark` for local progress. She can also make authorized transitions and post blocker or handoff comments on the bound issue. Verify its identity and query back the change before mirroring. Recheck pending updates before retrying.
- **TEST runs** keep tickets read-only and emit `"result": null` with `"status": "built | blocked"`.
- **Result frontmatter:** `title`, `ticket`, optional `source` (input spec/intent path or URL when unticketed), `status`, `interactive` (`false`), `review` (`none | low | medium | high` or custom level code), optional `review_model` (recorded whenever a subagent reviewer target is used, including on `ready-for-dev` spec checkpoints), `baseline_revision` (full `HEAD` SHA or `NO_VCS`, preserved on resume), and `blocked_reason` when blocked. Completed build bodies record `## Verification & AC Proof` and (unless `review=none`) `## Review`; `ready-for-dev` checkpoints record specification sections instead.
- **Machine summary.** `BUILD`, `ORCHESTRATE`, `DEBUG`, `REFACTOR` and `TEST` close every halt, checkpoint and completion with one fenced `json` block. Include changed code, tests and tracked docs in `changed_files`, including `deferred-work.md` when tracked and modified. Omit result files.

```json
{
  "result": "<result file path or null>",
  "status": "ready-for-dev | built | blocked",
  "changed_files": ["<repo-relative path>"],
  "blocked_reason": "<reason or null>",
  "unverified_risks": ["<risk or NOT VERIFIED suite>"]
}
```

---

## Legacy `bmad-build-auto` Contract

The sections below document the deprecated `bmad-build-auto` compatibility contract preserved for existing `bmad-loop` and custom orchestrator integrations.

### Execution Model and Prerequisites

`bmad-build-auto` executes exactly one unattended implementation iteration per invocation: clarify and route, plan, implement, review, and write a terminal status. It never picks the next ticket, iterates over a backlog, coordinates across epics, or runs retrospectives.

#### Mandatory Subagent Rule

`bmad-build-auto` requires blocking subagent execution. If the host cannot launch subagents, the workflow halts immediately with `status: blocked` and blocking condition `no subagents`. Every step's subagents must run as blocking calls awaited in the same turn, never detached or backgrounded, because unattended invocations have no event loop to resume a yielded turn.

#### Version Control and `NO_VCS`

Version control is recommended but optional:

- With VCS present, before code changes start, the working tree must be clean, the active branch must fit the intent (for a ticket from the tree, judged against the epic rather than the individual story), and repository metadata must be writable (`git add --refresh -- .`). On failure, the run halts `blocked` (`version-control metadata not writable`, dirty tree, or branch mismatch). At completion, `bmad-build-auto` commits remaining reviewed-diff files locally, never pushes, and verifies a clean working copy (halting `blocked` with `finalization left repository dirty` if anything remains dirty).
- Without VCS, `baseline_revision` is recorded as `NO_VCS`, VCS clean-tree and commit steps are skipped, and final status is written directly to the plan frontmatter.

### Invocation Contract

One invocation accepts exactly one of four input shapes:

| Input shape | How `bmad-build-auto` handles it |
| --- | --- |
| Ticket from the tree | Explicitly presented as a ticket (`ticket 1.2`, a ticket file path whose frontmatter `type` is `story`, `spike`, or `bug`, or a ticket title called out as a ticket). A bare ref or title not labeled as a ticket is treated as free-form intent. |
| Existing plan file | A path to a plan file carrying a recognized frontmatter `status`. |
| Intent file path | A path to an unformatted intent file. |
| Free-form change request | A bounded task description; if insufficient to determine what to build, the run halts `blocked` with `unclear intent`. |

#### Ticket Tree Interactions (`tickets.py`)

`bmad-build-auto` reads the ticket tree strictly through `_bmad/method/scripts/tickets.py`:

| Interaction | Behavior |
| --- | --- |
| Resolution | Named tickets run `tickets.py find <ref>` (passing `<dir> <file>` for ticket files), returning `covers`, `okrs`, `invariants`, `context`, entry fields, and paths; any non-zero exit halts `blocked` with `ticket not resolved`. |
| Read-only ticket files | Build Auto reads `story_file` (when present) or the entry fields from `tickets.toml`, plus `epic_file`, ticket `context:`, relevant references and companions, and same-epic prerequisite plans or results. It skips background sources. It never edits ticket files and never runs `tickets.py pull`. |
| Traceability verification | Run `tickets.py trace <dir>` to check ID coverage and local context files. Verify custom requirements, external references and test outcomes directly before accepting a result. |
| Forward handoff notes | On the repo store only, Build Auto may append a one-line note to an unstarted later ticket in the same epic via `tickets.py note <folder> <entry id> "<note>"`. |
| Status writes | On tracker tickets Build Auto uses `mark --receipt-only` to record local progress and issue a new `handoff_id` for the verified build. The caller confirms review with the tracker. On a blocked ticket, Build Auto runs `tickets.py mark <ticket_args> blocked --blocked "<reason>"`. Tracker stores require `--receipt-only`. A refused call writes nothing. Build Auto reports the failure and saves the block in its local result. |
| Checkpoints (`plan_checkpoint` and `done_checkpoint`) | Build Auto ignores both entry fields; the orchestrator enforces them. To honor `plan_checkpoint` on a refined story (`refined: true`), require human approval of the story file before dispatch; on an unrefined entry, include `Halt after planning.` in the invocation prompt so the run stops at `ready-for-dev`, then re-dispatch after human approval. To honor `done_checkpoint`, pause after `built` until a human approves continuing. |

### Resume Routing Table

For plans with a nonempty `ticket`, step 1 checks the store before planning, implementing or reviewing. Drafts and implementation resumes also load the ticket and its governing checks. The plan’s frontmatter `status` determines the route.

| Existing `status` | Entry step or action |
| --- | --- |
| `draft` | Step 2 (plan) |
| `ready-for-dev` | Step 3 (implement) |
| `in-progress` | Step 3 (implement) |
| `in-review` | Step 4 (review) |
| `built` | Resets `review_loop_iteration` to `0`, sets `followup_pass = true`, enters Step 4. Keeps the existing handoff unless the review changes code |
| `done` | Resets `review_loop_iteration` to `0`, sets `followup_pass = true`, enters Step 4 for a fresh review pass. Keeps `done` and defers changes. Reopening lets review reconsider findings deferred solely because the plan was `done` |
| `blocked` | Halts immediately with `blocked plan supplied` (writes nothing, preserving original `blocked_reason`) |
| `dropped` | Halts immediately with `dropped plan supplied` (writes nothing, preserving `dropped`) |

### Plan Artifact Schema

For a ticket, use the exact `plan` path returned by `tickets.py find`. New plans use `<type>-<slug>-result.md` in the ticket folder, with an ID suffix when needed. Resumed plans can use an existing `*-plan.md`. For standalone work, use `{output_folder}/{active_initiative}/plan-<slug>.md` (or `{output_folder}/plan-<slug>.md` when no initiative is active).

#### Frontmatter Keys

| Key | Type / Values | Meaning |
| --- | --- | --- |
| `title` | String | Work item title |
| `type` | `feature`, `bugfix`, `refactor`, `chore` | Implementation change type (never a ticket type) |
| `ticket` | String | Entry `id` from `tickets.toml`, file stem for a `backlog/` ticket, or `""` outside the tree |
| `created` | Date string | Plan creation date |
| `status` | `draft`, `ready-for-dev`, `in-progress`, `in-review`, `built`, `done`, `blocked`, `dropped` | Primary machine-readable orchestration state |
| `baseline_revision` | Commit SHA or `NO_VCS` | Full canonical revision captured before implementation (preserved on resume) |
| `route`, `route_source` | `oneshot` or `full`; `pinned` or `auto` | Chosen execution route and how it was selected |
| `risk` | `low`, `medium`, `high` | Business impact scored at planning (never lowered below the ticket's `risk`) |
| `review`, `review_source` | `none`, `quick`, `thorough`; `pinned` or `auto` | Review depth and how it was selected |
| `lenses_ran` | String array | Review lens ids executed in launch order |
| `review_loop_iteration` | Integer | Incremented before each `bad_plan` repair loopback (halts above `5`) |
| `followup_review_recommended` | Boolean | Set at finalize when another review pass is warranted |
| `context` | String array | `context:` from the story plus contracts the implementer and reviewer need, using project-relative paths inside the repo and absolute paths or stable links outside |
| `warnings` | String array | Machine-readable orchestration warnings (for example, `oversized`, `multiple-goals`) |
| `deferred` | YAML list of mappings | Append-only deferred review findings (see [Deferred Findings Schema](#deferred-findings-schema)) |
| `assignee`, `blocked_at`, `blocked_reason` | Strings | Optional ownership and block metadata written by `tickets.py mark` |

#### Immutable `<intent-contract>` Block

Every plan encloses its settled intent in `<intent-contract> ... </intent-contract>` containing `## Intent` (`Traces` copying verbatim `REQ`/`CAP`/`FR`/`R<n>`, `INV`, and `OKR` IDs from the ticket, plus `Problem` and `Approach`), and on `full` routes `## Boundaries & Constraints` (`Always` carrying binding `INV-N` IDs and rules, `Never`) and `## I/O & Edge-Case Matrix` (with a traced `ID` column). During review repair loopbacks (`bad_plan`), the workflow may amend `## Code Map`, `## Tasks & Acceptance` (which holds flat atomic EARS `**Acceptance Criteria:**` on `full` routes while reading legacy Given/When/Then stories cleanly), and `## Design Notes` outside `<intent-contract>` (recording each amendment in `## Plan Change Log`), but it never modifies content inside `<intent-contract>`. Any defect whose root cause lies inside `<intent-contract>` halts as `intent gap`.

#### `## Auto Run Result` Section

At completion or halt on an existing plan (except `blocked plan supplied` and `dropped plan supplied`, which write nothing), `bmad-build-auto` writes or updates `## Auto Run Result` and verifies it on disk before committing or halting. On an early halt before implementation, only `Status`, `Blocking condition`, and any run details gathered so far are recorded. Full runs contain:

- `Status: <final status>`, matching frontmatter `status` (plus `Blocking condition: <condition>` on `blocked`)
- Summary of the implemented change
- Files changed with one-line descriptions
- Review findings breakdown (patches applied, items deferred, and every rejected finding with its reason; or `Review: none, no lenses launched`)
- Follow-up review recommendation (`followup_review_recommended`) with patched counts by verdict and the specific unverified risk whenever `true`:
  - First pass: `true` if any patched finding was `high`, or two or more patched findings were `medium`
  - Follow-up pass (`followup_pass = true`): `true` only if this pass patched a `high` finding
- Verification performed (command outcomes or manual inspection notes)
- Residual risks, including execution tasks left unticked (or blocking details on `blocked`)

#### Fallback Result Artifact

If a run halts before a valid `plan_file` exists and either no ticket was resolved or `tickets.py mark` failed, the workflow writes a fallback artifact at `{output_folder}/{active_initiative}/bmad-build-auto-result-<slug-or-timestamp>.md` (or in `{output_folder}/` when no initiative is active):

```markdown
---
status: blocked
---

# BMad Build Auto Result

Status: blocked
Blocking condition: unclear intent
```

### Exit States and Blocking Conditions

Every invocation terminates cleanly in one of four terminal plan statuses:

| Terminal status | Meaning |
| --- | --- |
| `ready-for-dev` | Returned only when the invocation explicitly requested `Halt after planning.` and the plan passed the Ready for Development standard |
| `built` | Implementation, verification, review, and local commit succeeded on a standard run (or follow-up review of a `built` plan) |
| `done` | Preserved when a follow-up review pass completes on a plan already marked `done` |
| `blocked` | Unattended execution cannot continue safely; requires orchestrator routing or human intervention |

Standard blocking conditions recorded in `blocked_reason` and `## Auto Run Result`:

- `unclear intent`
- `intent gap`
- `no subagents`
- `ticket not resolved`
- `version-control metadata not writable`
- `plan failed ready-for-development standard`
- `missing plan_file before implementation`
- `plan file disappeared before implementation`
- `handoff conflicts with plan`
- `matrix ambiguity`
- `matrix test audit failed`
- `implementation verification failed`
- `patch verification failed`
- `review repair loop exceeded 5 iterations (non-convergence)`
- `finalization left repository dirty`
- `blocked plan supplied`
- `dropped plan supplied`

### Deferred Findings Schema

Real pre-existing issues outside the current change, agent-context file edits (`AGENTS.md`, `CLAUDE.md`), and `maybe-false` findings whose true severity would be `medium` or `high` are appended to the single `deferred:` YAML list in plan frontmatter (free-form values serialized as YAML block scalars):

```yaml
deferred:
  - summary: >-
      Existing retry helper swallows HTTP 429 Retry-After headers.
    evidence: |-
      Observed in src/http/client.py:88 while tracing caller error handling; pre-existing before this change.
    location: >-
      src/http/client.py:88
    severity: medium
```

- `summary` (required): One-sentence description of the issue.
- `evidence` (required): Proof the finding is real, or for a `maybe-false` entry, what check would settle it.
- `location` (optional): `file:line` or component reference.
- `severity` (optional): `high`, `medium`, or `low`; a `maybe-false` entry appends `" (unverified)"` (for example, `medium (unverified)`). Weaker `low` `maybe-false` items are rejected in `## Review Triage Log` rather than deferred.

`deferred:` records the history of deferrals. After reopening a plan, check the latest review log for fixes to previously deferred findings. The orchestrator decides whether to file tickets, deduplicate across runs, or ignore entries.

### `intent gap` Patch Recovery

When Step 4 review halts on `intent gap`:

1. `bmad-build-auto` saves the attempted working-tree changes as a `.patch` file beside `{plan_file}` (same stem, `.patch` replacing `.md`) and records its path in `## Review Triage Log` and the halt output.
2. The working tree is reverted to `{baseline_revision}` and the plan is marked `blocked` with `intent gap` and the unresolved questions.
3. After inspecting the patch and resolving the intent question:
   - If the attempted reading was wrong, update the ticket or `<intent-contract>`, clear the block with `tickets.py mark <ref> draft`, and re-dispatch.
   - If the attempted reading was correct, update `<intent-contract>` so the intent is explicit, apply the saved patch with `git apply <plan-stem>.patch`, set status to `in-review` via `tickets.py mark <ref> in-review` (which clears `blocked_at` and `blocked_reason`), and re-dispatch to resume directly at review instead of re-implementing from scratch.

To retry any other `blocked` ticket after fixing its cause, run `tickets.py mark <ref> <resume-status>` (or delete a frontmatter-only stub plan to start fresh).

### Orchestrator Responsibilities

- Dispatch one ticket (`ticket <ref>`) or one bounded intent per invocation.
- Pass the same ticket ref (or standalone plan path) on resume so halts update `blocked_reason` on the same plan.
- Read terminal state from plan frontmatter (`status`, `blocked_reason`, `followup_review_recommended`, `deferred`, `warnings`) or the fallback result file rather than parsing chat prose.
- Identify a ticket's commit range with `<baseline_revision>..<next ticket's baseline_revision>` (or `<baseline_revision>..HEAD` when no later ticket has started).
- Call `tickets.py mark <ref> done` (or move the card via Sofia on tracker stores) once a `built` ticket is accepted.
- Enforce `plan_checkpoint` and `done_checkpoint` externally.
- Treat `blocked` as a routing signal for human escalation or spec repair, not merely a crash.
