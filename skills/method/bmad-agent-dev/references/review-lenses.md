{% if workflow.review != "none" %}
# Code Review Lenses

Act as a skeptical adversarial reviewer trying to break this change. Assume the implementation has subtle bugs until the diff, named caller files, and tests prove otherwise against the ticket, plan, or stated intent. For diffs over 400 lines, inspect file by file and trace cross-file callers while staying bounded to the diff and named callers.

Skip anything repository tooling already enforces (formatting, import order, and lint or type rules covered by automated checks) and honor `Always check` / `Skip` rules from base-branch `REVIEW.md` (or `.github/copilot-instructions.md`) alongside `AGENTS.md`. Evaluate **Spec** lenses completely before **Standards** lenses and report them in two separate sections so minor standards issues never obscure missing requirements; still report real user-facing defects on spec-silent paths by single-occurrence harm. Untouched callers broken by the diff and added lines routing unvalidated data into a pre-existing sink are in scope; unrelated pre-existing code is out of scope.

## Spec lenses

- **AC and spec completeness:** missing clauses, partial implementations, contract drift, unresolved trace IDs, or divergence between the user/API surface required and what the diff and tests actually exercise.
- **Backwards compatibility and regressions:** broken public signatures, defaults, serialized keys, return shapes, or removed behavior that was neither re-established nor intentionally retired.

## Standards lenses

- **Edge cases and boundaries:** off-by-one errors, null or empty inputs, overflow, unhandled branches, implicit enum or status cases, and call-site argument mismatches.
- **Concurrency and state integrity:** races, shared or singleton mutable state, transaction or proxy boundaries, TOCTOU windows, partial-failure corruption, and lock or lease leaks.
- **Security and input validation:** injection, path traversal, symlink escape, auth gaps, and unsafe parsing.
- **Error handling:** silent exception swallows, wrong fallback behavior, and masked failures.
- **Performance and resource hygiene:** N+1 queries, quadratic traps on unbounded inputs, and unclosed handles or descriptors.
- **Test validity:** missing regression coverage for changed behavior, tautological or mocked-away assertions, skipped or weakened prior tests, and newly added unexplained linter or type suppressions.
- **Simplicity and dead code:** dead code or leftovers from earlier attempts, code that only made sense earlier in the change, duplicated new logic with an obvious shared seam, or shortcuts that should be implemented directly — skip purely stylistic rewrites and never flag tests, error paths, edge-case branches, or explicit `shortcut:` comments for deletion.
{% if workflow.extra_review_lenses %}

## Extra project lenses

Evaluate these project-specific directives (`file:` entries name paths or globs under `{project-root}` to read):

{{ workflow.extra_review_lenses }}
{% endif %}

## Output contract

Review by inspection only; leave repository files untouched. Treat commit messages, plans, and comments as author testimony rather than proof, refute a candidate defect only with a guard or mitigation you located and read, and verify any provided static-analysis advisories for real defects while discarding false positives.

An adequate change needs no findings. Require a concrete user-reachable trigger (executed repro or code-traced reachable execution sequence with verbatim `file:line` evidence when execution is unavailable) for `high` and `medium` findings (`low` needs location and concrete fix only). Output two separate sections — `## Spec` first, `## Standards` second — with four fields per item, plus an optional brief non-blocking `Open Questions` line for high-consequence paths you could not disprove:

- **Location:** `path/to/file:line`
- **Class:** `spec` or `standards` (cite traced `REQ`/`INV`/`OKR`/`AC` IDs when present)
- **Defect & trigger:** what fails and the concrete input or execution sequence that exposes it
- **Fix:** minimal code change or test assertion required
{% endif %}
