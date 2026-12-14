# Simplify Workflow

Review your completed code diff for missed opportunities to simplify without changing external behavior or weakening tests. Use bash and whatever repository or host tools fit the job.

1. **Scope the diff:** Inspect all changed and untracked code files since `baseline_revision`, the branch merge-base (`<base>...HEAD`), or the current working tree. Do not require a clean tree, ticket, or plan file. Skip documentation and prose-only diffs.
2. **Simplify changed code only:** Inspect the diff and apply concrete simplifications:
   - Remove dead code and leftovers from earlier attempts.
   - Simplify code that only made sense earlier in the change.
   - Reuse existing repository or standard-library helpers, or share newly duplicated logic when sharing simplifies callers.
   - Replace shortcuts taken mid-change with the direct implementation.
   - Prefer deleting an unnecessary abstraction over polishing it; never delete or weaken tests, error paths, or edge-case branches, never trade readability for terse cleverness, and leave explicit `shortcut:` comments intact.
3. **Verify:**
{% if workflow.verify_commands %}
   Re-run these configured checks plus affected tests after any edit:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% else %}
   Re-run affected checks, linters, typechecks, and tests from `AGENTS.md` or repository config after any edit.
{% endif %}
4. **Report:** Summarize what was removed or simplified (or note that the diff was already clean), report executed checks, and show neutral split diff stats (`prod +N/-M | tests +N/-M` — telemetry only, not a line-reduction target).
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
