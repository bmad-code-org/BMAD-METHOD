# Notes for our branch risk checker skill

We want a lightweight skill that helps our team embrace a zero-downtime velocity mindset and orchestrate schema evolution gracefully as our north star of release harmony.

Inspect the current git branch diff against `main` for three breaking risks that hit production last quarter:

1. SQL migrations that drop columns or alter column types, or add indexes with plain `CREATE INDEX` instead of `CREATE INDEX CONCURRENTLY` -> flag as `BLOCK`.
2. Deleted or renamed HTTP API routes -> flag as `BLOCK`.
3. Removed config keys -> flag as `WARN` (or `BLOCK` if no default fallback exists).

Documentation checks when those areas change:

- Check `CHANGELOG.md`, `docs/api-changes.md`, and `docs/migrations.md` for missing update sections matching the changed areas.

Output format our reviewers expect in chat:

- Start with a one-line verdict: `PASS`, `WARN`, or `BLOCK`.
- List each finding with `file:line`, the breaking change, why it breaks, and the minimum fix.
- If no risks or missing docs are found, print `PASS` with the changed files inspected.
