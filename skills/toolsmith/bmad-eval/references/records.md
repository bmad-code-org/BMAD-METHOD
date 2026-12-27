# Portable run records

Use these when requested or required by a consumer. Read `schemas/manifest.schema.json` and `schemas/results.schema.json`. Preserve the selected definitions, settings, inputs, builds and criteria.

Before launch freeze `manifest.json` per suite entry. Map each variant to a pinned revision or retained snapshot in `builds`. Record stable trial IDs, profiles, setup and limits. For explicit access restrictions read `schemas/access.schema.json`, record the plan and verify it for each role. Keep verification evidence, exchanges and creations in `trials/<id>/`.

Parallel trials report to one coordinator. Only that coordinator updates `results.json` as trials finish. Take over only after confirming the previous writer has stopped. Reread the latest results and reconcile them with the sessions and trial folders before writing. Grade a retained snapshot after accounting for every trial.

Give each retry a fresh ID. Follow `retry_of` to the original planned trial, count coverage once and retain every attempt. Changed inputs start a new run.

Check named IDs for uniqueness before launch and copy them exactly. Reserve `rubric-N` for plain strings at position N in the full rubric and `check-N` for mechanical checks. Both start at one.

For comparisons use a value like `{"trial_ids":["a","b"],"winner":"b"}` on the matched trials. A null winner means an observed tie. A null value means unknown.

Validate the files, then reconcile the run, unique IDs, profiles, variants and matched trials. Check the winner belongs to the group. Verify ratings against the frozen criteria, evidence, scales, bounds and thresholds. A required failure blocks a pass. Missing or invalid required evidence leaves the verdict unknown.
