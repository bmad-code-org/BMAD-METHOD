# Finalize

Write result receipts, ticket notes, and closing replies in pragmatic ASD-STE100 technical prose (active voice, exact clickable paths and commands, concrete bounds, no filler).

- **Result receipt (`<slug>-result.md`):** Write a compact receipt whenever building against a ticket, `spec-*.md`, or user intent file, or when updating an existing live receipt (skip only for ad-hoc unticketed changes without a spec, intent file, or live receipt):
  - **Path:** When the input ticket or spec already sits inside `{{ initiative_folder }}` or the ticket tree, write `<stem>-result.md` beside it (updating an existing `-result.md` or `-plan.md` there if present). For a repo file outside `{{ initiative_folder }}` or a remote URL/issue, write `{{ initiative_folder }}/<slug>-result.md` so project directories stay clean.
  - **Frontmatter:**

    ```yaml
    ---
    title: "<short title>"
    ticket: "<exact id, backlog stem, or empty>"
    source: "<input spec/intent path or URL; omit when ticketed>"
    status: built # or blocked (with blocked_reason)
{% if workflow.interactive %}
    interactive: true
{% else %}
    interactive: false
{% endif %}
    review: "<executed level>"
    review_model: "<reviewer target if used; omit otherwise>"
    baseline_revision: "<full HEAD SHA or NO_VCS>"
    ---
    ```

  - **Verification & AC Proof:** Write `## Verification & AC Proof` (`| ID | Implementation (file:line) | Executed Test / Command | Observed Result |`) with one row per requirement, invariant, OKR, and acceptance criterion. Cite exact IDs verbatim when present (or a short verbatim handle if unnumbered — no collapsed ranges) with post-edit test or UI-state evidence, marking unrun items `NOT VERIFIED`.
  - **Review Record:** Unless review was `none`, write `## Review` recording the executed level, any reviewer target (and fallback if any), verdict, and any rejected findings with 1-line reasons (include those rejected findings in the closing reply too).
- **Ticket status:** For ticketed work, run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" mark <ref> built` (on exit `2` for a tracker store, update `<slug>-result.md` frontmatter directly). Only users or orchestrators mark `done`. Add a 1-line `note <ref> "<text>"` when downstream tickets need an interface or design decision made here.
{% if not workflow.interactive %}
  If `done_checkpoint = true`, keep ticket status at `built`, note the sign-off checkpoint per `{{ rendered("references/factory-contract.md") }}`, and complete the remaining finalization steps and closing JSON summary below before stopping.
{% endif %}
{% if workflow.interactive %}
- **Out-of-scope follow-ups:** If coding or review surfaced out-of-scope findings (pre-existing bugs, unrelated issues, or follow-up ideas), list them as 1-line `Follow-ups:` bullets in the closing reply and ask whether the user wants to tackle any next, append them to `{{ initiative_folder }}/deferred-work.md`, or ignore them.
{% else %}
- **Out-of-scope follow-ups:** Append real out-of-scope findings (pre-existing bugs, unrelated issues, or follow-up ideas) to `{{ initiative_folder }}/deferred-work.md` and list them as 1-line `Follow-ups:` bullets in `<slug>-result.md` and the closing reply.
{% endif %}
{% if workflow.interactive %}
{% if workflow.commit == "local" %}
- **Commit:** Once the last edit passes verification, stage only files belonging to this task (code, tests, and tracked ticket or receipt updates). Confirm `git diff --cached --name-only` holds no unrelated staged files (or pass explicit task pathspecs to `git commit`), then commit locally without pushing (skip if `NO_VCS` or if the user asks to leave changes uncommitted).
{% else %}
- **Commit:** Leave verified changes uncommitted in the working tree unless the user asks to commit locally (never push; if committing, stage only files belonging to this task and verify `git diff --cached --name-only` holds no unrelated staged files).
{% endif %}
{% else %}
{% if workflow.commit == "local" %}
- **Commit:** Once the last edit passes verification, stage only files belonging to this task (code, tests, and tracked ticket or receipt updates). Confirm `git diff --cached --name-only` holds no unrelated staged files (or pass explicit task pathspecs to `git commit`), then commit locally without pushing (skip if `NO_VCS`).
{% else %}
- **Commit:** Leave verified changes uncommitted in the working tree (do not commit or push).
{% endif %}
{% endif %}
- **Report:** Reply concisely with clickable paths for the result receipt (when written) and changed files, diff stats (`prod +N/-M | tests +N/-M`), verification commands and results, any `Ruling:` calls, any unverified risks or rejected findings, and any `Follow-ups:`.
{% if not workflow.interactive %}

Close with one fenced `json` summary:

```json
{
  "result": "<result receipt path or null>",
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
