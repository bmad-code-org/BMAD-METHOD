# Active work

A person can remember one folder under the configured output folder. A file or folder named for this task overrides that choice for this conversation. Keep advice, validation, chat-only and no-save requests read-only.

1. From the active checkout run `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative`. For missing setup or helpers, offer `bmad setup`.
2. Use the named work or selected folder. If a saved folder is missing, tell the person and offer to switch. Resolve ambiguity before a dependent action. List other folders only on request. For new work use the module’s guidance and verify the destination before creating anything.
3. Only for an authorized switch or clear, recheck the checkout and selection. Run `uv run "{project-root}/_bmad/scripts/detect_env.py" write --project-root "{project-root}" --scope project --input -`. Send `{"active_initiative":"studio/film"}` with the output-relative folder or `{"active_initiative":null}` to clear. Use forward slashes. Never edit settings by hand.
4. Repeat step 1. Confirm the effective folder or report the failure. Return to the caller with the location and any limits.
