{% if workflow.interactive or workflow.orchestrator %}
# Orchestrated Build

Coordinate fresh subagents or harness workers across a large build, multi-story sequence, or epic while keeping parent context small. Never edit product or test files directly in this session, and keep large diffs, file dumps, and verbose logs out of parent context.

- **Harness capability check:** Use subagents or whatever worker/session primitives this host provides. If write-capable subagents or workers are unavailable here, note that in one line and switch to `{{ rendered("references/build.md") }}`.
- **Depth limit and live receipt:** Keep orchestration depth at 1 — workers never launch nested orchestrators or spawn nested review subagents. Track phase and item progress in your harness checklist tool (if present) and in a live `<stem>-result.md` receipt kept on disk (`status: in-progress` while running, recording item status, commit SHAs, escalations, rulings, and friction notes so state survives compaction and feeds `bmad-retrospective` afterward).
- **Receipt path:** Place `<stem>-result.md` beside `epic-<slug>.md` (outside `tickets/`, as `epic-<slug>-result.md`) or beside the input ticket/spec when it already sits inside `{{ initiative_folder }}` or the ticket tree; for an outside repo file, remote issue, or plain prompt, write `{{ initiative_folder }}/<slug>-result.md`.
- **Ticket CLI (when working BMad tickets or an epic):** Run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `status`, `next`, `find <ref>`, `trace`, `mark <ref> in-progress --baseline <sha>`, `mark <ref> built`, `mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`), and `note <ref> "<text>"`. When `mark` exits `2` on a tracker store, edit the local receipt frontmatter directly.
- **Waiting on workers:** Prefer host completion notifications; if polling is required, check live children on bounded intervals so stalled or lost workers are caught promptly.

## 1. Scope, Ordering, and Shared Exploration
{% if not workflow.interactive %}

For checkpoint or external factory runs, follow `{{ rendered("references/factory-contract.md") }}`.
{% endif %}

- **Single item (1 large story, spec, or feature):**
{% if workflow.interactive %}
  - If no ticket, spec, or intent file was supplied, dispatch a read-only research subagent for light recon, then run `{{ rendered("references/spec.md") }}` in this session before dispatching implementation.
  - Check `status: done` and `git status` for unexpected dirty target files (ask the user before reopening or mixing edits), record `baseline_revision`, mark any BMad ticket `in-progress` with `--baseline <sha>`, and initialize its `<stem>-result.md` receipt.
{% else %}
  - Check `status: done`, spec checkpoints, and `git status` for unexpected dirty target files (exit `status: blocked` with `blocked_reason` on conflicts or ambiguous unticketed prompts), record `baseline_revision`, mark any BMad ticket `in-progress` with `--baseline <sha>`, and initialize its `<stem>-result.md` receipt.
{% endif %}
  - Optionally dispatch one read-only exploration subagent to write concise shared research notes outside the repo so implementer workers skip redundant codebase discovery.
- **Multi-item sequence or epic (N stories or work items):**
  - Treat items as a dependency graph (DAG), not a flat list. On a BMad ticket tree, query `tickets.py status` and `tickets.py next` to read the ready frontier directly; for arbitrary unlinked items, dispatch a read-only research subagent to map blocking dependencies and return a compact ordered frontier.
  - Create or confirm one integration branch (never land multi-story work directly on `main` or `master` without explicit consent) and initialize the epic or run `<stem>-result.md` receipt (`status: in-progress`).

## 2. Dispatch and Supervise Workers

- **File-path and git-ref handoffs:** Pass only file paths, git refs, and brief interfaces (ticket or spec paths, shared research notes, `baseline_revision`, relevant repo guides such as `TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md` if present, and exact interfaces from earlier completed items) — never paste accumulated prior-item history into later dispatches.
- **Single-item delegation:** Batch tiny same-shape edits across files into one worker; split genuinely independent slices across bounded worker(s). Instruct each worker to implement and test directly (no nested orchestrators or reviewers), write details to its report file, and reply in under 15 lines (`DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`, commit SHA, 1-line verification summary, concerns, report path).
{% set has_none = namespace(ok=false) %}
{% for level in workflow.review_levels %}
{% if level.code == "none" and level.get("prompt", "") | trim %}
{% set has_none.ok = true %}
{% endif %}
{% endfor %}
- **Multi-item frontier execution:** For each unblocked frontier item, spawn a fresh `bmad-agent-dev` worker with `workflow.interactive=false`, `workflow.orchestrator=false`, and `workflow.on_complete=""` (so completion hooks run once at the end, not per item).
{% if has_none.ok %}
  Also pass `workflow.review=none` to every child worker so orchestration stays strictly depth 1 (this parent owns all review gates below).
{% else %}
  Let child workers run without nested subagent reviews where possible, keeping review gates in this parent at depth 1.
{% endif %}
  - Instruct each child worker to return its compact fenced `json` summary plus at most 10 lines of summary prose.
  - Run tightly coupled items sequentially on the integration branch.
{% if workflow.commit == "local" %}
  - Run independent frontier items concurrently in isolated git worktrees (passing `workflow.commit=local`, each basing on the integration branch tip, verifying, and merging the integration tip back before reporting), using a dedicated merger subagent to merge each completed worktree onto the integration branch and unlock the next frontier wave.
{% else %}
  - Because `workflow.commit` is `none`, run items sequentially without committing — or pass `workflow.commit=local` inside isolated worktrees, merge onto the integration branch, and soft-reset the merged changes back to uncommitted before finishing.
{% endif %}
  - When the active review level is `high` (or a custom level requesting per-item gates), run the parent review + delegated fix gate against each completed item's diff (`baseline..worker_tip`) before merging it into the integration branch.
