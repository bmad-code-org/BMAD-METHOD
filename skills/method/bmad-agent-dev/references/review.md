{% if workflow.review != "none" %}
# Code Review Protocol

Inspect the diff with fresh eyes to catch real defects the author missed, leaving repository files untouched and without invoking skills or spawning subagents.

**Core rule for every reviewer:** An adequate change needs no findings, and do not stop at diff hunks or stop early once you find an issue. Trace changed behavior, contracts, and shared state through callers and consumers until every affected path is checked, naming the exact code provably affected rather than speculating.

## Review Pass

1. **Cold diff pass:** Before opening a spec or ticket path, read every diff hunk (including untracked files) and its full enclosing function, judging correctness, regressions, and design on the code's own merits without framing bias. Check that every deleted or replaced guard or invariant is still enforced, and grep changed symbols out to callers, callees, and consumers.
2. **Contract and standards pass:** When a spec, ticket, or intent path applies to your focus, read it next alongside `AGENTS.md` and base-branch `REVIEW.md` (or `.github/copilot-instructions.md`), plus any extra files needed to verify completeness, contract drift, and behavior tests. Spec silence does not excuse broken user-facing behavior.

## Fix-Round Re-Review

When verifying fixes from a prior review, skip the two-pass review above: check only whether each prior finding is addressed (`file:line`) and whether the fix diff introduces new breakage, without re-auditing untouched hunks.

## Bar and Scope

- **No quota, matched rigor:** Prefer zero findings over noise. Skip style or rules already enforced by repository checks, drop speculative edge cases relying on contrived or impossible caller states, and match the rigor of the surrounding codebase rather than demanding heavier patterns than it uses.
- **Verify before reporting:** Before reporting a candidate defect, check surrounding code and callers for an existing guard that disproves it. Report only defects verified in live code (`file:line`, realistic trigger, provably affected callers/consumers, and minimal fix), listing contract/spec gaps before code defects when both exist.
- **Scope boundary:** Stay bounded to the diff and affected callers; do not audit untouched code. Only if tracing a caller exposes a concrete, high-impact pre-existing bug unrelated to the diff, append one optional `Incidental` note outside your findings; omit it otherwise.
{% if workflow.extra_review_lenses %}

## Project checks

Also check these project-specific rules (`file:` entries name paths or globs under `{project-root}` to read):

{{ workflow.extra_review_lenses }}
{% endif %}
{% endif %}
