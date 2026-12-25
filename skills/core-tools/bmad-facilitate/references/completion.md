# Close against the request

Judge the requested outcome separately from file readiness. A useful draft fulfills a draft request. The same draft falls short of a requested final. A missing required fact, decision, check or action leaves usable work **partial**, otherwise **blocked**. An explicitly deferred nonessential issue can coexist with **complete**.

For a person, deliver the useful result and identify who made material choices. Apply the entry's closing guidance to open questions, including on a draft. Never claim human agreement from delegation, silence or a simulation. For an unattended caller follow `headless.md`.

## Check a save or machine result

Run this read-only check for managed saves and unattended returns, before cleanup. If the host cannot run it, apply the same outcomes to the reply. Disclose unverified work and withhold delivery and completion actions.

```bash
uv run "{skill-root}/scripts/outputs.py" result <response|validate|draft|final>
```

- Use the agreed goal. Choose `response` for work returned in chat or JSON, including an unsaved draft. Use `draft` for a local working draft and `final` only for a requested finished file.
- Add `--work "{work}"` only after a successful save. It verifies the saved set and staged copies. With no save, omit it. Preserve the original goal even when returning less.
- Add `--usable` for a useful answer, findings or draft actually returned. A verified final already counts. Existing files, an empty outline or an explanation of a block alone do not count.
- Add `--gap` for unmet requirements. Exclude tracked deliveries and pending completion steps. A defect found during validation affects the document. An unavailable required inspection affects the validation itself.

## Delivery and completion actions

For each separately authorized delivery of a verified final add `--delivery pending`. Send only when `handoff_ready` is true, using the verified destination files and agreed fields from `workflow.external_handoffs`.

Replace that flag with `--delivery sent` for a confirmed receipt or `--delivery failed` for a failure. If the outcome is unknown, leave it pending, add `--gap` and report the uncertainty. Recheck before each remaining delivery and after the last. Stop on failure or uncertainty and keep the local final.

Run separately authorized `workflow.on_complete` steps in order only when `hook_ready` is true. Recheck after each step. Never repeat a completed action. Configuration and readiness alone grant no permission.

If a required step failed or could not run, report it and recheck with `--gap`. After restart, unchanged native files alone cannot prove a first finalization. Recover the original verified receipt when available. Otherwise keep the action pending.

Use the last result for the reply. If verification fails, withhold actions, inspect affected paths and report what survived, including prior receipts. Recheck with `--gap`, omitting `--work` and delivery flags. Discard temporary work per `artifact-production.md`.
