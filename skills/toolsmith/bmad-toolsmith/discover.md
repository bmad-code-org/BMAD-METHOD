# Discover

## Start from the brief

“I” and “my project” leave the audience open. If it’s unclear, ask who else will use the skill and explain why, even for a plan alone. Personal tests keep the user’s usual rules and skills. For distribution recommend a cleanroom to catch hidden dependencies.

Check whether an existing skill, template or setting already fits. Ask only for gaps that change the result.

For work in chat, start with native tools or temporary code, even for exact calculations on large inputs. Before proposing a bundled script, use `canon.md` to explain what would fail or cost too much that way.

Before choosing the design, read `research.md` in full and follow it. Skip research for starter scaffolds and faithful conversions.

## Choose the smallest shape

- `plain-skill` for most repeatable tasks.
- `document-template` for a coached document. Identify the document, reader, example, offering agent and path. For a standalone template go straight to `shapes/document-template/shape.md` and read it in full.
- `agent` when a consistent voice or judgment improves decisions. It can offer coached templates or a menu of distinct capabilities.
- `memory-agent` when one person needs private facts or corrections to survive across sessions. Clarify what persists.
- `rendered` for explicit Jinja substitution. Prefer `customize.toml` for ordinary team settings. Personal skills can omit it.

## How will people find and use it?

Keep standalone skills unregistered if the user prefers that or nobody uses BMad. When the project or intended audience uses BMad, run `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"`.

For BMad, recommend a single-skill module for one skill, a member when extending the user's module, or one shared module for related skills shipping together. In the first proposal explain how recipients can set it up and check for updates. Show a request BMad Help could route to it.

Plan both parts of Help together. Put each skill's purpose in `[skill.help]` in `bmod.toml` and module rules and disambiguation in `help/routing.toml`. Add a help topic only for deeper guidance.

Offer extras where they solve a real need. Setup can ask once for a shared path, `customize.toml` lets teams or individuals adjust behavior, and named parties can bring agents and recurring characters together.

## Plan only what needs deciding

Use the approved brief. Resolve any open decisions together before writing. Prefer the requested path, then `{workflow.skills_folder}` or the repository source folder. Name skills in kebab-case with the module or owner prefix. Reserve `bmad-` for `bmad-code-org` modules.

For a multi-skill module agree on code, location, members, shared settings, named parties and build order. Save that plan in `{reports_folder}/bmod-<code>-build/plan.md`. Read `shapes/module/shape.md` in full when scaffolding. Keep single-skill plans in chat.

Set `{target}`. Read `approaches/lean.md` in full for a build or scaffold, or `approaches/eval-loop.md` for a requested experiment.
