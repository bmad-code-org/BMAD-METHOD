{% if workflow.interactive or workflow.orchestrator %}
# Orchestrated Build

Coordinate fresh subagents or harness workers across a large build, multi-story sequence, or epic while keeping parent context small. Never edit product or test files directly in this session, and keep large diffs, file dumps, and verbose logs out of parent context.

- **Harness capability check:** Use subagents or whatever worker/session primitives this host provides. If write-capable subagents or workers are unavailable here, note that in one line and switch to `{{ rendered("references/build.md") }}`.
- **Depth limit and live result file:** Keep orchestration depth at 1 — workers never launch nested orchestrators or spawn nested review subagents. Track phase and item progress in your harness checklist tool (if present) and in a live `<stem>-result.md` result file kept on disk (`status: in-progress` while running, recording item status, commit SHAs, escalations, rulings, and friction notes so state survives compaction and feeds `bmad-retrospective` afterward).
- **Result file path:** Place `<stem>-result.md` beside `epic-<slug>.md` (outside `tickets/`, as `epic-<slug>-result.md`) or beside the input ticket/spec when it already sits inside `{{ initiative_folder }}` or the ticket tree; for an outside repo file, remote issue, or plain prompt, write `{{ initiative_folder }}/<slug>-result.md`.
- **Ticket CLI (when working BMad tickets or an epic):** Run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `status`, `next`, `find <ref>`, `trace`, `mark <ref> in-progress --baseline <sha>`, `mark <ref> built`, `mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`), and `note <ref> "<text>"`. When `mark` exits `2` on a tracker store, edit the local result file frontmatter directly.
- **Waiting on workers:** Wait on host completion notifications without arming fallback wakeup or heartbeat timers (dangling timers can keep headless sessions open after completion). Only poll when a host has no completion notifications, keeping intervals bounded and cancelling any timer before closing.

## 1. Scope, Ordering, and Shared Exploration
{% if not workflow.interactive %}

For checkpoint or external factory runs, follow `{{ rendered("references/factory-contract.md") }}`.
{% endif %}

- **Resume check:** If an existing `<stem>-result.md` result file has `status: in-progress`, read it and verify recorded commit SHAs against VCS history first. Reconcile any item marked `built` whose commit is missing from the integration branch (or uncommitted under `commit=none`), skip only confirmed landed items, preserve `baseline_revision`, and resume from the next unfinished frontier item rather than re-initializing.
- **Single item (1 large story, spec, or feature):**
{% if workflow.interactive %}
  - If no ticket, spec, or intent file was supplied, dispatch a read-only research subagent for light recon, then run `{{ rendered("references/spec.md") }}` in this session before dispatching implementation.
  - Check `status: done`, `hitl`, working-tree status, and current branch (even before an initial commit); ask before reopening, starting a `hitl` ticket, mixing dirty target files, or editing directly on `main` or `master`. Record `baseline_revision`, mark any BMad ticket `in-progress` with `--baseline <sha>`, and initialize its `<stem>-result.md` result file.
{% else %}
  - Check `status: done`, `hitl`, spec checkpoints, working-tree status, and current branch (even before an initial commit); exit `status: blocked` with `blocked_reason` on `hitl` tickets, dirty target files, ambiguous unticketed prompts, or `main`/`master` without explicit consent. Record `baseline_revision`, mark any BMad ticket `in-progress` with `--baseline <sha>`, and initialize its `<stem>-result.md` result file.
{% endif %}
  - Optionally dispatch one read-only exploration subagent to write concise shared research notes outside the repo so implementer workers skip redundant codebase discovery.
- **Multi-item sequence or epic (N stories or work items):**
  - Treat items as a dependency graph (DAG), not a flat list. On a BMad ticket tree, query `tickets.py status` and `tickets.py next` to read the ready frontier directly; for arbitrary unlinked items, dispatch a read-only research subagent to map blocking dependencies and return a compact ordered frontier.
  - Before dispatching any parallel wave, check that concurrent items will not edit the same files or invent conflicting types or interfaces; serialize overlapping items or pin shared interfaces first.
  - Create or confirm one integration branch (never land multi-story work directly on `main` or `master` without explicit consent), record its starting `HEAD` SHA (or `NO_VCS`) as `baseline_revision`, and initialize the epic or run `<stem>-result.md` result file (`status: in-progress`) before dispatching workers.

## 2. Dispatch and Supervise Workers

