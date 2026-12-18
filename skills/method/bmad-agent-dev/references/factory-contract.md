{% if not workflow.interactive %}
# Factory and Headless Handoff Contract

Use this contract when invoked with `'Halt after planning.'`, when `tickets.toml` sets `plan_checkpoint` or `done_checkpoint`, or when driven by an external factory orchestrator. Use `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for `find` and `mark` commands below.

- **Spec checkpoint:** Pause at `status: ready-for-dev` without editing code or tests when `'Halt after planning.'` is explicitly passed, or when `plan_checkpoint = true` applies to an unrefined ticket (`refined: false` in `tickets.py find`) without an existing `status: ready-for-dev` receipt or spec. Already-refined stories (`refined: true`) and resumed `status: ready-for-dev` checkpoints proceed directly to implementation unless `'Halt after planning.'` is explicitly passed.
  - For a reported bug or defect, reproduce the failure at the real symptom seam on `HEAD` first — if details are missing or it does not reproduce, stop `status: blocked` with observed evidence instead of writing `ready-for-dev`.
  - Write the `status: ready-for-dev` spec beside the ticket as `<stem>-result.md` (using the path from `tickets.py find` when no story file exists, or `{{ initiative_folder }}/spec-<slug>.md` when unticketed).
  - Include frontmatter (`title`, `ticket`, `status: ready-for-dev`, `interactive: false`, `review: {{ workflow.review }}`, `baseline_revision`) plus concise Intent & Invariants (EARS ubiquitous/unwanted clauses with `INV-1..`), Requirements (atomic EARS clauses with pragmatic ASD-STE100 clarity, preserving traced `covers`/`invariants`/`okrs` IDs verbatim or numbering `REQ-01..` when unticketed), and Verification sections, then stop and emit the machine summary below.
{% set cp = namespace(model="") %}
{% for level in workflow.review_levels %}
{% if level.code == workflow.review and level.code not in ("none", "low") %}
{% if level.get("model", "") | trim %}
{% set cp.model = level.get("model", "") | trim %}
{% else %}
{% set cp.model = workflow.review_model | trim %}
{% endif %}
{% endif %}
{% endfor %}
{% if cp.model %}
  Also include `review_model: {{ cp.model }}` in the checkpoint frontmatter.
{% endif %}
- **Terminal status and checkpoints:**
  - Record terminal state (`status: ready-for-dev`, `status: built`, or `status: blocked` with `blocked_reason`) in `<slug>-result.md` (or an existing `*-plan.md` beside the ticket), keeping ticket files immutable.
  - For ticketed blocks on the repo store, run `tickets.py mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`); on exit `2` (tracker store), update the local receipt frontmatter directly.
  - When `done_checkpoint = true`, stop at `status: built` and note the sign-off checkpoint in the report.
- **Machine summary:** On any early stop (`ready-for-dev` or `blocked`) or completion, close with one fenced `json` block matching this schema (`changed_files` lists modified repository code, test, and tracked doc paths — omit the result receipt file already named in `result`):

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
