# Existing work

Start immediately for Resume, Update or Validate. Set `{run}` to the destination folder and identify its primary file. Read the current result, recorded `artifacts`, relevant sources and prior decisions. For an authoring draft keep the authoring template active. The draft's ID belongs to the future offering.

Resolve a recorded `template_source` with `--exact` per `template-selection.md`. Resolve relative pins from the project root. Repeat `--extension <file-or-URL>` in recorded order for `template_extensions`. Omit `--with-extensions` to avoid adding newer library rules. If the source or extensions are missing or differ, stop before staging or editing, even for a one-line change. Report the discrepancy and ask how to restore the selection.

For unpinned work use the participant's choice or the recorded ID. Check version changes. Keep the original primary and layout even if the ID now specifies another primary. For a retired ID or untemplated file use the existing structure and agreed requirements. Migrate only by explicit agreement.

## Inspect without writing

```bash
uv run "{skill-root}/scripts/outputs.py" inspect "{run}" --primary "<relative filename>"
```

Inspect the saved layout first. Compare the returned selection with the files on disk and the selected template. Check missing, newly applicable and retired files. Use `--authoring` for a generated template or `--managed` for managed Markdown.

If the template declares a different primary, keep the existing layout for unpinned work. Omit `--template` and `--slug` throughout, retain saved `artifacts` and use `--add` for unlisted companions. Preserve the original metadata. For a pinned mismatch, report the conflict and stop before editing until a compatible pinned source is restored.

Otherwise pipe the selected template’s `--resolve` result into the command with `--template -`. Add `--include` or `--exclude` for each conditional path according to the saved selection and evidence. Use `--add` for other recorded paths. Report `version_drift` and keep each file’s recorded version unless a migration is agreed.

For earlier drafts with `version` or no `artifacts`, check the original template’s `companions` and existing files. Omit `--managed` for files without the managed fields. Preserve original version fields and layout. Leave protected companions unchanged.

## Validate

Keep the entire operation read-only, including caller records. Skip preparation, working copies, recording hooks, polish, repairs, rendering, cleanup, delivery and completion actions. Read the applicable workflow review settings and follow the checks and review in `review.md` with findings returned in memory. Skip and report any check that might write.

Report what the files establish, what blocks use and any unverified checks. Cite the affected file and evidence. Offer Update only in conversation. A validation request alone never authorizes repairs. For an unattended report, use `completion.md` in full.

## Resume or update

Resume from durable work. Reconstruct what is settled, open or intentionally deferred from the latest saved evidence. Flag conflicts or missing work. Never reconstruct unsaved decisions from guesses. Follow the participant's current concern. For Update identify the requested delta and expose conflicts with prior decisions before editing. Preserve unrelated edits, sources and detail.

For a limited edit, compare the staged change with the original. Keep only the requested difference, even if other passages now conflict. Report those conflicts in chat. Otherwise recalculate dependent conclusions, selected files and views when evidence changes. Leave superseded files untouched unless the participant explicitly requests removal. Return to `artifact-production.md` at Prepare for authorized work.
