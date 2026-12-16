# Shape: plain skill

A `SKILL.md` an agent follows, with references, scripts or assets only where the body would otherwise carry them. Bare paths resolve from `{skill-root}`.

## Files

| File | From | When |
|---|---|---|
| `{target}/SKILL.md` | `shapes/plain-skill/assets/SKILL-template.md` | always |
| `{target}/references/<topic>.md` | by hand | a branch the body only names, loaded when reached |
| `{target}/scripts/<name>.py`, `{target}/assets/<file>` | by hand | a fragile sequence, or a template the skill emits |
| `{target}/customize.toml` | `shapes/plain-skill/assets/customize-template.toml` | the user wants team customization |
| `{target}/bmod.toml` | the scaffold, `init_skill.py --bmod <record> --source <update_source>`; `ship.md` adds its dependency lists | the skill joins a module |

Fill each template with `uv run "{skill-root}/scripts/process_template.py" "{skill-root}/shapes/plain-skill/assets/<template>" -o "{target}/<file>" --var <token>=<value> ...`, passing `{name}`, `{title}`, `{description}` and, for a skill that writes a document, `{type}` (the document type, such as `adr`). Then write by hand each `{...}` left that is not a run-time token; `{project-root}`, `{skill-root}`, `{workflow.*}`, `{slug}` and config values stay for run time.

Before drafting, read `shapes/plain-skill/assets/sample-skill/SKILL.md`, a finished plain skill at the size to aim for.

## Rules

- The template carries the config call, the output path and the `bmad-customize` line, and `customize-template.toml` the standard keys: keep the steps this skill needs and add no key until a team asks for it.
- A skill outside BMad has plain paths and no `_bmad/` scripts, `customize.toml`, `bmod.toml` or activation section.
- Give several operating modes one reference each; omit a router for a single-purpose skill. Open any reference over about 100 lines with a table of contents so the model can jump directly to the relevant section.
- Omit README, changelog, and install notes from the skill folder so extra files do not ship with the skill or duplicate repository docs.
- Have each script handle its own errors and exit non-zero with a reason, and state in `SKILL.md` whether the agent runs the script or reads it so the agent does not waste context reading script source.
- The skill never saves, merges or falls back for its own customization; that is the `bmad-customize` skill's job.
