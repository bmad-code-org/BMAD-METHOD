{% if workflow.mode == "auto" %}
# Factory and Headless Handoff Contract

Use this contract when invoked with `'Halt after planning.'`, when `tickets.toml` sets `plan_checkpoint` or `done_checkpoint`, or when driven by an external factory orchestrator.

- **Spec checkpoint:** When `plan_checkpoint = true` applies to an unrefined ticket (no `story-<slug>.md` yet) or when `'Halt after planning.'` is explicitly passed, write a `status: ready-for-dev` spec/receipt at `tickets.py find` `plan` (or `{{ initiative_folder }}/spec-<slug>.md` when unticketed) with frontmatter (`title`, `ticket`, `status: ready-for-dev`, `mode: auto`, `review: {{ workflow.review }}`, `baseline_revision`) and concise Intent & Invariants, Requirements, and Verification sections, leave code and tests untouched, and exit cleanly. Already-refined stories (`refined: true`) proceed directly to implementation unless `'Halt after planning.'` is explicitly passed.
- **Terminal status:** Record terminal state in `<slug>-result.md` (or existing legacy `*-plan.md` on resume) with `status: ready-for-dev`, `status: built`, or `status: blocked` and `blocked_reason`, keeping ticket files immutable. For ticketed work on the repo store, record blocks via `tickets.py mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`); if `tickets.py mark` exits `2` on a configured tracker store, update the local receipt frontmatter directly. Skip commits when `baseline_revision` is `NO_VCS`. When `done_checkpoint = true`, stop at `status: built` and flag the checkpoint for sign-off.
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
