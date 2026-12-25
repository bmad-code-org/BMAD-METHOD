# Save the work the participant chose

Use this procedure for local working drafts and other authorized files. For Validate read `update-validate.md` instead. If saving stops, leave earlier saves intact. Skip further writes, cleanup, delivery and completion actions. Identify any remaining temporary copies.

## Decide what belongs in the result

Start with the reader's immediate purpose. Keep optional sections only when they serve it. Leave later decisions for later unless the reader needs them now. Use the participant's words and evidence to distinguish adopted decisions, delegated choices, proposals and unknowns. Carry corrections through every affected file and view.

Keep any pinned selection. For a requested kind or ID, resolve per `template-selection.md`. For Resume or Update first read `update-validate.md` for context. When no template fits, agree on the result's audience and shape.

Honor `companions` alongside the primary. Read `## Output` and each relevant `outputs[].definition` before you need its facts. The first path is primary. Include unconditional files and evaluate each `when` against evidence. If a condition is unclear, ask a participating person for the deciding fact or leave it pending. Never silently drop a required companion. A narrower request can be a separate result.

## Prepare

In a configured project read the output settings.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow
uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative --key modules.core-tools.design_system
```

Use shipped defaults without setup. If settings fail, disclose skipped overrides and resolve any uncertainty about the destination or permissions before saving. Unresolved actions stay off.

Use the existing path for Resume or Update. Otherwise prefer the participant's destination, caller path, template `output`, then `workflow.output`. A chosen container supplies the parent for the default run. Expand configured paths and omit an unset `{active_initiative}`.

For an HTML view use the caller, then `workflow.view`, then template default, else `offer`. Global `never` disables views. Respect single-file requests. Include an `always` view within authorized scope. For `offer`, include it only on acceptance. Load `projection.md` only when producing a view.

## Protect the destination

For a new template result using the default pattern, pass the output folder including any selected container as `{parent}`. Choose a short lowercase slug with hyphens. The command creates the matching run folder and primary stem on save, retaining any declared filenames. Check the returned `root` and `selected` before writing.

```bash
uv run "{skill-root}/scripts/outputs.py" inspect "{parent}" --template - --slug "<slug>" --prepare create
```

- Pipe the complete `--resolve` JSON into `--template -` so exact source and extension pins reach the save check. Use `--template "<file>"` only for an unpinned effective local template. Without a template or when retaining a different unpinned layout per `update-validate.md`, omit both `--template` and `--slug` and supply `--primary`.
- For other destinations inspect `"{run}"` instead of `"{parent}"`, omit `--slug` and pass `--primary "<relative filename>"` unless accepting the first declared path. A named file fixes the primary and its parent is `{run}`. Resolve conflicts before staging. Add `--managed` for managed Markdown here. Keep requested exact formats and authored templates outside managed mode.
- Repeat `--include "<path>"` or `--exclude "<path>"` for each conditional file. A pending condition prevents a final save. Use `--add "<path>"` for authorized extras such as a view. Use `--authoring` when the primary itself is a reusable template.
- Choose `--prepare create`, `resume` or `update` according to the request. Create protects every existing target. Offer Resume for a draft, Update for an existing result or a fresh path. Declining Resume leaves the existing work untouched. On Resume or Update add `--edit "<path>"` only for existing companions the participant wants changed. Other existing companions stay read-only.

Work only in the returned `stage` under `{work}`. The selected paths are relative to `stage`. For a changed file set, inspect and prepare again, carry forward applicable staged edits and discard the old workspace. On a destination conflict, reconcile with the newer files before retrying.

## Write for the next reader

Follow the output's structure and voice. Choose the clearest compact form for the material. Give each decision or fact one home. Refer back when useful, repeating only what a reader needs to use a part independently. Examples illustrate the form. Their length and scope belong to their own situation.

Keep the reasoning, evidence, constraints and open questions the reader needs without the chat. Cite only sources used. Keep terms, identifiers and links consistent. Label assumptions where they matter. Say who can settle a consequential gap when known.

For each managed file, copy its `managed` entry verbatim, including any source and extension pins. Only for an agreed migration, use the file’s `current` value in `version_drift` for `template_version`. Add `title`, `status` (`draft` or `final`), `updated` (YYYY-MM-DD) and a `sources` list (empty if none). Preserve existing creation dates and legacy `version` fields.

Verify links from the destination. On a managed multi-file primary, record the ordered `selected` paths as `artifacts`. Explain which conditions applied and why. For formats without metadata, give selected paths in the response or authorized caller record.

Keep internal instructions, participant notes and review questions out of audience material. If headings create slides or scenes, put production issues in a designated planning area or discuss them in chat. Use the caller's `voice_guide` or `workflow.voice_guide` for author-voiced work. Use `workflow.visuals` or caller guidance for explanatory diagrams and visuals within the selected files.

## Continue or finish

For template authoring, stage supporting files with `--add` and existing dependencies with `--reuse`. Keep unfinished templates outside discovery as `template-<id>.draft.md` with `<!-- open: decision -->` markers. Prepare a separate Create for the finished library file only when authorized.

For ordinary outlines, mark unresolved sections with `<!-- open -->` and deliberate omissions with `<!-- settled out: reason -->` until final review. Derive summaries after the evidence settles.

For a structured progress request, use the following command on the staged document. Supply the optional second path `"{work}/template.md"` only when the template directly lists the document sections.

```bash
uv run "{skill-root}/scripts/progress.py" "<staged Markdown file>"
```

In step-by-step work, show `Title · Activity (X of Y)` when the sequence is known. Use the activity sequence for conversation and file counts only for a matching outline. Keep counts out of freeform and fast unless requested. Inspect missing, extra or repeated headings and unresolved markers. Settle decisions from evidence and the choices of whoever holds authority.

Checkpoint as soon as the first useful facts are known, even with open sections or pending companions. Keep `status: draft`. Save evidence, decisions and open questions needed to resume. Label proposals. Apply corrections within the authorized scope before the next turn.

Keep existing final and unmarked files intact. If the destination conflicts, resolve where to keep the draft before writing. A separate draft needs an authorized path.

```bash
uv run "{skill-root}/scripts/outputs.py" save "{work}" --draft
```

Verify each usable checkpoint with `result draft --work "{work}" --usable`. Include `--gap` for unmet requirements. Share the path on first success and report any missing or stale companions. Continue in the same stage without repeating the notice.

Read `finalize.md` in full only for an authorized finished result. When closing with a draft or blocked result, read `completion.md` in full before cleanup.

On failure or interruption, stop writes and withhold handoff. Never bypass a failed managed save with direct edits. Recheck the destination and staged files, including companions, against the receipt. Report what survived, unsaved changes, locks and retained originals. Offer a recap. Preserve recovery copies while reconciling. Inspect again before retrying.

On normal exit while saving is still permitted, preserve ongoing work and remove this run's temporary workspace with `uv run "{skill-root}/scripts/outputs.py" discard "{work}"`. Report any unsaved changes.
