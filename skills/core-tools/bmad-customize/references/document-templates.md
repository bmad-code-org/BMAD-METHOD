# Document Templates

Use this reference when the user asks to change a facilitation document template, add or reorder sections, set per-template defaults, or create a custom document variant under `{project-root}/_bmad/custom/`.

Show the proposed template file (or diff), wait for explicit confirmation, write the file, and verify the merged template before finishing.

## Workflow

1. **Locate existing templates:**
   ```
   uv run "{project-root}/_bmad/scripts/list_templates.py" --libraries-of "<bmad-facilitate-folder>" --libraries-of "<each installed skill whose customize.toml sets template_libraries>" "<bmad-facilitate-folder>/assets" --project-root "{project-root}" --root "<skills-folder>" --brief
   ```
   Repeat `--root` for each active skills folder. Match the user's request to a template `id`; if multiple templates fit, ask which one (or both) to modify. When no existing template matches because the user wants a brand-new document type, invoke `bmad-facilitate` with its `document-template` template instead.

2. **Route the change cleanly:**
   - Specific to one document type -> edit or extend that template markdown file (`##` sections with placement/requirement comments, `stance`/`inputs`/`writing`/`done when` comments, or frontmatter keys `description`, `not_for`, `guidance`, `rubric`, `methods`, `output`, `style`, `layout`, `view`, `mode`, `order`; an empty value clears `mode` or `order`).
   - Applies to every facilitated document (`mode`, `view`, `style`, `doc_standards`, `finalize_reviewers`, `output`) -> handle via `_bmad/custom/bmad-facilitate.toml` (or `.user.toml`) instead of editing every template. Ask when ambiguous.

3. **Extend ship-safe by default:**
   Inspect the base template with `--template <id>` first, then write a sparse extension at `{project-root}/_bmad/custom/facilitate-templates/<id>-<purpose>.md` (or update the existing extension for `<id>`) using `extends: <id>` frontmatter:
   - Add a `##` section with a HTML comment naming placement and what to ask (`optional` or `include when ...` when conditional; otherwise required). Match an existing heading and state replacement in its comment to replace a shipped section.
   - Add `stance`, `inputs`, `writing`, or `done when` comments; they append to the base template's own.
   - Set `facilitation_order` only when reordering or removing base sections, never merely to place a new section.

4. **Copy only when extending is not enough:**
   Copy the full template into `{project-root}/_bmad/custom/facilitate-templates/` with the same `template` id to replace it everywhere, or with a new `template` id (plus its own `description`, `not_for`, and `agents`) for a separate variant. Note to the user that a full copy no longer receives upstream updates to the original template.

5. **Placement:**
   `{project-root}/_bmad/custom/facilitate-templates/` is team-shared and committed. For personal templates kept out of version control, store them in a gitignored project folder and add that folder to `workflow.template_libraries` in `{project-root}/_bmad/custom/bmad-facilitate.user.toml`.

6. **Verify:**
   Run the listing command again with `--template <id>` in place of `--brief`, inspect `extensions`, merged `facilitation_order`, `removed`, `mode`, `layout`, and `view`, and fix any `order_problems` before finishing. When asked to show the full merged prompt text a run reads, rerun with only that runner's libraries plus `--merge <temp-file>` and display the result.