- **File-path and VCS-ref handoffs:** Pass only file paths, VCS refs, and brief interfaces (ticket or spec paths, shared research notes, `baseline_revision`, relevant repo guides such as `TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `docs/adr/` if present, and exact interfaces from earlier completed items) — never paste accumulated prior-item history into later dispatches.
- **Single-item delegation:** Batch tiny same-shape edits across files into one worker; split genuinely independent slices across bounded worker(s) sequentially, or in isolated worktrees when committing (merging any single-item worktrees onto the integration branch before Section 3 verification). For a reported bug or defect, require the worker to reproduce the failure at the real symptom seam on `HEAD` and stop with observed evidence before editing production code if it does not reproduce. Instruct each worker to implement and test directly (no nested orchestrators or reviewers), write details to its report file, and reply in under 15 lines (`DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED`, commit SHA, 1-line verification summary, concerns, report path).
{% set has_none = namespace(ok=false) %}
{% for level in workflow.review_levels %}
{% if level.code == "none" and level.get("prompt", "") | trim %}
{% set has_none.ok = true %}
{% endif %}
{% endfor %}
{% if workflow.interactive %}
- **Multi-item frontier execution:** Before dispatching any `hitl` ticket, pause and ask the user how to proceed. For each remaining unblocked frontier item, spawn a fresh `bmad-agent-dev` worker with `workflow.interactive=false`, `workflow.orchestrator=false`, and `workflow.on_complete=""` (so completion hooks run once at the end, not per item).
{% else %}
- **Multi-item frontier execution:** Before dispatching workers, never grant write authority to a `hitl` ticket — mark it `blocked` via `tickets.py mark <ref> blocked --blocked "hitl ticket requires human approval"` (or frontmatter directly) and park dependent items. For each remaining unblocked frontier item, spawn a fresh `bmad-agent-dev` worker with `workflow.interactive=false`, `workflow.orchestrator=false`, and `workflow.on_complete=""` (so completion hooks run once at the end, not per item).
{% endif %}
{% if has_none.ok %}
  Also pass `workflow.review=none` to every child worker so orchestration stays strictly depth 1 (this parent owns all review gates below).
{% else %}
  Let child workers run without nested subagent reviews where possible, keeping review gates in this parent at depth 1.
{% endif %}
  - Instruct each child worker to return its compact fenced `json` summary plus at most 10 lines of summary prose.
  - Run tightly coupled items sequentially on the integration branch.
{% if workflow.commit == "local" %}
  - Run independent frontier items concurrently in isolated VCS worktrees (passing `workflow.commit=local`, with each worker operating strictly inside its own worktree root so its commit and `built` status land on the integration branch only when merged; when `baseline_revision` is `NO_VCS`, run items sequentially without worktrees). Require each worker to confirm its worktree `HEAD` includes the local integration branch tip (resetting or fast-forwarding if branched from stale `main`), merge the latest integration tip in, and re-verify tests on the merged state before reporting.
  - Use a dedicated merger subagent to merge each completed worktree onto the integration branch and confirm the merged integration state passes checks before unlocking the next frontier wave.
{% else %}
  - Because `workflow.commit` is `none`, run items sequentially without committing — or pass `workflow.commit=local` inside isolated worktrees, merge onto the integration branch, and soft-reset the merged changes back to uncommitted before finishing.
{% endif %}
  - When the active review level is `high` (or a custom level requesting per-item gates), confirm non-empty worker changes (a clean worktree and non-empty diff since `baseline_revision` for isolated commits, or the worker's modified/uncommitted paths under sequential `commit=none` or `NO_VCS`), then run the parent review + delegated fix gate against that worker root and diff before merging.
- **Handling worker reports and escalations:**
  - `NEEDS_CONTEXT`: supply the exact missing paths or answers and re-dispatch.
  - `DONE_WITH_CONCERNS`: verify each concern against code or contract before accepting or merging; delegate a targeted follow-up for any real defect or record residual risk if benign.
  - `BLOCKED` / `blocked`: never retry unchanged — supply missing context, split the item smaller, or escalate to a stronger model when supported.
{% if workflow.interactive %}
  On spec contradictions, `hitl` tickets, or irreversible actions, pause and ask the user how to proceed.
{% else %}
  For minor reversible ambiguities, make the call, record a `Ruling:` in the result file, and continue. On spec contradictions, `hitl` tickets, security-sensitive decisions, or irreversible actions, never make a unilateral ruling — mark that item `status: blocked` via `tickets.py mark <ref> blocked --blocked "<reason>"` (or frontmatter directly), park only its dependents, and continue any remaining unblocked independent frontier items (marking the parent result file `blocked` at closeout if blocked items remain).
{% endif %}

## 3. Verify and Review

{% if workflow.verify_commands %}
- **Verification:** Run all configured verification commands fresh on the merged integration result (checking actual exit codes and pass/fail counts):
{% for cmd in workflow.verify_commands %}
  - `{{ cmd }}`
{% endfor %}
{% else %}
- **Verification:** Run the full relevant repository verification suite fresh on the merged integration result — task scope bounds edits, not verification (check actual exit codes and pass/fail counts; record any unrun slow or external suite as `NOT VERIFIED`).
{% endif %}
  When any spec names a runtime check — or merged changes touch user-visible UI, HTTP/API, CLI, or persisted state and the app runs locally — verify the real running boundary on the final integrated state (starting and stopping the local app cleanly with seeded or demo data), or record any unrun check as `NOT VERIFIED`. Delegate any integration failure investigation or fix to a fresh worker rather than debugging inside parent context.
- **Review selection:** Apply the requested review level, defaulting to `{{ workflow.review }}` (for `low`, override its inline default here by delegating the two-pass protocol to one lightweight read-only subagent so full diffs stay out of parent context):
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
- **Delegated fix pass:** Send every sub-part of confirmed in-scope review findings to one fresh fix worker (with a failing behavior test for subtle defects before editing production code), then re-run verification checks fresh. Cap retries at 2 attempts per unresolved root cause before stopping and reporting it.
{% else %}
- **Delegated fix pass:** Send every sub-part of confirmed in-scope review findings to one fresh fix worker (with a failing behavior test for subtle defects before editing production code), then re-run verification checks fresh. Cap retries at 2 attempts per unresolved root cause before stopping, reporting it, and marking affected tickets or result files `blocked` via `tickets.py mark <ref> blocked --blocked "<reason>"`.
{% endif %}
  - For `high`, run this fix pass before the post-fix gap sweep in `review-high.md`, and again if the gap sweep surfaces a confirmed defect.

## 4. Finalize

- **Single item:** Read `{{ rendered("references/finalize.md") }}` fully and follow it, finalizing the same `<stem>-result.md` result file in place (it owns the closing summary and `on_complete` hook; stop there without running the multi-item closeout below).
- **Multi-item sequence or epic:**
  - Before removing any temporary worker worktree, verify its branch is merged and confirm no uncommitted, ignored, or uncopied child result files remain (copy result files out first; never force-remove a dirty worktree). Keep the parent `<stem>-result.md` result file on disk (`bmad-retrospective` reads it alongside child story result files).
  - Verify completed ticket statuses and ID coverage via `tickets.py status` and `tickets.py trace` (when working a BMad ticket tree), confirming each completed ticket has its `<slug>-result.md` result file and `built` status.
  - Finalize the parent `<stem>-result.md` result file with frontmatter (`status: built` or `blocked` with `blocked_reason`, `interactive`, `review`, optional `review_model`, `baseline_revision`), integration branch, per-item result file links, and `## Review`. Include a roll-up `## Verification & AC Proof` table mapping every parent/epic requirement, invariant, OKR, and `Done when` criterion to a verified child result file row or an executed integration check (mark unrun items `NOT VERIFIED`; drop zero criteria).
{% if workflow.commit == "local" %}
{% if workflow.interactive %}
  - Commit any remaining task-scoped integration changes (post-merge review fixes and tracked parent result updates) locally without pushing, confirming no unrelated staged files (skip if `NO_VCS` or if the user asks to leave changes uncommitted).
{% else %}
  - Commit any remaining task-scoped integration changes (post-merge review fixes and tracked parent result updates) locally without pushing, confirming no unrelated staged files (skip if `NO_VCS`).
{% endif %}
{% endif %}
{% if workflow.interactive %}
  - List any out-of-scope findings collected across workers as 1-line `Follow-ups:` bullets at the end and ask whether to tackle any next, append them to `{{ initiative_folder }}/deferred-work.md`, or ignore them.
{% else %}
  - Append real out-of-scope findings collected across workers to `{{ initiative_folder }}/deferred-work.md` and list them under `Follow-ups:`.
{% endif %}
  - Close concisely in pragmatic ASD-STE100 prose with the integration branch, clickable parent and per-item result file paths, verification summary, any `Ruling:` entries, any blocked items or unverified risks, and `Follow-ups:`.
{% if not workflow.interactive %}
  - Close multi-item closeout with one fenced `json` summary:

    ```json
    {
      "result": "<parent result file path>",
      "status": "ready-for-dev | built | blocked",
      "changed_files": ["<repo-relative path>"],
      "blocked_reason": "<reason or null>",
      "unverified_risks": ["<risk or NOT VERIFIED suite>"]
    }
    ```
{% endif %}
{% if workflow.on_complete %}
  - After multi-item closeout finishes cleanly, run:

    {{ workflow.on_complete }}
{% endif %}
{% endif %}
