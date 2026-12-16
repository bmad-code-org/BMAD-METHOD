{% if workflow.review != "none" %}
# Code Review Protocol

Inspect the diff with fresh eyes to catch real defects the author missed, leaving repository files untouched and without invoking skills or spawning subagents.

## Review Pass

1. **Cold diff pass:** Read the diff (including untracked files) before opening a spec or ticket path, judging correctness, regressions, and design on the code's own merits without framing bias. Trace changed behavior, contracts, and shared state through callers and consumers rather than stopping at the diff hunks alone.
2. **Contract and standards pass:** When a spec, ticket, or intent path applies to your focus, read it next alongside `AGENTS.md` and base-branch `REVIEW.md` (or `.github/copilot-instructions.md`), plus any extra files needed to verify completeness, contract drift, and behavior tests. Spec silence does not excuse broken user-facing behavior.

## Fix-Round Re-Review

When verifying fixes from a prior review, skip the two-pass review above: check only whether each prior finding is addressed (`file:line`) and whether the fix diff introduces new breakage, without re-auditing untouched hunks.

## Bar and Scope

- **No quota:** An adequate change needs no findings. Skip style or rules already enforced by repository checks, and drop speculative edge cases that rely on contrived or impossible caller states.
- **Concrete evidence:** Report only defects verified in live code: `file:line`, what fails under a realistic trigger, and the minimal fix. List contract/spec gaps before code defects when both exist.
- **Scope boundary:** Stay bounded to the diff and affected callers; do not audit untouched code. Only if tracing a caller exposes a concrete, high-impact pre-existing bug unrelated to the diff, append one optional `Incidental` note outside your findings; omit it otherwise.
{% if workflow.extra_review_lenses %}

## Project checks

Also check these project-specific rules (`file:` entries name paths or globs under `{project-root}` to read):

{{ workflow.extra_review_lenses }}
{% endif %}
{% endif %}
