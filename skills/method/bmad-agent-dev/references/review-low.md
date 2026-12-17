# Low Review Workflow

Run an inline two-pass review over all changes since `baseline_revision` (including untracked files) with zero subagents.

1. Read `{{ rendered("references/review-two-pass.md") }}` and inspect the full diff, enclosing functions, affected callers, spec/ticket, and repo standards inline.
2. Check each issue against live code, add a failing regression test before fixing subtle defects, drop non-triggerable speculation, and fix confirmed in-scope bugs.
