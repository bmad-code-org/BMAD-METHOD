# Debug Workflow

Isolate the root cause of a defect and ship the smallest verified fix without unrelated refactors.
{% if workflow.mode == "auto" %}

When driven by `'Halt after planning.'` or an orchestrator, load `{{ rendered("references/factory-contract.md") }}` first.
{% endif %}

1. **Reproduce first:** Observe the failure with a read-only command before modifying code or test files (write the regression test only after any checkpoint or approval). Read `AGENTS.md` and relevant repo docs (`CONTRIBUTING.md`, `SECURITY.md`, `DESIGN.md`).
2. **Isolate root cause:** Trace live code, callers, and state to prove why the failure occurs. After two failed hypotheses, challenge the shared assumption instead of patching symptoms.
3. **Scope & fix:** Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`) and `mode: {{ workflow.mode }}` before editing, preserving any existing `baseline_revision` on a resumed ticket receipt (`<slug>-result.md` or legacy `*-plan.md`).
{% if workflow.mode == "interactive" %}
   Confirm fix scope when ticketed; if the ticket or receipt is already `status: done`, ask before reopening. Mark `in-progress` with `--baseline <sha>` before editing.
{% else %}
   Pause at `status: ready-for-dev` without editing code or tests when `'Halt after planning.'` applies (or `plan_checkpoint` on an unrefined entry). If already `status: done`, leave code untouched and report `status: blocked` (`blocked_reason`: ticket is already `done`). Otherwise mark `in-progress` with `--baseline <sha>`.
{% endif %}
   Write a failing regression test and apply the minimal root-cause fix without breaking existing contracts.
{% if workflow.review != "none" %}
4. **Verify and review ({{ workflow.max_loops }} passes):** Run up to {{ workflow.max_loops }} passes confirming the regression test and suite pass without weakening assertions:
{% else %}
4. **Verify ({{ workflow.max_loops }} passes):** Run up to {{ workflow.max_loops }} passes confirming the regression test and suite pass without weakening assertions:
{% endif %}
   Discover and run the repo's check, lint, type, and test commands from `AGENTS.md` or repository config, then the full test suite.
{% if workflow.verify_commands %}
   Always include these configured commands:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% endif %}
{% if workflow.review == "quick" %}
   Audit the diff since `baseline_revision` (including untracked files) inline using `{{ rendered("references/review.md") }}`, inspecting changed code and callers cold before checking the bug contract, `AGENTS.md`, and base-branch `REVIEW.md`.
{% elif workflow.review in ("thorough", "cross-model") %}
   Without reading `{{ rendered("references/review.md") }}` here or narrating the fix, dispatch fresh reviewer subagent(s) scaled to fix size, risk, distinct subsystems, and current depth/effort (one fresh reviewer for a focused fix, or parallel reviewers with distinct diff-specific angles for cross-cutting fixes). Supply only pointers: `{{ rendered("references/review.md") }}`, the diff since `baseline_revision` (including untracked files), affected callers, `AGENTS.md`, base-branch `REVIEW.md`, raw test output, and any ticket/spec file path unread until Pass 2.
{% if workflow.review == "cross-model" %}
   Run the reviewer(s) on a second model family when the host supports model selection (otherwise use the default model and note the fallback).
{% endif %}
{% endif %}
{% if workflow.review != "none" %}
   Treat reviewer findings as unverified claims — confirm each against live code, reproduce any subtle or edge-case finding with a failing test before adding guards, fix confirmed in-scope findings, and on follow-up passes run a single scoped re-review over only the fix diff and prior findings.
{% if workflow.mode == "interactive" %}
   If review surfaces an optional `Incidental` pre-existing bug outside scope, ask whether to ignore it, record it for later (`<slug>-result.md` or `deferred-work.md`), fix it now, or open a follow-up stacked PR.
{% else %}
   Record any real optional `Incidental` pre-existing bug as a 1-line `Follow-ups:` bullet without expanding scope.
{% endif %}
   If checks stay red or confirmed review findings remain unresolved after {{ workflow.max_loops }} passes, mark `blocked` with failing output or open findings and stop.
{% else %}
   If checks stay red after {{ workflow.max_loops }} passes, mark `blocked` with failing output and stop.
{% endif %}
{% if workflow.commit == "local" %}
5. **Close:** When ticketed or specced, write `<slug>-result.md` (preserving `baseline_revision`, with `## Verification & AC Proof`), mark `status: built`, commit locally without pushing (skip on `NO_VCS`), and report root cause, changed files, executed commands, and observed results.
{% else %}
5. **Close:** When ticketed or specced, write `<slug>-result.md` (preserving `baseline_revision`, with `## Verification & AC Proof`), mark `status: built`, leave verified changes uncommitted in the working tree, and report root cause, changed files, executed commands, and observed results.
{% endif %}

## Ticket CLI (Only When Ticketed)

When working a BMad ticket (named ref, `tickets/` or `backlog/` file, or active `Ticket tree:`), use `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `find <ref>`, `mark <ref> in-progress --baseline <sha>`, `mark <ref> built`, and `mark <ref> blocked --blocked "<reason>"`. On exit `2` (tracker store) or without a tree, update `<slug>-result.md` frontmatter directly and keep ticket files immutable.
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
