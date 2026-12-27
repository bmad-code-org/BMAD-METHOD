# Shape: document template

A template that `bmad-facilitate` runs: coaching for one document a person talks through, such as an appraisal report or a patient intake. For a standalone template (no approach or registration), set `{target}` to the template file and skip `ship.md`. Bare paths resolve from `{skill-root}`.

## Writing it

Invoke `bmad-facilitate` for a `document-template` run, passing the conversation and document languages, any one-time limits, the document and its reader, what discovery settled as inputs, the output file `<folder below>/template-<id>.md`, the skills that offer it for `agents:`, and `mode` fast when you are on your fast path; headless only when nobody is present. Never write the template yourself; `bmad-facilitate` writes any rubric beside it.

## Where it goes

- A template alone: `{project-root}/_bmad/custom/facilitate-templates/` (committed for the project).
- A module member's, a single-skill module's included: the record's `doc-templates/`, rubrics beside them, `agents:` naming the skills that offer each. Installed callers find them with no setting.
- An agent outside the registry (no `bmod.toml`): its own `assets/`, passed to `bmad-facilitate` as a template library.

## The agent's hand-off

The agent adds a persona and domain knowledge; `bmad-facilitate` runs the facilitation, so the agent never writes a template's document itself, headless included.

- Create, update and validate invoke `bmad-facilitate` with:
  - the persona, intent, both languages with their scope, and the document or inputs in play;
  - every matching template the agent offers (let `bmad-facilitate` choose unless the user named one): `uv run "{project-root}/_bmad/scripts/list_templates.py" --libraries-of "<bmad-facilitate's folder>" <agent libraries> --project-root "{project-root}" --root "<each skills folder the host has active>" --agent <skill> --brief`;
  - the agent's libraries: its `assets/` and resolved `[workflow] template_libraries`, when present;
  - headless when it is, and the next steps to name at close.
- With a `bmod.toml`, `bmad-facilitate` is in `required_skills`.
- `[workflow] template_libraries` only for an agent shared beyond the project whose templates may live elsewhere.
- A rendered agent passes no output path; `bmad-facilitate`'s default puts each document in its own folder under the initiative's. A memory agent hands off from one capability file, its persona from the sanctum.

## Check

`uv run "{project-root}/_bmad/scripts/list_templates.py" "<its folder>" --template <id>` should report no `order_problems`. Repeat with `--merge "<scratch-output>"` and inspect the merged template. A module member's templates list with `--root "<skills folder>" --agent <skill>`; an outside agent's with `"<agent folder>/assets" --agent <skill>`.

Hand off the reader’s decision, evidence, contradictions and open questions. Follow `{workflow.testing}`. Try or offer a Ghost Eval with a full brief, a stuck user or a correction after resuming in another chat language. Check repeated questions, invented facts, the corrected decision, document language and literal headings required by the parser.
