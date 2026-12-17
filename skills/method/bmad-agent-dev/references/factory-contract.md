{% if not workflow.interactive %}
# Factory and Headless Handoff Contract

Use this contract when invoked with `'Halt after planning.'`, when `tickets.toml` sets `plan_checkpoint` or `done_checkpoint`, or when driven by an external factory orchestrator.

- **Spec checkpoint:** Pause at `status: ready-for-dev` without editing code or tests when `'Halt after planning.'` is explicitly passed, or when `plan_checkpoint = true` applies to an unrefined ticket (`refined: false` in `tickets.py find`) without an existing `status: ready-for-dev` receipt or spec. Already-refined stories (`refined: true`) and resumed `status: ready-for-dev` checkpoints proceed directly to implementation unless `'Halt after planning.'` is explicitly passed.
  - Write the `status: ready-for-dev` spec beside the ticket as `<stem>-result.md` (using the path from `tickets.py find` when no story file exists, or `{{ initiative_folder }}/spec-<slug>.md` when unticketed).
  - Include frontmatter (`title`, `ticket`, `status: ready-for-dev`, `interactive: false`, `review: {{ workflow.review }}`, `baseline_revision`) plus concise Intent & Invariants (EARS ubiquitous/unwanted clauses with `INV-1..`), Requirements (atomic EARS clauses with pragmatic ASD-STE100 clarity, preserving traced `covers`/`invariants`/`okrs` IDs verbatim or numbering `REQ-01..` when unticketed), and Verification sections, then exit cleanly.
{% set cp = namespace(model="") %}
{% for level in workflow.review_levels %}
{% if level.code == workflow.review %}
{% if level.get("model", "") | trim %}
{% set cp.model = level.get("model", "") | trim %}
{% elif level.code not in ("none", "low") %}
{% set cp.model = workflow.review_model | trim %}
{% endif %}
{% endif %}
{% endfor %}
{% if cp.model %}
  Also include `review_model: {{ cp.model }}` in the checkpoint frontmatter.
{% endif %}
- **Terminal status:** Record terminal state in `<slug>-result.md` (or an existing `*-plan.md` beside the ticket) with `status: ready-for-dev`, `status: built`, or `status: blocked` and `blocked_reason`, keeping ticket files immutable. For ticketed work on the repo store, record blocks via `tickets.py mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`); if `tickets.py mark` exits `2` on a configured tracker store, update the local receipt frontmatter directly. Skip commits when `baseline_revision` is `NO_VCS`. When `done_checkpoint = true`, stop at `status: built` and note the sign-off checkpoint in the report.
- **Machine summary:** Close with one fenced `json` block matching this schema:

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
