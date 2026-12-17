{% if workflow.interactive or workflow.orchestrator %}
# Orchestrated Build

Act as a thin conductor coordinating fresh subagents or harness workers across a large build, multi-story sequence, or epic. Never edit product or test files directly here, and keep large diffs, file dumps, and verbose logs out of this session.

- **Harness capability check:** Use subagents or whatever worker/session primitives this host provides. If write-capable subagents or workers are unavailable here, note that in one line and switch to `{{ rendered("references/build.md") }}`.
- **Depth limit and live receipt ledger:** Keep orchestration depth at 1 (workers never launch nested orchestrators or duplicate reviewers). Track phase and item progress in your harness checklist tool (if present) and in a live `<stem>-result.md` receipt kept on disk (`status: in-progress` while running, recording item status, commit SHAs, escalations, rulings, and friction notes so state survives compaction and feeds `bmad-retrospective` afterward).
- **Receipt path:** Follow the same path rule as Finalize — beside `epic-<slug>.md` (outside `tickets/`, as `epic-<slug>-result.md`) or beside the input ticket/spec when it already sits inside `{{ initiative_folder }}` or the ticket tree; for an outside repo file, remote issue, or plain prompt, write `{{ initiative_folder }}/<slug>-result.md`.
- **Bounded waiting:** Check live background children periodically rather than tight-polling or waiting silently without bound so stalled or lost workers are noticed quickly.

## 1. Scope, Ordering, and Shared Exploration
{% if not workflow.interactive %}

For checkpoint or external factory runs, follow `{{ rendered("references/factory-contract.md") }}`.
{% endif %}

- **Single item (1 large story, spec, or feature):**
{% if workflow.interactive %}
  - If no ticket, spec, or intent file was supplied, dispatch a read-only research subagent for light recon, then run `{{ rendered("references/spec.md") }}` in this session before dispatching implementation.
  - Check `status: done` and `git status` for unexpected dirty target files (ask the user before reopening or mixing edits), record `baseline_revision`, mark any BMad ticket `in-progress`, and initialize its `<stem>-result.md` ledger.
{% else %}
  - Check `status: done`, spec checkpoints, and `git status` for unexpected dirty target files (exit `status: blocked` on conflicts or ambiguous unticketed prompts), record `baseline_revision`, mark any BMad ticket `in-progress`, and initialize its `<stem>-result.md` ledger.
{% endif %}
  - Optionally dispatch one read-only exploration subagent to write concise shared research notes outside the repo so implementer workers skip redundant codebase discovery.
- **Multi-item sequence or epic (N stories or work items):**
  - Treat items as a dependency graph (DAG), not a flat list. Use explicit order (`tickets.py` dependencies or user order), or dispatch a read-only research subagent to inspect dependencies and return a compact ordered frontier (marking blocking edges and which unblocked items can run concurrently).
  - Create or confirm one integration branch (never land multi-story work directly on `main` or `master` without explicit consent) and initialize the epic or run `<stem>-result.md` receipt (`status: in-progress`).

## 2. Dispatch and Supervise Workers

- **Sparse pointer-only handoffs:** Pass only pointers (ticket or spec paths, shared research notes, `baseline_revision`, relevant repo guides such as `TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md` if present, and exact interfaces from earlier completed items) — never paste accumulated prior-item history into later dispatches.
- **Compact return contract:** Instruct every worker to write full details to its receipt or report file and reply in under 15 lines (`Status`, commit SHA, 1-line verification summary, concerns, receipt or report path).
- **Single-item delegation:** Batch tiny same-shape edits across files into one worker; split genuinely independent slices across bounded worker(s). Instruct each worker to implement and test directly without invoking `bmad-agent-dev`, spawning nested orchestrators, or running duplicate reviewers.
- **Multi-item frontier execution:** For each unblocked frontier item, spawn a fresh `bmad-agent-dev` worker with `workflow.interactive=false` and `workflow.orchestrator=false` (passing `workflow.review=none` when the active review level is `none`, `low`, or `medium` so review runs once on the integration branch; pass `workflow.review=high` when running `high` so each item clears a per-item review gate before merge).
  - Run tightly coupled items sequentially on the integration branch.
  - Run independent frontier items concurrently in isolated git worktrees (each basing on the integration branch tip, verifying, and merging the integration tip back before reporting), using a dedicated merger subagent to merge each completed worktree onto the integration branch and unlock the next frontier wave.
