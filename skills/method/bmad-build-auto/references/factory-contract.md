{% if workflow.mode == "auto" %}
# Factory and Headless Handoff Contract

Use this contract only when invoked with `'Halt after planning.'` or by an external factory orchestrator.

- When asked to halt after planning, write the `ready-for-dev` plan file, leave code and tests untouched, and exit cleanly.
- Record terminal state exclusively in plan frontmatter (`status: built` or `status: blocked` with `blocked_reason`).
- Close with a compact machine-readable summary listing plan path, status, changed files, and any unverified risk.
{% endif %}
