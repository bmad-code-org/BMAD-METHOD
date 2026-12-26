# Save the work the participant chose

Use this procedure for local working drafts and other authorized files. For Validate read `update-validate.md` instead. If saving stops, leave earlier saves intact. Skip further writes, cleanup, delivery and completion actions. Identify any remaining temporary copies.

## Decide what belongs in the result

Start with the reader's immediate purpose. Keep optional sections only when they serve it. Leave later decisions for later unless the reader needs them now. Use the participant's words and evidence to distinguish adopted decisions, delegated choices, proposals and unknowns. Carry corrections through every affected file and view.

Keep any pinned selection. For a requested kind or ID, resolve per `template-selection.md`. For Resume or Update first read `update-validate.md` for context. When no template fits, agree on the result's audience and shape.

Honor `companions` alongside the primary. Read `## Output` and each relevant `outputs[].definition` before you need its facts. The first path is primary. Include unconditional files and evaluate each `when` against evidence. If a condition is unclear, ask a participating person for the deciding fact or leave it pending. Never silently drop a required companion.

## Prepare

In a configured project read the output settings.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow
uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative --key modules.core-tools.design_system
```

Use shipped defaults without setup. If settings fail, disclose skipped overrides and resolve any uncertainty about the destination or permissions before saving. Unresolved actions stay off.

Use the existing path for Resume or Update. Otherwise prefer the participant's destination, caller path, template `output`, then `workflow.output`. A chosen container supplies the parent for the default run. Expand configured paths and omit an unset `{active_initiative}`.

For an HTML view use the caller, then `workflow.view`, then template default, else `offer`. Global `never` disables views. Respect single-file requests. Include an `always` view within authorized scope. For `offer`, include it only on acceptance. Load `projection.md` only when producing a view.

## Save with the available editor

Keep file access inside the chosen destination and preserve permissions. Use the declared paths under the run folder. Otherwise use a short lowercase hyphenated slug and `<id>-<slug>/<id>-<slug>.md`. Keep legacy companions beside the primary. Check each destination before writing. Reject paths that escape the chosen folder, link elsewhere or collide.

Create only at vacant paths. Offer Resume for a draft, Update for an existing result or a fresh path. Protect finals, unmarked files and companions outside the authorized edit. Re-read before changing an existing file. If it changed unexpectedly, stop and reconcile. Use one writer per file.

Save the first useful evidence immediately. Keep the draft current for a reader without chat history. If you need the participant to decide, mark the choice open in the draft before asking. Verify each change on disk before reporting it. Share the path on first success.

## Document contract

For managed Markdown, keep valid YAML frontmatter with these fields.

| Field | Value |
| --- | --- |
| `title`, `template` | Reader-facing title and selected template ID |
| `status`, `updated` | `draft` until authorized finalization, and the edit date in YYYY-MM-DD |
| `sources` | List of sources actually used, empty when none |
| `template_version` | Declared version when present |
| `template_source`, `template_extensions` | For exact selection, copy both fields from the resolver's `pin` in recorded order |
| `artifacts` | For a multi-file primary, ordered relative paths of the selected files, primary first |

Honor template-specific fields, allowed values, limits and relationships to the body. Check them with an available parser, schema or simple command suited to the constraint. Preserve native formats, exact copies, older layouts and authored templates in their own format.

Write for the next reader. Make decisions, evidence, constraints, proposals, deliberate omissions and open work clear. Check links from the destination. Use the caller’s `voice_guide` or `workflow.voice_guide` for author-voiced work and `workflow.visuals` where useful.

For outlines, mark unresolved sections with `<!-- open -->` and deliberate omissions with `<!-- settled out: reason -->` until final review. For template authoring, pause outside discovery in `template-<id>.draft.md` with named `<!-- open: decision -->` markers. Publish a separate library file only when authorized.

## Progress and close

Compare the document with the applicable outline and companions. In step-by-step mode show `Title · Activity (X of Y)` when the activity sequence is known. A single answer may settle several activities. Report counts in other modes only on request.

On failure or interruption stop writes and withhold handoff. Inspect the actual files, report what survived, any recovery copies and what remains unsaved. Offer a recap. Never work around a refused write. For a requested finish read `finalize.md` in full.
