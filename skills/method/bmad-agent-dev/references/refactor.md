# Refactor

Improve internal structure without changing externally observable behavior.
{% if not workflow.interactive %}

Before any early halt, checkpoint (`'Halt after planning.'`, `plan_checkpoint`, `done_checkpoint`), or final reply, read `{{ rendered("references/factory-contract.md") }}` fully and end with its 5-key fenced `json` summary.
{% endif %}

1. **Clean tree & context:** Read any named ticket or spec, plus `TESTING.md` and any relevant repo guides (`ARCHITECTURE.md`, `GLOSSARY.md`, `docs/adr/`) if present.
{% if workflow.interactive %}
   Check working-tree status and current branch (even before an initial commit); ask before mixing uncommitted edits with the refactor or editing directly on `main` or `master` (a clean feature branch makes behavior-preserving rollbacks safe). If an existing ticket or result file is already `status: done`, stop and ask before reopening; pause on scope only if a structural boundary or public contract is unclear.
{% else %}
   Check working-tree status and current branch (even before an initial commit); if unexpected uncommitted edits touch files you need to edit, or the current branch is `main` or `master` without explicit consent, halt `status: blocked` with `blocked_reason`. When already `status: done`, leave files untouched and exit `status: blocked` (`blocked_reason`: ticket is already `done`). Honor any spec checkpoint in `{{ rendered("references/factory-contract.md") }}` before editing.
{% endif %}
{% if workflow.verify_commands %}
2. **Green baseline:** Run these configured verification checks before editing:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% else %}
2. **Green baseline:** Run affected repository checks and tests before editing.
{% endif %}
{% if workflow.interactive %}
   If the baseline is red, surface failures and confirm before proceeding.
{% else %}
   If the baseline is red, mark `blocked` with the failure details and stop.
{% endif %}
3. **Cover and refactor:**
   - Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`), preserving any existing value on resume, and mark any BMad ticket `in-progress` with `--baseline <sha>`.
   - Add characterization tests where coverage is missing, then apply small behavior-preserving steps keeping public contracts intact; after two failed fixes on the same check, challenge your root assumption.
   - For wide signature or schema changes, use expand–contract steps (add the new path alongside the old, migrate callers, then remove the old path) so checks stay green at every step.
   - When behavior tests become obsolete during cleanup, update or replace them in place rather than stacking duplicate test suites.
4. **Verify, review, and finalize:** Read `{{ rendered("references/verify-review.md") }}` fully and follow it.

**Ticket CLI (when ticketed):** Run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `find`, `mark <ref> in-progress --baseline <sha>`, or `mark <ref> blocked --blocked "<reason>"`; if `mark` exits `2` on a tracker store, update `<slug>-result.md` frontmatter directly without modifying ticket files.
