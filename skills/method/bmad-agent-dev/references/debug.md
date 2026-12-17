# Debug

Isolate the root cause of a defect and ship the smallest verified fix without unrelated refactors.
{% if not workflow.interactive %}

For `'Halt after planning.'`, `plan_checkpoint`, `done_checkpoint`, or orchestrator runs, read `{{ rendered("references/factory-contract.md") }}` first.
{% endif %}

1. **Reproduce first:** Reproduce the failure before modifying repository code or tests, using available tests, logs, runtime or browser tools, and recent git history. Tighten flaky repros until they fail reliably.
{% if workflow.interactive %}
   If you still cannot reproduce the bug, stop and ask for logs, artifacts, or environment access instead of guessing at fixes.
{% else %}
   If you still cannot reproduce the bug, leave code untouched and report `status: blocked` naming what you tried instead of guessing at fixes.
{% endif %}
2. **Isolate root cause:** Read any named ticket or spec, plus `TESTING.md` and any relevant repo guides (`ARCHITECTURE.md`, `DESIGN.md`) if present, then trace the code, callers, and state (redacting secrets in any shown output) to prove why the failure occurs. After two failed hypotheses, stop patching symptoms and challenge your shared assumption.
3. **Prepare and fix:** Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`), preserving any existing value on resume.
{% if workflow.interactive %}
   If an existing ticket or receipt is already `status: done`, ask before reopening; otherwise proceed directly from a clear ticket or repro (pause only if a material behavior choice would require guessing). Mark any BMad ticket `in-progress` with `--baseline <sha>` before editing.
{% else %}
   If already `status: done`, leave code untouched and report `status: blocked` (`blocked_reason`: ticket is already `done`). Otherwise honor any spec checkpoint in `{{ rendered("references/factory-contract.md") }}` and mark any BMad ticket `in-progress` with `--baseline <sha>` before editing.
{% endif %}
   Write a failing regression test and apply the minimal root-cause fix without weakening existing contracts.
4. **Verify, review, and close:** Follow `{{ rendered("references/build.md") }}` from Section 3 (Verify and Review) through Section 4 (`{{ rendered("references/finalize.md") }}`) for checks, configured review, `<slug>-result.md` receipt, commit, ticket updates, and completion hooks (include root cause in your closing reply).

**Ticket CLI (when working a BMad ticket):** Use `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `find`, `mark <ref> in-progress --baseline <sha>`, and `mark <ref> blocked --blocked "<reason>"` (on exit `2` for a tracker store, update `<slug>-result.md` frontmatter directly and keep ticket files immutable).
