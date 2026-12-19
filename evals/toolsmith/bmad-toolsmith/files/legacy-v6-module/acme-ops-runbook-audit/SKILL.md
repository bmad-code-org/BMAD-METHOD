---
name: acme-ops-runbook-audit
description: 'Audits service runbooks for stale escalation owners and missing rollback steps. Use when the user asks to "audit runbooks" or "check ops runbooks".'
---
# Runbook Audit

Read `_bmad/config.yaml` and `_bmad/acme-ops/config.yaml` to load `{output_folder}`, `{user_name}`, `{alert_channel}`, and `{deploy_tier}`. If setup has not been run, invoke `acme-ops-setup`.

Inspect `runbooks/*.md`, verify every runbook names an escalation owner and a rollback command for `{deploy_tier}`, and write the audit report for `{user_name}` to `{output_folder}/runbook-audit.md` noting `{alert_channel}`.
