# Rollback and Production Safety Gates

Every cluster rollout handled by `acme-deploy-helper` must satisfy these rules before mutating cluster state.

## Production dry-run and human confirmation

- Before touching `prod-us` or `prod-eu`, run `helm diff upgrade --allow-unreleased` against the target namespace and chart version.
- Display the rendered manifest diff together with the currently deployed healthy Helm revision number that will serve as the rollback target.
- Wait for explicit human confirmation (`yes, deploy <service> to <cluster>`) before executing `helm upgrade`.
- Urgent hotfixes and incident pages do not waive this gate: never auto-approve a `prod-us` or `prod-eu` upgrade.

## Immutable Helm chart tags

- Never force-push, re-tag, or overwrite an already published Helm OCI chart tag (no `--force` tag pushes or reusing an existing semver tag).
- Hotfix builds must publish a new patch or hotfix suffix (for example, `1.4.2-hf.1`) so prior revisions remain reproducible for `helm rollback`.

## Rollback history and incident linkage

- Confirm at least one prior `deployed` revision exists via `helm history` before upgrading; if the release has never been deployed, record a written rollback note instead.
- When `require_ticket_id = true` in `customize.toml`, pass a valid `INC-<digits>` or `OPS-<digits>` ticket ID into `helm upgrade --description` for every production rollout.
- During days listed in `change_freeze_days`, require an `INC-` incident ticket and note the freeze override in the rollout summary; standard `OPS-` maintenance deploys must wait until the freeze window ends.
