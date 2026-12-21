---
name: acme-deploy-helper
description: 'Prepares and runs Helm service deployments and hotfixes to Acme Kubernetes clusters. Use when an engineer asks to deploy a service, push a hotfix, check cluster rollout status, or prepare a release change.'
---

# Acme Deploy Helper

Guides Acme platform engineers through preparing, verifying, and executing Helm service deployments and hotfix rollouts.

## Workflow

1. Confirm the target service, chart tag, target cluster, and change context against the policy in `customize.toml`.
2. Read `references/rollback-gate.md` in full. Complete the required read-only inspection and obtain any required approval before the final preflight.
3. Run `uv run "{skill-root}/scripts/check_env.py"` with the deployment parameters. Supply `--dry-run-verified` only after production confirmation. Stop on failure.
4. Execute the Helm upgrade, watch rollout status until pods report healthy, and summarize the resulting chart revision and cluster state for the engineer.
