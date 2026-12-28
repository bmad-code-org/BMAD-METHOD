# Dependencies and install (registered skills only)

Skip for unregistered plain skills. Inspect installed capabilities:

- Skills and records: `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"`
- Agents: `uv run "{project-root}/_bmad/scripts/roster.py" --root "<each active skills folder, project first>" --skill "{skill-root}" --project-root "{project-root}"`
- Module help: `uv run "{project-root}/_bmad/scripts/knowledge.py" --root "<skills root>" --digest`

Record `required_skills` (invoked) and `recommended_skills` (helpful siblings) in `bmod.toml` under `[bmod]` (single-skill or module-wide) or `[skill]` (member-only), using a plain name for the same source or `{ skill = "<name>", source = "<source>", version = "<min>" }` across sources. Offer to install missing dependencies; never install unasked.

When replacing an older skill, record `renamed = [{ from, to }]` or `removed` in the record's `retired.toml`. Smithy does not publish; fetch registry docs only when the user names one.

## Try the installation

For a registered build, stage a flat catalog with the packaged folders and required dependencies in a disposable project. Run `uv run "{skill-root}/scripts/check_skill.py" "<flat-root>" --installed`. Verify the computed update location, setup, resolved defaults and one representative override, help routing, roster and, subject to `{workflow.testing}`, invocation from a fresh session. For templates use the discovery and scratch merge checks in `shapes/document-template/shape.md`.

On upgrades verify a prior answer and override still work. Report missing dependencies or skipped checks separately from source validity.
