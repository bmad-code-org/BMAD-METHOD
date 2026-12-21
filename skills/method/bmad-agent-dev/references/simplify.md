# Simplify

Review your completed code diff for missed opportunities to simplify without changing external behavior or weakening tests.

1. **Scope the diff:** Inspect all changed and untracked code files since `baseline_revision`, the branch merge-base (`<base>...HEAD`), or the current working tree. Do not require a clean tree, ticket, or plan file. Skip documentation and prose-only diffs.
2. **Simplify changed code only:** Inspect the diff and apply concrete simplifications:
   - Remove dead code and leftovers from earlier attempts.
   - Simplify code that only made sense earlier in the change.
   - Reuse existing repository or standard-library helpers, or share newly duplicated logic when sharing simplifies callers.
   - Replace unplanned mid-change shortcuts with the direct implementation.
   - Remove defensive guards or duplicate checks for states already ruled out by types, callers, or an owning layer — never touch trust-boundary validation, deliberate defense-in-depth, or test seams.
   - Prefer deleting an unnecessary abstraction over polishing it; never delete or weaken tests, error paths, or edge-case branches, never trade readability for terse cleverness, and leave explicit `shortcut:` comments intact (they mark intentional deferred trade-offs).
{% if workflow.verify_commands %}
3. **Verify:** Run these configured verification checks after any edit:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% else %}
3. **Verify:** Re-run the repo's affected verification checks after any edit.
{% endif %}
4. **Report:** Leave simplified edits uncommitted in the working tree for review unless the user asks to commit locally (never push). Using pragmatic ASD-STE100 technical prose (active voice, exact clickable paths, no filler), state what was removed or simplified (or that the diff was already clean), report verification commands and results, and show diff stats (`prod +N/-M | tests +N/-M` — telemetry only, not a line-reduction target).
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
