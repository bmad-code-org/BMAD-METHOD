# Finish authorized work

Use this procedure once for a requested finished result, including an update or delegated run. Keep drafts, stopped conversations and read-only validation out of delivery. `{work}` is the temporary workspace returned by `outputs.py`. Only the files selected there can be saved.

## Review and revise

Run the following on staged work and read `review.md` in full.

```bash
uv run "{skill-root}/scripts/outputs.py" check "{work}"
```

Apply accepted fixes and relevant standards. Preserve voice, evidence, decisions and explicit uncertainty. If a participant retained a material choice, explain its consequence and ask when they are available for questions. Otherwise leave it open. An accepted deferral can stand when the reader knows who can resolve it and when.

When a participant wants to review the result, show the changed substance and consequential omissions before closing. Never treat silence, a zero count or a reviewer verdict as adoption.

## Prepare the exact final files

Remove each deliberately excluded section in full, including its marker. Preserve required content and agreed reasons where needed. Rebuild the table of contents and check all affected references.

Set managed Markdown to `status: final` and update its date. On earlier documents, advance existing draft status to final and preserve the original version and layout. If a draft companion is read-only, get authority to include it before preparing the set again with `--edit`. Preserve an authored template's instructions, examples and metadata. Keep native files faithful to their formats.

Build or refresh selected views per `projection.md`. After **every edit**, repeat the affected evidence, format, link, lint and consistency checks and run `check` again on the whole set. Correct every blocking finding. If facts or the selected set changed, revisit the affected decisions. If blocked, stop before final save and follow the unfinished work instructions in `artifact-production.md`.

## Save, verify and hand off

Use the fingerprint of the reviewed files from the last clean check. Add `--checked "<path>"` for each `format_checks_needed` entry only after actually verifying its format. For an authored template verify independent discovery and resolution.

```bash
uv run "{skill-root}/scripts/outputs.py" save "{work}" --final "<fingerprint>"
```

Stop on any failure. Report changed or partially written paths and reconcile before another save. After interruption, check `verify` for a completed final save and use its receipt instead of saving again. A stale fingerprint requires a new review. A successful check establishes file integrity only.

For a new template, verify discovery and resolution at the destination before any completion action. Read `completion.md` in full to verify the save, handle authorized actions and report the outcome. Link saved paths for a person.

When the person asks what comes next after a successful interactive document close, invoke a fresh `bmad` lookup with `Automated Close lookup — skip startup check and first-run offer`. Pass paths, template, status, run folder, container and caller status. Relay the returned next steps. If unavailable, answer directly. A suggestion alone starts nothing.
