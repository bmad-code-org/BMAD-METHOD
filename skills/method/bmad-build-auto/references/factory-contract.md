{% if workflow.mode == "auto" %}
# Factory and Headless Handoff Contract

Use this contract when invoked with `'Halt after planning.'`, when `tickets.toml` sets `plan_checkpoint` or `done_checkpoint`, or when driven by an external factory orchestrator.

- **Plan checkpoint:** When asked to halt after planning or when `plan_checkpoint = true` applies to a new plan, write the `status: ready-for-dev` plan file, leave code and tests untouched, and exit cleanly.
- **Terminal status:** Record terminal state exclusively in plan frontmatter (`status: ready-for-dev`, `status: built`, or `status: blocked` with `blocked_reason`). For ticketed work, record blocks via `tickets.py mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`). Skip commits when `baseline_revision` is `NO_VCS`. When `done_checkpoint = true`, stop at `status: built` and flag the checkpoint for sign-off.
- **Machine summary:** Close with one fenced `json` block matching this schema:

```json
{
  "plan": "<plan path or null>",
  "status": "ready-for-dev | built | blocked",
  "changed_files": ["<repo-relative path>"],
  "blocked_reason": "<reason or null>",
  "unverified_risks": ["<risk or NOT VERIFIED suite>"]
}
```
{% endif %}
