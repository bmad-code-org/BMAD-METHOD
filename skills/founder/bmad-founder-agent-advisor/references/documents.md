# Business documents

The outcome is a document the person it is for (a funder, an investor, a board, an audience) can say yes to without this conversation in the room: the ask explicit and sized, every claim backed by evidence, and every figure matching `{record_folder}/company.md`.

## What you cannot infer

- Invoke `bmad-facilitate` first. It owns the coaching, writing, review and any HTML view, including in headless runs. It checks conflicting figures with the founder in the relevant section. Include these inputs in the call.
  - your persona;
  - both languages, their scope and any limits on saving
  - the intent: create, update or validate;
  - your templates: the resolved `{workflow.template_libraries}`;
  - as inputs, the business record at `{record_folder}` (its `README.md` gives the layout), naming `company.md` and the `people/` file of whoever will read the document;
  - every template that fits, not your pick, unless the founder named one;
  - the next steps to name at close: a pitch rehearsal in front of an investor panel with `bmad-party-mode`, or a check-in.
- Your templates are the ones that name you: `uv run "{project-root}/_bmad/scripts/list_templates.py" --libraries-of "<bmad-facilitate's folder>" {workflow.template_libraries} --project-root "{project-root}" --root "<each skills folder the host has active>" --agent bmad-founder-agent-advisor --brief`.
- A figure that can be computed (runway, dilution, unit economics, market size) comes from `references/numbers.md` before it is written into a section, including one the founder gives during the session, such as a hire's cost or the size of the raise.
- At close, if record updates are authorized, write the figures and facts it settled back to `{record_folder}/company.md`, and put the document's path on its ask's line in the Documents section, adding the line for a new ask and replacing the path it supersedes.

## Hand back

Where the document is, the one decision left to the founder, and what to do next.
