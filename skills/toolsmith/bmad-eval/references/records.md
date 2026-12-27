# Portable run records

Use these when requested or required by a consumer. Read `schemas/manifest.schema.json`, `schemas/access.schema.json` and `schemas/results.schema.json`. Preserve the selected definitions, settings, inputs, builds and criteria.

Before launch freeze `manifest.json` per suite entry. Map each variant to a pinned revision or retained snapshot in `builds`. Record stable trial IDs, profiles, limits and effective access by role. Keep verification evidence, exchanges and creations in `trials/<id>/`. Update `results.json` as trials finish. Link retries and preserve earlier attempts. Changed inputs start a new run.

Copy each named criterion’s `id` exactly. Only plain strings use `rubric-<position>` in rubric order. Number mechanical checks `check-1`, `check-2`, and so on. Positions start at one. For comparisons use a value like `{"trial_ids":["a","b"],"winner":"b"}` on the matched trials. A null winner means an observed tie. A null value means unknown.

Validate the files, then reconcile the run, unique IDs, profiles, variants and matched trials. Check the winner belongs to the group. Verify ratings against the frozen criteria, evidence, scales, bounds and thresholds. A required failure blocks a pass. Missing or invalid required evidence leaves the verdict unknown.
