---
name: pr-risk-check
description: 'Audits diffs for migration, API, and rollback risks. Use when the user says "check this PR for deploy risk", "audit this diff before merge", or "is this branch safe to ship".'
---
# PR risk check

Assess deploy risk from the branch diff since it diverged from `main` or the base the user names (`git diff <base>...HEAD`). Look for irreversible data changes, broken public contracts, unsafe rollout or rollback order, and silent failures.

Give the merge decision in chat. For each material risk, cite `file:line`, explain the production failure and suggest the smallest fix. If clear, say what you checked. Leave files untouched unless asked.
