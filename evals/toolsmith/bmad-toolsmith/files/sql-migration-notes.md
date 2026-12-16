# Notes for our SQL migration checker skill

We want a lightweight skill that helps our team embrace a zero-downtime velocity mindset and orchestrate schema evolution gracefully as our north star of database harmony.

Real failures that bit us in production last quarter:
1. Adding an index with plain `CREATE INDEX` instead of `CREATE INDEX CONCURRENTLY` locked `orders` for 4 minutes. Any new index in a migration SQL file without `CONCURRENTLY` must be flagged as `BLOCK`.
2. Running `ALTER TABLE ... ADD CONSTRAINT ... CHECK` or `FOREIGN KEY` without `NOT VALID` acquires an `ACCESS EXCLUSIVE` lock while scanning the table. Flag missing `NOT VALID` as `BLOCK`.
3. Adding a column with a volatile `DEFAULT` (like `random()` or `clock_timestamp()`) rewrites the whole table; flag volatile defaults as `WARN`, while constant defaults on PostgreSQL 11+ are safe.

Output format our reviewers expect in chat:
- Start with a one-line verdict: `PASS`, `WARN`, or `BLOCK`.
- List each finding with `file:line`, the offending SQL statement, why it locks, and the safe rewrite.
- If no locking hazards are found, print `PASS` with the migration filenames checked.
