# Package

Wrap one or more existing skills into a module so `bmad` sets them up, answers help about them and checks them for updates. The outcome: a record, a `[skill]` file in each member, and skills that read their config through it. Bare paths resolve from `{skill-root}`.

## Read what exists

For each skill the user points at, alone or in a folder, run `uv run "{skill-root}/scripts/prepass.py" <skill>`. Read raw files only for what it does not give: the `[agent]` block in `customize.toml`, each path or value the skill hardcodes or reads from config, and the skills it invokes.

A skill whose `bmod.toml` carries `[skill]` without `[bmod]` belongs to another module: it can be a dependency here, not a member. Say so.

## Propose

Show how someone would ask BMad for the right skill. Explain the recommended package in one plan and wait for a yes or changes.

- The shape: the single-skill module for one skill; the multi-skill module for two or more, or a skill joining an existing record. A single-skill module among them keeps its code. Load the shape file at the write step, not now.
- The code: short, lowercase, the user's org or the module's purpose, and not a module the user already has.
- The prefix: members carry the module code as prefix (`acme-...`, agents `acme-agent-...`); `bmad-` is reserved for bmad-code-org modules. Offer a rename for a member that lacks it, say that renaming changes how the skill is invoked, and get approval. If declined, leave it standalone or reference it as an external dependency. Do not register a member with an invalid prefix.
- `update_source`: the pushed repo, `github:<owner>/<repo>` or `github:<owner>/<repo>/<path>`; name the parent containing the installable folders. Verify it against the release layout.
- The config questions, one per path or setting the skills hardcode or share, each with `key`, `prompt`, `default` and `scope`. A value several skills read the same way is one question.
- Each agent’s `[agent]` settings and any recurring characters or named parties in `customize.toml`.
- `help/routing.toml` (module rules and disambiguations) and each skill's `[skill.help]` in `bmod.toml` (plus `help/<topic>.md` files only for cross-cutting or deep guidance): what each gives, when to recommend it, and what comes next.
- Dependencies: `bmad` required; skills a member invokes as required or recommended, in the record when module-wide, in the member otherwise.
- The files to write and the config reads to change, by file.

## Write

On approval set `{target}` to the folder holding the record and its members, or the skill folder itself for a single-skill module. Load `shapes/module/shape.md` and emit its files.

Then rewrite each skill's config reads to `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key modules.<code>.<key>`, one call per skill with every key it needs, dropping the hardcoded value each replaces. Touch nothing else in the skills.

Load `ship.md`.
