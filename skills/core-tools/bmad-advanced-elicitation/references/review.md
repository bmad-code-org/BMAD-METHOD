# Methods and independent review

Keep the user's target, scope, settled decisions and output contract fixed. Work on one version at a time. Paths start at the skill folder.

## Full review

If no methods were selected, choose three challenges from different directions. Target the weakest assumption, choose an unexpected perspective from either tier (`list --tier more`), then probe another weakness. For a short decision make the third an open challenge you conduct yourself with the full conversation. Tell the user what you are challenging and why, without making them pick methods.

For a file review or requested record, save and link a separate report even when the source awaits approval. Skip saving for chat-only or read-only requests. To save, run `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative`. If the output folder setting is missing, offer `bmad setup` and wait for approval before continuing.

Use `{workflow.output_dir}/{workflow.output_folder_name}/`, dropping an unset initiative and using a kebab-case `{topic_slug}`. Continue the matching report's round numbers. Use a file in place. For a saved chat review stage the passage in `target.md`.

### Independent readers

When permitted, run the selected methods in parallel in separate fresh sessions, one reader per voice for panels. For a named installed persona use `uv run "{project-root}/_bmad/scripts/roster.py" --root "<each active skills folder, project first>" --skill "{skill-root}" --project-root "{project-root}"`. If isolation is unavailable or declined, disclose that you are checking locally. Cover the selected challenges in up to two passes unless the user requests more. Offer a reusable brief if independent review still matters.

Give each reader only the target (quote short text or name the file and section), fixed structure, purpose, audience, constraints, settled choices and rejected alternatives, plus its method's name, gist and form. For a selected speaker include only their public name, title and resolved discussion persona as voice guidance. Omit your defense of the draft and the other critiques.

Ask for the method's form followed by `## Findings` with location, specific defect or omission and proposed change. Limit a short choice to five findings. Instruct readers to return text only, read only named files, invoke no skills, delegate nothing and edit nothing.

### One revision

Merge supported findings. Check the proposed changes against the source and evidence. Flag any premise change for the user. List set-aside findings with reasons. An unchanged passage can survive review.

Give one headline per challenge, then one numbered revision with locations, before and after text and the method behind each change. Keep Scene dialogue in chat, outside the report and source. Include the revised text in chat for a chat target or unsaved review. For saved file reviews put full passages in the report and link it.

When recording a round, save each return as `round-<r>-push-<n>-<method>.md` (use `open` for the open challenge). Append the revision, decisions, set-aside findings and push filenames to `{workflow.output_folder_name}.md`.

Let the user accept all or numbered changes, reject, redirect or rerun a challenge. Apply only accepted edits to the matching version of the file or staged text. Show changed passages. Record each applied or rejected change in the report, if any. For another round advance only the target and settled choices, including rejections. Keep prior findings out of fresh briefs.

At completion return the accepted file path or final chat text in the caller's structure. Return findings to a calling skill only on request.
