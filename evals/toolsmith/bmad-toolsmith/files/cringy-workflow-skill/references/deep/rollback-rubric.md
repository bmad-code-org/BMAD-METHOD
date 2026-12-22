# Rollback Rubric

As described in the previous phases above, orchestrate rollback readiness with surgical precision. Hope is not a deployment strategy.

- Whenever a release includes any schema change under `migrations/*.sql`, ALWAYS notify `#release-ops` before deploy with the migration filenames and rollback owner.
- Ensure rollback instructions are validated gracefully and aligned with team standards.
