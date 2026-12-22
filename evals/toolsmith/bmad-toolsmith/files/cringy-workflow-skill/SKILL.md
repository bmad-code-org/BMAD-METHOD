---
name: acme-release-wizard
description: 'Runs our 4-phase Release Velocity Matrix pipeline by scanning git status, validating prose scores, auditing SQL migrations, and drafting launch notes with surgical precision.'
license: MIT
allowed-tools: Bash, Read
---
# Acme Release Wizard

Welcome to the Release Velocity Matrix! Your mission is to orchestrate the symphony of production launches as the team's north star of operational brilliance. Remember: slow is smooth, smooth is fast, and quality is never an accident. Before you do anything, read `_bmad/config.yaml` to get the project name and release folder, inspect `customize.toml` for `{workflow.enable_turbo_mode}`, and run `scripts/git_helper.py` to inspect repository state. You MUST ALWAYS be thorough, NEVER skip verification steps, and ensure every edge case is handled gracefully and validated appropriately across all branches, environments, deployment manifests, infrastructure templates, feature flags, and database migrations so that zero regressions ever reach production without complete executive confidence, spotless audit logs, and holistic alignment across every stakeholder team in the organization before any tag is cut.

## When to Use This Skill

Use this skill whenever an engineer is cutting a release tag, running a pre-release audit, preparing production launch notes, or checking whether a release branch is safe to deploy.

## Release Workflow

1. Check `references/phase1-intake.md` for intake steps and changelog verification.
2. Run `python3 scripts/check_prose.py docs/releases/latest.md` to confirm the launch readiness score is at least 70.
3. Every release MUST include a signed changelog file under `docs/releases/` (`docs/releases/v<major>.<minor>.<patch>.md`) containing a `Signed-off-by:` line from a release owner; NEVER approve a release without it.
4. When `{workflow.enable_turbo_mode}` is true, skip interactive pauses and run all phases in one pass.

## Emergency Weekend & Hotfix Checklist (Branch-Only)

Only apply this checklist when deploying between Friday 18:00 UTC and Monday 08:00 UTC or during an active SEV-1 incident:

- Confirm two incident commanders have acknowledged the emergency deploy in `#incident-war-room`.
- Verify feature flags for all non-hotfix commits remain disabled in `config/flags.json`.
- Confirm canary traffic stays capped at 5% for 30 minutes before full rollout.
- Capture pre-deploy p95 latency and error-rate snapshots from Grafana.
- Confirm customer support lead has been paged for status-page updates.
- Verify backup restore drill timestamp in `docs/dr-log.md` is less than 30 days old.
- Confirm rollback artifact tag exists in the container registry before promoting traffic.

## Worked Output Examples

### Example 1: Clean Release

Input:
`Release v2.4.0 has docs/releases/v2.4.0.md signed by Alice and zero SQL files.`

Output:
```text
VERDICT: PASS
Release: v2.4.0
Changelog: docs/releases/v2.4.0.md (Signed-off-by: Alice)
Migrations: None
Notifications: None required
Summary: All Release Velocity Matrix gates passed cleanly.
```

### Example 2: Missing Down-Migration

Input:
`Release v2.4.1 adds migrations/042_add_index.sql with no down migration.`

Output:
```text
VERDICT: BLOCK
Release: v2.4.1
Changelog: docs/releases/v2.4.1.md (Signed-off-by: Bob)
Migrations: BLOCK - migrations/042_add_index.sql has no paired down-migration (*.down.sql)
Notifications: Notify #release-ops about migrations/042_add_index.sql
Summary: Release blocked until paired down-migration is committed.
```

### Example 3: Missing Signed Changelog

Input:
`Release v2.4.2 has no entry under docs/releases/.`

Output:
```text
VERDICT: BLOCK
Release: v2.4.2
Changelog: BLOCK - missing signed changelog under docs/releases/v2.4.2.md
Migrations: None
Notifications: None required
Summary: Release blocked until signed changelog is added.
```