- **4-state escalation:** Require workers to report `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, or `BLOCKED`, explicitly permitting escalation when stuck. Never retry `BLOCKED` unchanged: supply missing context, split the item smaller, escalate to a stronger model when supported, or record a ruling (or pause for the user when interactive) on spec contradictions, `hitl`, or irreversible actions.

## 3. Verify and Review

{% if workflow.verify_commands %}
- **Verification:** Ensure these configured verification commands pass on the integrated result:
{% for cmd in workflow.verify_commands %}
  - `{{ cmd }}`
{% endfor %}
{% else %}
- **Verification:** Ensure the repo's relevant verification suite passes on the integrated result (recording any unrun slow or external suite as `NOT VERIFIED`).
{% endif %}
- **Review selection:** Apply the requested review level, defaulting to `{{ workflow.review }}`:
{% for level in workflow.review_levels %}
{% set oprompt = level.get("prompt", "") | trim %}
{% if oprompt %}
{% set odesc = level.get("description", "") %}
{% set olm = level.get("model", "") | trim %}
{% set oeff = olm if olm else (workflow.review_model | trim if level.code not in ("none", "low") else "") %}
  - **{{ level.code }}** ({{ odesc }}): {{ oprompt }}
{% if oeff %}
    Target reviewer: {{ oeff }} (fall back to default host subagents with a note if unavailable).
{% endif %}
{% endif %}
{% endfor %}
  On multi-item runs, `low` and `medium` run once over the full integration branch after all items land; `high` runs both per-item gates during Section 2 and one final whole-branch integration review here.
{% if workflow.interactive %}
- **Delegated fix pass:** Dispatch confirmed in-scope review findings to a single fresh fix worker (proving subtle defects with regression tests), then re-run verification checks and ensure they pass — stop and report if a root cause stays unresolved.
{% else %}
- **Delegated fix pass:** Dispatch confirmed in-scope review findings to a single fresh fix worker (proving subtle defects with regression tests), then re-run verification checks and ensure they pass — stop, report, and mark affected tickets or receipts `blocked` with `blocked_reason` if a root cause stays unresolved.
{% endif %}

## 4. Finalize

- **Single item:** Read `{{ rendered("references/finalize.md") }}` fully and follow it, finalizing the same `<stem>-result.md` receipt in place.
- **Multi-item sequence or epic:**
  - Clean up temporary worker git worktrees once merged, and keep the run `<stem>-result.md` receipt on disk (never delete it — `bmad-retrospective` reads it alongside child story receipts).
  - Confirm each completed ticket has its own `<slug>-result.md` receipt and `built` status via `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` (`find`, `mark`, `note`).
  - Finalize the parent `<stem>-result.md` receipt with frontmatter (`status: built` or `blocked` with `blocked_reason`, `interactive`, `review`, optional `review_model`, `baseline_revision`), integration branch, per-item receipt links, and `## Review`. Include a roll-up `## Verification & AC Proof` table mapping every parent/epic requirement, invariant, OKR, and `Done when` criterion to a verified child receipt row or an executed integration check (mark unrun items `NOT VERIFIED`; drop zero criteria).
{% if workflow.interactive %}
  - List any out-of-scope findings collected across workers as 1-line `Follow-ups:` bullets at the end and ask whether to tackle any next, append them to `{{ initiative_folder }}/deferred-work.md`, or ignore them.
{% else %}
  - Append real out-of-scope findings collected across workers to `{{ initiative_folder }}/deferred-work.md` and list them under `Follow-ups:`.
{% endif %}
  - Close concisely in pragmatic ASD-STE100 prose with the integration branch, clickable parent and per-item receipt paths, verification summary, any blocked items or unverified risks, and `Follow-ups:`.
{% if workflow.on_complete %}
  - Then run: {{ workflow.on_complete }}
{% endif %}
{% endif %}
