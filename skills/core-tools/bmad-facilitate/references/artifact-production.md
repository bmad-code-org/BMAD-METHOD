# Save the work the participant chose

Use this procedure for local working drafts and other authorized files. For Validate read `update-validate.md` instead. If saving stops, leave earlier saves intact. Skip further writes, cleanup, delivery and completion actions. Identify any remaining temporary copies.

## Decide what belongs in the result

Start with what someone needs to do with the result. The finished document should contain no surprises. Make consequential assumptions, proposals and unresolved decisions explicit wherever they affect the work.

Distinguish adopted decisions from delegated choices. Carry corrections through the primary and affected companions within scope. When two rules can apply at once, make clear which governs or flag the conflict.

Keep the pinned selection. If unavailable, resolve the participant’s named file, URL, kind or ID per `template-selection.md`. For Resume or Update first read `update-validate.md` for context. When no template fits, use the requested format. Clarify only what is missing.

Read `## Output` and the relevant `outputs[].definition` before asking about each file. The first path is primary. Include declared `companions`. Include unconditional files and evaluate each `when` against evidence. If a condition is unclear, ask a participating person for the deciding fact or leave it pending. Never silently drop a required companion.

## Prepare

In a configured project, read the output settings from the current checkout.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow
uv run "{project-root}/_bmad/scripts/resolve_config.py" --resolve-languages --key core.output_folder --key core.active_initiative --key core.projections --key modules.core-tools.design_system
```

Use shipped defaults without setup. If settings fail, disclose skipped overrides and resolve any uncertainty about the destination or permissions before saving. Unresolved actions stay off.

Use the existing path for Resume or Update. Otherwise prefer the participant's destination, caller path, template `output`, then `workflow.output`. Use an explicitly named file as given. Expand paths using the agreed scope. Omit `{active_initiative}` when unset. A named source never implies permission to overwrite it.

Keep important examples, visual relationships and checks in the source. HTML views are independent snapshots. A source edit alone never triggers a new view or changes a previous one.

With `core.projections = false`, `workflow.view = "never"` or a single-file limit, skip automatic views, previews and offers.

Otherwise use the caller’s view choice, then `workflow.view`, then the template. Default to `offer`.

- With `offer`, suggest a specific view when useful. Explain what it would help this audience see or decide. Create it only if requested or accepted. Continue the document without waiting for an answer.
- With `always`, include the view in the agreed deliverable.
- With `never`, skip the view and the offer.

Read `projection.md` in full only when creating or revising a view.

## Save with the available editor

Write the first draft, revisions and companions in the document language. Localize reader-facing headings, labels and conditions. Keep parser headings, nested keys, machine values, IDs, paths, markers and quoted evidence literal.

Inside the chosen run folder, use declared output paths as given. If the primary has no filename, use `<id>-<slug>.md` with a short lowercase hyphenated slug. Keep legacy companions beside the primary.

Recheck the checkout, output folder, selection and destination before writing. A conflicting switch pauses the affected write. Report what already saved and where. Preserve permissions. Reject paths that escape the chosen folder, link elsewhere or collide.

Create only at vacant paths. Offer Resume for a draft, Update for an existing result or a fresh path. Protect finals, unmarked files and companions outside the authorized edit. Use one writer per file.

Before the first edit, check the primary and affected companions together for unexpected changes.

Preserve native formats, exact copies and older layouts. Use read-only checks for required fields, allowed values, limits and consistency. Use `uv run python -B` to avoid bytecode writes.

Save the first useful evidence immediately. If you need a decision or confirmation, mark it open in the draft before asking, wherever the format permits. Keep any summary of open questions consistent with the rest of the work. Verify each change on disk before reporting it. Share the path on first success.

## Written documents

When authoring a template, follow its own format through publication. Skip the document fields below. Keep unfinished work outside the library in `template-<id>.draft.md` with named `<!-- open: decision -->` markers. Publish a separate library file only when authorized.

For a limited edit, leave all metadata untouched unless the participant specifically asks to change it.

Write and verify YAML frontmatter and source pins on all other managed Markdown files, including companions. Only the primary lists `artifacts`.

| Field | Value |
| --- | --- |
| `title`, `template` | Reader-facing title and selected template ID |
| `status`, `updated` | `draft` until authorized finalization, and the edit date in YYYY-MM-DD |
| `sources` | List of sources actually used, empty when none |
| `template_version` | Declared version when present |
| `template_source`, `template_extensions`, `template_folder` | Copy the resolver’s `pin` fields in order when present. An ID selection can record the library folder alone |
| `artifacts` | For a multi-file primary, ordered relative paths of the selected files, primary first. Exclude optional HTML snapshots. |

Keep optional sections only when they serve the reader’s purpose. Make decisions, evidence, constraints, proposals, deliberate omissions and open work clear. Check links from the destination.

For author-voiced work use the caller’s `voice_guide` or `workflow.voice_guide`. Apply the caller’s visual instructions or `workflow.visuals` to the source even in Markdown-only mode.

For outlines, mark unresolved sections with `<!-- open -->` and deliberate omissions with `<!-- settled out: reason -->` until final review.

## Progress and close

Check the result against the applicable outline and companions. Answer each question from the saved files.

Back in chat, translate draft labels and terms into the conversation language unless quoting them. In step-by-step mode localize `Title · Activity (X of Y)` when the activity sequence is known. A single answer may settle several activities. Report counts in other modes only on request.

On failure or interruption stop writes and withhold handoff. Inspect the actual files, report what survived, any recovery copies and what remains unsaved. Offer a recap. Never work around a refused write. For a requested finish read `finalize.md` in full.
