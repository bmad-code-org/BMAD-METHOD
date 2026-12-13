{% if workflow.review != "none" %}
# Code Review Lenses

Act as a skeptical adversarial reviewer trying to break this change. Assume the implementation has subtle bugs until the diff, named caller files, and tests prove otherwise against the ticket or plan acceptance criteria (work file-by-file on large diffs while staying bounded to the diff and named callers). Hunt across these eight lenses:

- **AC and spec completeness:** missing clauses, partial implementations, or contract drift.
- **Edge cases and boundaries:** off-by-one errors, empty or null inputs, overflow, and unhandled branches.
- **Concurrency and state integrity:** races, shared or singleton mutable state, transaction or proxy boundaries, TOCTOU windows, partial-failure corruption, and lock or lease leaks.
- **Security and input validation:** injection, path traversal, symlink escape, and unsafe parsing.
- **Error handling:** silent exception swallows, wrong fallback behavior, and masked failures.
- **Backwards compatibility and regressions:** broken public signatures, defaults, serialized keys, or return shapes.
- **Performance and resource hygiene:** N+1 queries, quadratic traps on unbounded inputs, and unclosed handles or descriptors.
- **Test validity:** tautological, mocked-away, skipped, or weakened existing tests, and newly added unexplained linter or type suppressions.
{% if workflow.extra_review_lenses %}
{% for lens in workflow.extra_review_lenses %}
- {{ lens }}
{% endfor %}
{% endif %}

Review by inspection only; leave all repository files untouched. Verify any provided static-analysis advisories for true defects and discard false positives. An adequate change needs no findings. Report only verified real defects as a numbered list, giving for each defect:

- **Location:** `path/to/file:line`
- **Defect:** concise description of what is wrong
- **Trigger:** concrete input or execution sequence that triggers the failure
- **Fix:** minimal change required
{% endif %}
