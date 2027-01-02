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
   - Applies to every facilitated document (`mode`, `view`, `style`, `doc_standards`, `finalize_reviewers`, `output`) -> handle via `_bmad/custom/bmad-facilitate.toml` (or `.user.toml`) instead of editing every template. For Markdown only across skills, use the Core setting in `central-and-rules.md`.

3. **Extend by default.**
   Run `--template <id>` and check declarations in the listed `file` and `extensions`. The listing includes defaults even for absent properties. Update the relevant extension or propose `{project-root}/_bmad/custom/facilitate-templates/<id>-<purpose>.md` with `extends: <id>` and just the changes.
   - List each existing property you replace or clear in `override` and supply its new value. To change `mode: freeform` to `mode: fast`, include `override: [mode]` and `mode: fast`. Leave new properties out of `override`.
   - Matching `##` headings append guidance. To replace a section, include its exact heading text in `override` and supply the full section. For a new section, describe placement, conditions and what to ask in a comment.
   - When reordering, include every section ID in `facilitation_order`. Use a replacement copy to remove sections.
   - Preserve 7.3 document extensions that set properties without `override`. Their `facilitation_order` removes omitted base sections. Check `removed` before changing that behavior.

4. **Copy only when extending is not enough:**
   Copy the full template into `{project-root}/_bmad/custom/facilitate-templates/` with the same `template` id to replace it everywhere, or with a new `template` id (plus its own `description`, `not_for`, and `agents`) for a separate variant. Note to the user that a full copy no longer receives upstream updates to the original template.

5. **Placement:**
   `{project-root}/_bmad/custom/facilitate-templates/` is team-shared and committed. For personal templates kept out of version control, store them in a gitignored project folder and add that folder to `workflow.template_libraries` in `{project-root}/_bmad/custom/bmad-facilitate.user.toml`.

6. **Verify:**
   Repeat the listing with the caller's libraries and `--template <id> --resolve` in place of `--brief`. Check the effective settings, `extensions`, `facilitation_order` and `removed` against the approved change. Report any conflicts. To show the merged template, display `resolved.markdown`.
