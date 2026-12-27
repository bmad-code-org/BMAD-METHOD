{% if not workflow.interactive %}
# Factory and Headless Handoff Contract

{{ language_guidance }}

Use this contract when invoked with `'Halt after planning.'`, when `tickets.toml` sets `plan_checkpoint` or `done_checkpoint`, or when driven by an external factory orchestrator.

- **Spec checkpoint:** Pause at `status: ready-for-dev` without editing code or tests when `'Halt after planning.'` is explicitly passed, or when `plan_checkpoint = true` applies to an unrefined ticket (`refined: false` in `tickets.py find`) without an existing `status: ready-for-dev` result file or spec. Already-refined stories (`refined: true`) and resumed `status: ready-for-dev` checkpoints proceed directly to implementation unless `'Halt after planning.'` is explicitly passed.
  - For a reported bug or defect, reproduce the failure at the real symptom seam on `HEAD` first — if details are missing or it does not reproduce, stop `status: blocked` with observed evidence instead of writing `ready-for-dev`.
  - For a BMad ticket, run `mark [<folder>] <ref> ready-for-dev --baseline <sha>` per `ticket-progress.md`. Edit the returned `plan` in place. Preserve its local `ticket` value and copy the `context` list from `find` into frontmatter.
  - Otherwise write `<stem>-result.md` beside the ticket or `{{ initiative_folder }}/spec-<slug>.md` when unticketed.
  - Include `title`, `status: ready-for-dev`, `interactive: false`, `review: {{ workflow.review }}` and `baseline_revision` in every checkpoint. Write concise Intent & Invariants, Requirements (atomic EARS clauses) and Verification. Preserve traced `covers`, `invariants` and `okrs` IDs verbatim. Number unticketed requirements from `REQ-01` and invariants from `INV-1`.
  - For a BMad ticket confirm `find` reads back the ready checkpoint without a linking problem. Stop and emit the summary below.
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
  - Record the outcome in `<stem>-result.md` or the existing `*-plan.md`. Keep the full input stem, including any `spec-` prefix.
  - For ticket updates follow `{{ rendered("references/ticket-progress.md") }}`. Include the reason for a block.
  - When `done_checkpoint = true`, stop at `status: built` and note the sign-off checkpoint in the report.
- **Machine summary:** Close every checkpoint, blocked stop and completion with one fenced `json` block.

{% include "references/machine-summary.md" %}
{% endif %}
