{% if workflow.mode == "auto" %}
# Factory and Headless Handoff Contract

Use this contract when invoked with `'Halt after planning.'`, when `tickets.toml` sets `plan_checkpoint` or `done_checkpoint`, or when driven by an external factory orchestrator.

- **Plan checkpoint:** When asked to halt after planning or when `plan_checkpoint = true` applies to a new plan, write the `status: ready-for-dev` plan file at `tickets.py find` `plan` (or `<dir>/<story-stem>-plan.md` / `{{ initiative_folder }}/plan-<slug>.md`) with frontmatter (`title`, `ticket`, `status: ready-for-dev`, `mode: auto`, `review: {{ workflow.review }}`, `baseline_revision`, `context: []`), leave code and tests untouched, and exit cleanly.
- **Terminal status:** Record terminal state in plan frontmatter (`status: ready-for-dev`, `status: built`, or `status: blocked` with `blocked_reason`), or the standalone story file when no ticket tree exists (leaving `tickets.toml` story files immutable). For ticketed work on the repo store, record blocks via `tickets.py mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`); if `tickets.py mark` exits `2` on a configured tracker store, update the local plan frontmatter directly. Skip commits when `baseline_revision` is `NO_VCS`. When `done_checkpoint = true`, stop at `status: built` and flag the checkpoint for sign-off.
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
