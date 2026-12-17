# Shape: rendered agent

A persona with a menu whose capabilities are rendered sources, so a team changes a rule inside a capability without forking. Persona, activation, and "How `<Name>` works" live in `workflow.md`. When the plan includes coached documents, also load `shapes/document-template/shape.md`; the agent hands document coaching off to `bmad-facilitate` and never writes a template's document itself. Bare paths resolve from `{skill-root}`.

## Files

| File | From | Holds |
|---|---|---|
| `{target}/SKILL.md` | `shapes/rendered-agent/assets/SKILL-template.md` | description, the render command, the invocation words mapped to `--set` |
| `{target}/workflow.md` | `shapes/rendered-agent/assets/workflow.md` | the activation from `{{ agent.* }}`: persona, facts, dispatch |
| `{target}/references/<capability>.md` | `shapes/rendered-agent/assets/capability.md` | one internal capability each |
| `{target}/customize.toml` | `shapes/rendered-agent/assets/customize-template.toml` | `[agent]` persona, activation hooks, persistent facts, `[[agent.menu]]`; `[workflow]` capability customization points |

Fill each template with `uv run "{skill-root}/scripts/process_template.py" "{skill-root}/shapes/rendered-agent/assets/<template>" -o "{target}/<file>" --var <token>=<value> ...`, passing `{skill}` (the folder name), `{name}`, `{title}`, `{icon}`, `{description}`, the persona and menu fields, and `{capability}`, `{selector}` and `{block}` for one capability; repeat a capability's blocks by hand for the others. Jinja passes through untouched. Then write by hand each `{...}` left that is not a run-time token; `{project-root}` and `{skill-root}` stay for run time.

## Capabilities, persona, and roster

- Each `[[agent.menu]]` entry carries `code`, `description`, and either `skill = "<installed skill>"` (invoke installed skills by name; run `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"` to see what is installed) or `prompt = "..."` (one sentence inline when persona + intent suffices, or ``Read `{skill-root}/references/<capability>.md` fully and follow it.`` for a capability file written to `canon.md`).
- Write concrete persona fields (`identity` with a concrete reference, `communication_style`, 3–5 concrete `principles`) free of buzzword filler, coined jargon, gratuitous metaphors, and hollow aphorisms. Write the `description` to the canon's agent rule (name + phrases for internal capabilities only).
- When joining a module, draft a `[[members]]` entry for `roster.toml` (`code`, `skill`, `name`, `icon`, `title`, and two-sentence `persona`).

## Rules

- `SKILL.md` only runs `uv run --cache-dir "{project-root}/.bmad-uv-cache" "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2`, maps invocation words to `--set workflow.<key>=<value>`, follows the printed `workflow.md`, and halts on any failure. Keep Jinja out of `SKILL.md`, because the renderer excludes it.
- Keep Jinja (`{{ agent.key }}`, `{{ workflow.key }}`, `{% if %}`, `rendered("references/<capability>.md")`) in `workflow.md` and capabilities only. Wrap any agent-facing `{{placeholder}}` in `{% raw %}...{% endraw %}`; single-brace `{placeholder}` passes through untouched.
- Route documents under `{{ initiative_folder }}`, and guard each selector at the top of `workflow.md` with `{{ halt("...") }}` so misspelled values fail early.
- Inside a capability, name another file via `{{ rendered("references/<file>.md") }}`; in `[[agent.menu]]`, the renderer binds `{skill-root}` to the rendered generation automatically.
- Keep the `## Dispatch` section of `shapes/rendered-agent/assets/workflow.md` as shipped.
- Declare every customization point upfront under `[workflow]` as `<capability>_<point>` (before/after hooks, selectors with allowed values in comments, and `"""` block scalars for replaceable blocks) only when inserted by a source; keep `activation_steps_prepend`, `activation_steps_append`, and `persistent_facts` under `[agent]`.
- Teams override values through `bmad-customize` (writing `{project-root}/_bmad/custom/<name>.toml` or `<name>.user.toml`), or override a single run with `--set`.
- Keep `{{ config.* }}`, `{{ workflow.* }}`, and `{{ agent.* }}` out of any file whose name contains `template`, because render-time expansion bakes machine-local values into emitted artifacts; use single-brace `{var}` for runtime placeholders.
