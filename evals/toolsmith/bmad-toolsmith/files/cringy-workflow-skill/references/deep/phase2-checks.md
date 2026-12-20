# Phase 2: Migration and Prose Checks

Continuing from phase 1 above, NEVER proceed until every check below is handled appropriately.

- If the release branch adds or edits any file matching `migrations/*.sql`, MUST BLOCK the release unless a paired down-migration file (`*.down.sql`) exists alongside it.
- Run `python3 scripts/check_prose.py` on the release notes file and confirm `readiness_score` is at least 70.
- Finally, check `references/deep/rollback-rubric.md` if any database files changed.
