# Debug

Isolate the root cause of a defect and ship the smallest verified fix without unrelated refactors.
{% if not workflow.interactive %}

For `'Halt after planning.'`, `plan_checkpoint`, `done_checkpoint`, or orchestrator runs, read `{{ rendered("references/factory-contract.md") }}` first.
{% endif %}

1. **Status, clean tree & reproduce:**
{% if workflow.interactive %}
   - Check any named ticket or receipt (`status: done` -> verify in code if unsure, then stop and ask before reopening) and check `git status` (ask before mixing unexpected uncommitted edits in target files).
{% else %}
   - Check any named ticket or receipt (`status: done` -> leave code untouched and exit `status: blocked` with `blocked_reason`: ticket is already `done`), honor any spec checkpoint in `{{ rendered("references/factory-contract.md") }}`, and check `git status` (exit `status: blocked` if unexpected uncommitted edits touch target files).
{% endif %}
   - Reproduce the failure before modifying repository code or tests, using available tests, logs, runtime or browser tools, and recent git history. Tighten flaky repros until they fail reliably.
{% if workflow.interactive %}
   - If you still cannot reproduce the bug, stop and ask for logs, artifacts, or environment access instead of guessing at fixes.
{% else %}
   - If you still cannot reproduce the bug, leave code untouched and report `status: blocked` naming what you tried instead of guessing at fixes.
{% endif %}
2. **Isolate root cause:** Read any named ticket or spec, plus `TESTING.md` and any relevant repo guides (`ARCHITECTURE.md`, `DESIGN.md`) if present, then trace the code, callers, and state (redacting secrets in any shown output) to prove why the failure occurs. After two failed hypotheses, challenge your shared assumption.
3. **Prepare and fix:**
   - Capture `baseline_revision` (full `HEAD` SHA or `NO_VCS`, keeping any prior value on resume) and mark ticketed work `in-progress` with `--baseline <sha>`.
{% if workflow.interactive %}
   - Pause before editing only if a material behavior choice would require guessing.
{% endif %}
   - Write a failing regression test and apply the minimal root-cause fix without weakening existing contracts.
4. **Verify, review, and finalize:** Read `{{ rendered("references/verify-review.md") }}` fully and follow it (include the root cause in your closing reply).

**Ticket CLI (when working a BMad ticket):** Use `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `find`, `mark <ref> in-progress --baseline <sha>`, and `mark <ref> blocked --blocked "<reason>"` (on exit `2` for a tracker store, update `<slug>-result.md` frontmatter directly and keep ticket files immutable).
