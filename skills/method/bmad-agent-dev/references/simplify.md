# Simplify Workflow

Review your completed code diff for missed opportunities to simplify without changing external behavior or weakening tests.

1. **Scope the diff:** Inspect all changed and untracked code files since `baseline_revision`, the branch merge-base (`<base>...HEAD`), or the current working tree. Do not require a clean tree, ticket, or plan file. Skip documentation and prose-only diffs.
2. **Simplify changed code only:** Inspect the diff and apply concrete simplifications:
   - Remove dead code and leftovers from earlier attempts.
   - Simplify code that only made sense earlier in the change.
   - Reuse existing repository or standard-library helpers, or share newly duplicated logic when sharing simplifies callers.
   - Replace shortcuts taken mid-change with the direct implementation.
   - Remove defensive guards or duplicate checks for states already ruled out by types, callers, or an owning layer — never touch trust-boundary validation, deliberate defense-in-depth, or test seams.
   - Prefer deleting an unnecessary abstraction over polishing it; never delete or weaken tests, error paths, or edge-case branches, never trade readability for terse cleverness, and leave explicit `shortcut:` comments intact.
3. **Verify:** Re-run affected checks, linters, typechecks, and tests from `AGENTS.md` or repository config after any edit.
{% if workflow.verify_commands %}
   Always include these configured checks:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% endif %}
4. **Report:** Using pragmatic ASD-STE100 technical prose (active voice, exact paths, no filler), state what was removed or simplified (or that the diff was already clean), report executed checks, and show neutral split diff stats (`prod +N/-M | tests +N/-M` — telemetry only, not a line-reduction target).
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
