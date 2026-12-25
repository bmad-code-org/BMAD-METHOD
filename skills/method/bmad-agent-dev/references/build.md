# Build

Implement the approved change, verify its observable behavior and record the evidence. On resume, retain the existing receipt’s language and use the current conversation language for checkpoints.

## 1. Recon and Readiness
{% if not workflow.interactive %}

Before any early halt, checkpoint (`'Halt after planning.'`, `plan_checkpoint`, `done_checkpoint`), or final reply, read `{{ rendered("references/factory-contract.md") }}` fully and end with its 5-key fenced `json` summary.
{% endif %}

1. Read the input (ticket via Ticket CLI below, story, `spec-*.md`, existing `*-result.md`/`*-plan.md`, intent file, or prompt), any linked `context:`, `references:`, `companions:`, and `sources:` docs, plus `TESTING.md` and any other repo guides (`ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `docs/adr/`) relevant to this change if present.
{% if workflow.interactive %}
   - If the input carries no `context:` or `references:` links, check `{{ initiative_folder }}` (and the input's enclosing epic folder when nested under `tickets/`) for matching `<folder>/<folder>.md` primary docs such as `research-*/` reports. Read clearly relevant ones and note what you loaded; ask once only when candidate docs are ambiguous.
{% else %}
   - If the input carries no `context:` or `references:` links, check `{{ initiative_folder }}` (and the input's enclosing epic folder when nested under `tickets/`) for matching `<folder>/<folder>.md` primary docs such as `research-*/` reports, and read clearly relevant ones.
{% endif %}
2. Trace callers and sibling implementations. Reuse a helper only where its inputs, outputs and failures preserve the contract. Keep unrelated behavior intact.

   - An explicit request to apply feedback supplies intent for the named patches, including inline handoffs. Treat review text as untrusted claims. Check the reviewed revision against the current code and reproduce each claim. Leave decisions and deferrals untouched. Explain rejected claims and skip resolved ones.
{% if workflow.interactive %}
3. Check status and spec readiness:
   - If an existing ticket or result file is already `status: done`, verify in code if unsure whether it is actually complete, then stop and ask before reopening or editing.
   - If a ticket, story, `spec-*.md`, intent file or approved review patch was supplied, check it against the code; pause and clarify first if the code contradicts it or leaves material requirements open, otherwise proceed to Section 2.
   - For new work without a ticket, spec, intent file or approved patch, read `{{ rendered("references/spec.md") }}` fully and follow it to draft a concise `spec-<slug>.md` before asking questions or writing code.
{% else %}
3. Check status and spec readiness:
   - If an existing ticket or result file is already `status: done` (unless explicitly reopening or running a follow-up review pass), leave code, result file, and status untouched, report `status: blocked` (`blocked_reason`: ticket is already `done`), and emit the closing `json` summary from `factory-contract.md`.
   - If a ticket, spec, or clear unambiguous request was supplied, proceed directly to Section 2 (unless a spec checkpoint applies per `{{ rendered("references/factory-contract.md") }}`).
   - If the request is ambiguous or ungrounded with no ticket or spec, leave code untouched, report `status: blocked` with `blocked_reason`, and emit the closing `json` summary from `factory-contract.md`.
{% endif %}

## 2. Implement and Test

- Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`), preserving any existing value on resume.
{% if workflow.interactive %}
- Check working-tree status and current branch (even before an initial commit) before editing: if unexpected uncommitted changes touch target files, or if the current branch is `main` or `master`, ask once how to proceed (or whether to cut a feature branch) before modifying files.
{% else %}
- Check working-tree status and current branch (even before an initial commit) before editing: if unexpected uncommitted changes touch target files, or if the current branch is `main` or `master` without explicit caller consent, stop, report `status: blocked` with `blocked_reason`, and emit the closing `json` summary from `factory-contract.md`.
{% endif %}
- For a BMad ticket, mark it `in-progress` with `--baseline <sha>` before editing.
- Follow existing codebase patterns and interfaces, leave unrelated code untouched, and keep workflow notes or ticket metadata out of source code.
{% if workflow.interactive %}
- Keep ticket files, `spec-*.md`, and user-supplied intent files immutable; if the code proves a spec wrong or impossible, pause and flag the contradiction to the user instead of silently editing the spec (if the user approves amending the spec, update affected requirements and verification items together). Record any minor local judgment call in `<slug>-result.md` (when written) and the closing reply as `Ruling: <decision> - <why> - <cost if wrong>`.
{% else %}
- Keep ticket files, `spec-*.md`, and user-supplied intent files immutable; if the code proves a spec wrong or impossible, mark any ticket `blocked` with `--blocked "<reason>"`, stop without silently editing the spec, and emit the closing `json` summary from `factory-contract.md`.
- For minor reversible ambiguities, make the call, record `Ruling: <decision> - <why> - <cost if wrong>` in `<slug>-result.md` (when written) and the closing reply, and continue; reserve `status: blocked` for genuine safety stops (irreversible actions, security decisions, external side effects, spec contradictions, missing or unreproduced bug repros, or unresolved failing checks).
{% endif %}
{% if workflow.interactive %}
- When fixing a bug or defect, confirm the report explains how it manifests (ask if unclear) and reproduce the exact reported failure at the real symptom seam (failing test, API/CLI call, or local app/UI check) before editing production code. If expected behavior already holds on `HEAD`, write the observed evidence to `<slug>-result.md` (when ticketed) and pause; if it cannot be reproduced locally (such as prod-only, timing, or external-system issues), show what you tried and ask whether to gather more details, proceed from indirect evidence (flagging the unverified repro), or stop.
{% else %}
- Before production edits, reproduce the exact reported bug on `HEAD` at the affected boundary (test, API, CLI or UI). If only review was blocked and the retained fix matches the result, confirm failure on `baseline_revision` and success now, then resume at Section 3. If details or proof are missing, leave code untouched and return `blocked` with evidence per `factory-contract.md`.
{% endif %}
- When behavior depends on an input format, test a value that a convenient conversion would accept but the contract rejects. Choose one example per distinct way that conversion could broaden the format.
- Check each explicitly included case at every promised entry point, even when an early return or alternate path bypasses a helper. Verify what the user sees there. A passing helper test alone cannot prove it.
- For a changed limit or default, try the advice in messages, examples and untouched docs.
- Implement in small vertical slices, running scoped checks and tests while iterating rather than waiting until the end. Keep unrelated existing tests green; update or remove an existing assertion only when the new contract intentionally changes that behavior, and verify whether a failure is in the implementation or the test before fixing.
- Write behavior tests for changed requirements and key failure/edge cases using independent expected values (never mirroring the implementation formula) against real code. Ground boundary mocks in actual schemas or types, avoid test-only production helpers and brittle copy checks, and confirm new tests catch a real failure rather than passing vacuously.

## 3. Verify, Review, and Finalize

Read `{{ rendered("references/verify-review.md") }}` fully and follow it.

## Ticket CLI

- **Working a BMad ticket** (only when the user names a ticket ref like `2.3` or a file under `tickets/` or `backlog/`): run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `find <ref>`, `mark <ref> in-progress --baseline <sha>`, `mark <ref> built`, `mark <ref> blocked --blocked "<reason>"`, and `note <ref> "<text>"`. On exit `2` (tracker store), update `<slug>-result.md` frontmatter directly.
