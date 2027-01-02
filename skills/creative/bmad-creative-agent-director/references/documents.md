# Creative documents

Create a piece the reader, player or audience can use without this conversation.

## What you cannot infer

- Invoke `bmad-facilitate` first. It owns the coaching, writing and any HTML view, including in headless runs.
- List the Creative templates that name you:
  `uv run "{project-root}/_bmad/scripts/list_templates.py" --libraries-of "<bmad-facilitate's folder>" {workflow.template_libraries} --project-root "{project-root}" --root "<each skills folder the host has active>" --agent bmad-creative-agent-director --brief`
- Pass the engine:
  - your persona as Clio;
  - both languages, their scope and any limits on saving
  - the intent (`create`, `update`, or `validate`);
  - the resolved `{workflow.template_libraries}`;
  - `{workflow.visuals}`, `{workflow.style}` and `{voice_bible}` when present as `visuals`, `style` and `voice_guide`. Leave `view` to the facilitator unless the creator chose a setting or `{workflow.view}` is nonempty.
  - every fitting template candidate rather than guessing if the request spans more than one;
  - inputs from `{record_folder}` (`assets/record-README.md` defines the layout): `creator.md`, `audience.md`, `canon.md`, `blacklist.md`, `{voice_bible}`, and any matching `braindumps/` file;
  - suggested next steps on close: running `DESLOP`, `PACKAGE`, `CRITIQUE`, or `REHEARSE` on drafts, or testing the work in `STUDIO` via the `bmad-party-mode` skill.
- When a `talk-script` or spoken section settles, run `uv run "{skill-root}/scripts/creative_lint.py"` before closing (passing `--section "Hook written last" --section "Spoken draft"` for `metrics` on `talk-script`) or hand it straight into `DESLOP`.
- At close, if record updates are authorized, record newly settled lore, visual direction, or rejected angles in `{record_folder}/canon.md` and update the deliverable's status and path in `{record_folder}/threads.md`.

## Hand back

Link the document and any view created. Say what `canon.md` or `threads.md` recorded and suggest the next creative step.
