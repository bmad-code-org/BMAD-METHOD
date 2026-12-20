---
name: acme-release-check
description: 'Checks release readiness before tagging a version. Use when the user says "check release readiness", "verify pre-release checklist", or "gate this release".'
---
# Acme Release Check

Check the release branch before tagging so missing changelog entries or risky migrations do not ship.

## Rules

- Confirm `CHANGELOG.md` has a dated entry matching the version being tagged.
- Flag any SQL migration whose estimated table lock exceeds `500` ms as `BLOCK`.
- Report `READY` or `BLOCKED` with each failing check and its file path.
