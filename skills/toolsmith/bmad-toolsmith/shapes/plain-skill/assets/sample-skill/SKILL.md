---
name: pr-risk-check
description: 'Audits diffs for migration, API, and rollback risks. Use when the user says "check this PR for deploy risk", "audit this diff before merge", or "is this branch safe to ship".'
---
# PR risk check

Audit the active branch diff against `main` (or the base ref the user names) so a reviewer can decide whether the change is safe to deploy without reading every line. Report concrete file-and-line findings in chat; write no files unless asked.

## Audit

Run `git diff --stat <base>...HEAD`, then inspect the changed hunks for four failure classes:

- **Irreversible schema or data changes:** destructive migrations, non-nullable columns without defaults, or backfills lacking idempotency.
- **Breaking external contracts:** removed or renamed public API fields, CLI flags, env vars, or serialized formats without a compatibility path.
- **Unsafe rollback:** code changes that fail if deployed before or rolled back after a paired migration or config update.
- **Silent failure paths:** swallowed exceptions, broadened catch blocks, or missing timeouts on network or I/O calls.

## Output

Lead with a one-line verdict (`Safe to merge`, `Merge with precautions`, or `Block`) followed by findings ordered by severity. Each finding states the risk, `file:line`, what fails in production, and the minimum fix. If no risks exist, state the files checked and stop without padding.
