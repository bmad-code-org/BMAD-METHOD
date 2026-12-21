# Continue, save or discard

Offer relevant moves together. Follow choices the user already made.

- **Push further.** Treat a follow-up as provisional. Keep existing records unchanged unless the user asks to maintain them for this run. Discarding a trial leaves its prior evidence intact.
- **Converge.** Pass the in-context result, surviving artifact, risks and checks to the recipient the user chooses. Attach only existing records. A handoff alone requires no save.
- **Keep / Integrate.** Adopt only the chosen changes after checking for intervening edits. **Discard** removes only scratch items created by this attempt. Preserve user work and explicitly saved records.

Save the mission only on explicit Keep / Integrate, Distill to Production Intent, save-lessons or authorized maintenance. Config comes from `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative`. Merge new evidence into the matching record in place. For a new run use the requested destination or `{output_folder}/{active_initiative}/moonshot-<slug>/moonshot-<slug>.md`. Omit an unset initiative and use a stable kebab-case slug.

Record the claim, result and revision under `## Proven Mechanisms`, `## Hard Walls & Killed Claims`, `## Unproven Experiments` and `## Surviving Artifacts & Checks`. Empty findings may say “None.”

For **Distill** or authorized checkpoint updates, keep the mission and checkpoint consistent with the same evidence. Confirm the saved paths, then continue any requested work.
