# Refactor Workflow

Improve internal structure without changing externally observable behavior.
{% if workflow.mode == "auto" %}

When driven by `'Halt after planning.'`, `plan_checkpoint`, `done_checkpoint`, or an external orchestrator, load `{{ rendered("references/factory-contract.md") }}` first.
{% endif %}

1. **Clean tree & context:** Read `AGENTS.md`, any named ticket or spec, and relevant repo docs (`ARCHITECTURE.md`, `CONTRIBUTING.md`).
{% if workflow.mode == "interactive" %}
   Check `git status` and ask before mixing uncommitted edits with the refactor. If an existing ticket or receipt is already `status: done`, stop and ask before reopening; pause on scope only if a structural boundary or public contract is unclear.
{% else %}
   Check `git status`; if unrelated uncommitted edits exist, halt `status: blocked` with `blocked_reason`. When already `status: done`, leave files untouched and exit `status: blocked` (`blocked_reason`: ticket is already `done`). Honor any spec checkpoint in `{{ rendered("references/factory-contract.md") }}` before editing.
{% endif %}
2. **Green baseline:** Run affected checks and tests before editing.
{% if workflow.mode == "interactive" %}
   If the baseline is red, surface failures and confirm before proceeding.
{% else %}
   If the baseline is red, mark `blocked` with the failure details and stop.
{% endif %}
3. **Cover and refactor:** Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`, preserving any existing value on resume) and mark any BMad ticket `in-progress` with `--baseline <sha>`. Add characterization tests where coverage is thin, then apply small behavior-preserving steps keeping public contracts intact; after two failed fixes on the same check, re-examine your root assumption.
4. **Verify, review, and finalize:** Hand off to `{{ rendered("references/build.md") }}` from Section 3 through the end to run checks, configured review, receipt generation, commit, ticket updates, and any completion hook.

**Ticket CLI (when ticketed):** Run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `find`, `mark <ref> in-progress --baseline <sha>`, or `mark <ref> blocked --blocked "<reason>"`; if `mark` exits `2` on a tracker store, update `<slug>-result.md` frontmatter directly without modifying ticket files.
