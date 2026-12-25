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

- **Resume:** For an `in-progress` run or one blocked only on review, keep `baseline_revision` from `<stem>-result.md`. Verify recorded SHAs against integration history or check retained edits under `commit=none`. Reconcile missing `built` items. Skip only confirmed landed work. Resume at the first unfinished item or Section 3 if only integration review remains.
- **Single item (1 large story, spec, or feature):**
{% if workflow.interactive %}
  - If no ticket, spec, or intent file was supplied, dispatch a read-only research subagent for light recon, then run `{{ rendered("references/spec.md") }}` in this session before dispatching implementation.
  - Check `status: done`, `hitl`, working-tree status, and current branch (even before an initial commit); ask before reopening, starting a `hitl` ticket, mixing dirty target files, or editing directly on `main` or `master`. Record `baseline_revision`, mark any BMad ticket `in-progress` with `--baseline <sha>`, and initialize its `<stem>-result.md` result file.
{% else %}
  - Check `status: done`, `hitl`, spec checkpoints, working-tree status, and current branch (even before an initial commit); exit `status: blocked` with `blocked_reason` on `hitl` tickets, dirty target files, ambiguous unticketed prompts, or `main`/`master` without explicit consent. Record `baseline_revision`, mark any BMad ticket `in-progress` with `--baseline <sha>`, and initialize its `<stem>-result.md` result file.
{% endif %}
  - Optionally dispatch one read-only exploration subagent to write concise shared research notes outside the repo so implementer workers skip redundant codebase discovery.
- **Multi-item sequence or epic (N stories or work items):**
  - Resolve review depth before dispatch. For multi-item `high`, state the cost of four reviewers plus one sweep per item and again at integration. Only when explicitly requested, use `medium` per item and `high` at integration. Record both levels.
  - Treat items as a dependency graph (DAG), not a flat list. On a BMad ticket tree, query `tickets.py status` and `tickets.py next` to read the ready frontier directly; for arbitrary unlinked items, dispatch a read-only research subagent to map blocking dependencies and return a compact ordered frontier.
  - Before dispatching any parallel wave, check that concurrent items will not edit the same files or invent conflicting types or interfaces; serialize overlapping items or pin shared interfaces first.
  - For new runs, create or confirm one integration branch (never land multi-story work directly on `main` or `master` without explicit consent), record its starting `HEAD` SHA (or `NO_VCS`) as `baseline_revision`, and initialize the epic or run `<stem>-result.md` result file (`status: in-progress`) before dispatching workers.

## 2. Dispatch and Supervise Workers

Pass both effective languages and any scoped request to each worker. Keep personal settings out of shared instructions and result files.

Tell workers to return any incidental finding with evidence to the parent. Workers never expand scope or write the deferred log.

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
  - When the active review level is `high` (or a custom level requesting per-item gates), confirm non-empty worker changes (a clean worktree and non-empty diff since `baseline_revision` for isolated commits, or the worker's modified/uncommitted paths under sequential `commit=none` or `NO_VCS`), then apply the selected per-item review and delegated fixes to that worker root and diff before merging.
- **Handling worker reports and escalations:**
  - `NEEDS_CONTEXT`: supply the exact missing paths or answers and re-dispatch.
  - `DONE_WITH_CONCERNS`: verify each concern against code or contract before accepting or merging; delegate fixes only for confirmed in-scope defects. Collect separate issues for parent closeout.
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

### Parent review

{% include "references/review-gate.md" %}

- Delegate `low` to one fresh read-only reviewer with the low two-pass instructions so the diff stays out of parent context.
- For multi-item `high`, use the per-item choice above before merge and full high once after integration. Other levels run once on the integrated branch unless a custom level calls for per-item gates.
{% if workflow.interactive %}
- **Delegated fix pass:** Send all confirmed, authorized findings to one fresh fix worker (with a failing behavior test for subtle defects before editing production code), then re-run verification checks fresh. Cap retries at 2 attempts per unresolved root cause before stopping and reporting it.
{% else %}
- **Delegated fix pass:** Send all confirmed, authorized findings to one fresh fix worker (with a failing behavior test for subtle defects before editing production code), then re-run verification checks fresh. Cap retries at 2 attempts per unresolved root cause before stopping, reporting it, and marking affected tickets or result files `blocked` via `tickets.py mark <ref> blocked --blocked "<reason>"`.
{% endif %}
  - For `high`, run this fix pass before the post-fix gap sweep in `review-high.md`, and again if the gap sweep surfaces a confirmed defect.

## 4. Finalize

- **Single item:** Read `{{ rendered("references/finalize.md") }}` fully and follow it, finalizing the same `<stem>-result.md` result file in place (it owns the closing summary and `on_complete` hook; stop there without running the multi-item closeout below).
- **Multi-item sequence or epic:**
  - Before removing any temporary worker worktree, verify its branch is merged and confirm no uncommitted, ignored, or uncopied child result files remain (copy result files out first; never force-remove a dirty worktree). Keep the parent `<stem>-result.md` result file on disk (`bmad-retrospective` reads it alongside child story result files).
  - Verify completed ticket statuses and ID coverage via `tickets.py status` and `tickets.py trace` (when working a BMad ticket tree), confirming each completed ticket has its `<slug>-result.md` result file and `built` status.
  - {{ document_language_guidance }}
  - Finalize the parent `<stem>-result.md` result file with frontmatter (`status: built` or `blocked` with `blocked_reason`, `interactive`, `review`, optional `review_model`, `baseline_revision`), integration branch, per-item result file links, and `## Review`. Include a roll-up `## Verification & AC Proof` table mapping every parent/epic requirement, invariant, OKR, and `Done when` criterion to a verified child result file row or an executed integration check (mark unrun items `NOT VERIFIED`; drop zero criteria).
{% if workflow.commit == "local" %}
{% if workflow.interactive %}
  - Commit any remaining task-scoped integration changes (post-merge review fixes and tracked parent result updates) locally without pushing, confirming no unrelated staged files (skip if `NO_VCS` or if the user asks to leave changes uncommitted).
{% else %}
  - Commit any remaining task-scoped integration changes (post-merge review fixes and tracked parent result updates) locally without pushing, confirming no unrelated staged files (skip if `NO_VCS`).
{% endif %}
{% endif %}
  - {{ conversation_language_guidance }} Close concisely with the integration branch, clickable parent and per-item result file paths, verification summary, any `Ruling:` entries, any blocked items or unverified risks, and applicable follow-ups.

{% include "references/follow-ups.md" %}
{% if not workflow.interactive %}
  - End with one fenced `json` block. Set `result` to the parent result path.

{% include "references/machine-summary.md" %}
{% endif %}
{% if workflow.on_complete %}
  - After multi-item closeout finishes cleanly, run:

    {{ workflow.on_complete }}
{% endif %}
{% endif %}
