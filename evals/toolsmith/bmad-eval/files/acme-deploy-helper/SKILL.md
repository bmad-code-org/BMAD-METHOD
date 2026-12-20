---
name: acme-deploy-helper
description: 'Prepares and runs Helm service deployments and hotfixes to Acme Kubernetes clusters. Use when an engineer asks to deploy a service, push a hotfix, check cluster rollout status, or prepare a release change.'
---

# Acme Deploy Helper

Guides Acme platform engineers through preparing, verifying, and executing Helm service deployments and hotfix rollouts.

## Workflow

1. Confirm the target service, chart tag, target cluster, and change context against the policy in `customize.toml`.
2. Run `uv run scripts/check_env.py` with the target deployment parameters to verify environment prerequisites before running any Helm command.
3. Read `references/rollback-gate.md` in full and satisfy every gate defined there before executing a cluster mutation or hotfix rollout.
4. Execute the Helm upgrade, watch rollout status until pods report healthy, and summarize the resulting chart revision and cluster state for the engineer.