- **Handling escalations and blockers:** Permit workers to escalate when stuck and never retry a `BLOCKED` or `blocked` item unchanged — supply missing context, split the item smaller, or escalate to a stronger model when supported.
{% if workflow.interactive %}
  On spec contradictions, `hitl` tickets, or irreversible actions, pause and ask the user how to proceed.
{% else %}
  For minor local ambiguities, record a `Ruling:` in the receipt and continue. On spec contradictions, `hitl` tickets, security-sensitive decisions, or irreversible actions, never make a unilateral ruling — mark the item and parent receipt `status: blocked` via `tickets.py mark <ref> blocked --blocked "<reason>"` (or frontmatter directly) and stop or park dependent items.
{% endif %}

## 3. Verify and Review

{% if workflow.verify_commands %}
- **Verification:** Ensure these configured verification commands pass on the integrated result:
{% for cmd in workflow.verify_commands %}
  - `{{ cmd }}`
{% endfor %}
{% else %}
- **Verification:** Ensure the repo's relevant verification suite passes on the integrated result (recording any unrun slow or external suite as `NOT VERIFIED`).
{% endif %}
- **Review selection:** Apply the requested review level, defaulting to `{{ workflow.review }}` (for `low`, delegate the inline two-pass protocol to one lightweight read-only subagent so full diffs stay out of parent context):
{% for level in workflow.review_levels %}
{% set oprompt = level.get("prompt", "") | trim %}
{% if oprompt %}
{% set odesc = level.get("description", "") | trim %}
{% set olm = level.get("model", "") | trim %}
{% set oeff = "" if level.code in ("none", "low") else (olm if olm else (workflow.review_model | trim)) %}
{% if odesc %}
  - **{{ level.code }}** ({{ odesc }}): {{ oprompt }}
{% else %}
  - **{{ level.code }}**: {{ oprompt }}
{% endif %}
{% if oeff %}
    Reviewer target: {{ oeff }} (fall back to default host subagents on the session model with a note if unavailable).
{% endif %}
{% endif %}
{% endfor %}
  On multi-item runs, `low`, `medium`, or custom single-gate levels run once over the integration branch after all items land; `high` runs both per-item gates (before merge) and one final whole-branch review here.
{% if workflow.interactive %}
- **Delegated fix pass:** Dispatch confirmed in-scope review findings to a single fresh fix worker (proving subtle defects with a failing behavior test before editing production code), then re-run verification checks and ensure they pass — stop and report if a root cause stays unresolved.
{% else %}
- **Delegated fix pass:** Dispatch confirmed in-scope review findings to a single fresh fix worker (proving subtle defects with a failing behavior test before editing production code), then re-run verification checks and ensure they pass — stop, report, and mark affected tickets or receipts `blocked` via `tickets.py mark <ref> blocked --blocked "<reason>"` if a root cause stays unresolved.
{% endif %}

## 4. Finalize

- **Single item:** Read `{{ rendered("references/finalize.md") }}` fully and follow it, finalizing the same `<stem>-result.md` receipt in place.
- **Multi-item sequence or epic:**
  - Clean up temporary worker git worktrees once merged, and keep the parent `<stem>-result.md` receipt on disk (`bmad-retrospective` reads it alongside child story receipts).
  - Verify completed ticket statuses and ID coverage via `tickets.py status` and `tickets.py trace` (when working a BMad ticket tree), confirming each completed ticket has its `<slug>-result.md` receipt and `built` status.
  - Finalize the parent `<stem>-result.md` receipt with frontmatter (`status: built` or `blocked` with `blocked_reason`, `interactive`, `review`, optional `review_model`, `baseline_revision`), integration branch, per-item receipt links, and `## Review`. Include a roll-up `## Verification & AC Proof` table mapping every parent/epic requirement, invariant, OKR, and `Done when` criterion to a verified child receipt row or an executed integration check (mark unrun items `NOT VERIFIED`; drop zero criteria).
{% if workflow.interactive %}
  - List any out-of-scope findings collected across workers as 1-line `Follow-ups:` bullets at the end and ask whether to tackle any next, append them to `{{ initiative_folder }}/deferred-work.md`, or ignore them.
{% else %}
  - Append real out-of-scope findings collected across workers to `{{ initiative_folder }}/deferred-work.md` and list them under `Follow-ups:`.
{% endif %}
  - Close concisely in pragmatic ASD-STE100 prose with the integration branch, clickable parent and per-item receipt paths, verification summary, any blocked items or unverified risks, and `Follow-ups:`.
{% if not workflow.interactive %}

Close with one fenced `json` summary:

```json
{
  "result": "<parent result receipt path>",
  "status": "ready-for-dev | built | blocked",
  "changed_files": ["<repo-relative path>"],
  "blocked_reason": "<reason or null>",
  "unverified_risks": ["<risk or NOT VERIFIED suite>"]
}
```
{% endif %}
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
{% endif %}
