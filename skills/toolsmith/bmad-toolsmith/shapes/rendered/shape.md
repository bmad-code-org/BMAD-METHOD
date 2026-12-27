# Shape: rendered skill or agent

A skill or persona-driven agent whose Markdown sources are compiled once per run from `customize.toml` and team overrides via `render_skill.py`. Use only when a maintainer asks for compile-time block replacement or route selection; never use for memory agents. Bare paths resolve from `{skill-root}`.

## Files

| Variant | File | Starter template |
|---|---|---|
| Both | `{target}/SKILL.md` | `shapes/rendered/assets/SKILL-template.md` |
| Skill | `{target}/workflow.md` | `shapes/rendered/assets/workflow-skill.md` |
| Skill | `{target}/step-NN-<name>.md` | `shapes/rendered/assets/step.md` |
| Skill | `{target}/customize.toml` | `shapes/rendered/assets/customize-skill.toml` |
| Agent | `{target}/workflow.md` | `shapes/rendered/assets/workflow-agent.md` |
| Agent | `{target}/references/<capability>.md` | `shapes/rendered/assets/capability.md` |
| Agent | `{target}/customize.toml` | `shapes/rendered/assets/customize-agent.toml` |

Load and read the starter templates for the chosen variant in full and write the filled files directly into `{target}`. Replace build placeholders (`{name}`, `{title}`, `{description}`, `{selector}`, `{block}`, and any step, persona, or menu fields) while keeping Jinja syntax and runtime tokens (`{project-root}`, `{skill-root}`) untouched. Fill `{selector-key}` with the exact key declared under `[workflow]` in `customize.toml`. Use `{selector}` for a skill or `{capability}_{selector}` for an agent. Choose `<value>` at invocation.

## Shared rendering rules

- `SKILL.md` only runs `uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 5 --root "<each active skills folder, project first>"`, maps invocation words to `--set workflow.{selector-key}=<value>`, follows the printed `workflow.md`, and halts on failure. For chat-only advice include `--in-memory`. Follow `rendered://` links with `--section`. The renderer includes guidance in its response and keeps private context out of snapshots.
- Keep Jinja (`{{ workflow.key }}`, `{{ agent.key }}`, `{% if %}`, `{{ rendered("<path>") }}`) in `workflow.md`, step files, and capability files only. Wrap agent-facing `{{placeholder}}` in `{% raw %}...{% endraw %}`; single-brace `{placeholder}` passes through untouched.
- Route emitted documents under `{{ initiative_folder }}`, and guard each selector at the top of `workflow.md` with `{{ halt("...") }}` so misspelled values fail early.
- Run the renderer before speaking. Put `{{ language_guidance }}` in the workflow at activation. Keep language policy out of the loader. Put `{{ document_language_guidance }}` beside draft and revision instructions and `{{ conversation_language_guidance }}` before late summaries and choices. Keep all three out of artifact templates.
- Keep `{{ config.* }}`, `{{ workflow.* }}`, and `{{ agent.* }}` out of any file whose name contains `template`, because render-time expansion bakes machine-local values into emitted artifacts; use single-brace `{var}` for runtime placeholders.
- Declare a selector as a scalar with allowed values commented above it, and a team-replaceable rule as a `"""` block scalar. Teams override via `bmad-customize` (`{project-root}/_bmad/custom/<name>.toml` or `<name>.user.toml`), or override a single run with `--set`.

## Rendered skill rules

- `customize.toml` holds `[workflow]` with `activation_steps_prepend`, `activation_steps_append`, `persistent_facts`, and `on_complete`, inserted at the end of the last step before completion.
- Load each `step-NN-<name>.md` when reached; state what it produces at the top, halt on any menu, and close with `{{ rendered("step-NN-<name>.md") }}` or `Workflow complete.` on the final step.

## Rendered agent rules

- Persona, activation, and "How `<Name>` works" live in `workflow.md`. Keep the `## Dispatch` section of `shapes/rendered/assets/workflow-agent.md` as shipped.
- Keep `activation_steps_prepend`, `activation_steps_append`, `persistent_facts`, persona fields, and `[[agent.menu]]` under `[agent]`. Declare capability extension points under `[workflow]` as `<capability>_<point>` only when a capability inserts them.
- Reference sibling files inside a capability with `{{ rendered("references/<file>.md") }}`; in `[[agent.menu]]`, the renderer binds `{skill-root}` automatically.
- Give each `[[agent.menu]]` item `code`, `description`, and either `skill = "<installed skill>"` (check installed skills with `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"`) or `prompt = "..."` (inline when one or two sentences suffice, or ``Read `{skill-root}/references/<capability>.md` fully and follow it.`` for a capability written to `canon.md`).
- Write concrete persona fields (`identity` with a concrete reference, `communication_style`, 3–5 concrete `principles`), write `description` to `canon.md`'s agent rule, and draft a `[[members]]` entry for `roster.toml` when joining a module.
- For coached documents, also load and read `shapes/document-template/shape.md` in full and hand facilitation to `bmad-facilitate`; the agent never authors a template's document directly.
