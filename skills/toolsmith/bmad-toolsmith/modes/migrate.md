# Migrate

Convert an old-format module into a bmod in place, its packaging and the config its skills read. The old format is a `<code>-setup` skill, or for one skill a `module-setup.md` in its assets, carrying `module.yaml`, `module-help.csv` and merge scripts that wrote `_bmad/config.yaml` and `_bmad/module-help.csv`. Bare paths resolve from `{skill-root}`.

## Read everything

`{target}` is the folder holding the member skills and the setup skill, or a one-skill module's own folder.

Run `uv run "{skill-root}/scripts/scan_legacy_module.py" "{target}"` and read its JSON.

Ask the user only for `update_source`, the pushed `github:<owner>/<repo>` or `github:<owner>/<repo>/<path>`.

## The Smithy execution plan

Show it whole, as tables, then wait for a yes:

Files, old to new:

- `files_to_delete`: deleted. `retired.toml` lists `setup_skill` under `removed` when there was one.
- `module` to the record's `bmod.toml` (`bmod-<code>/`, or the skill's own folder for one skill): `code`, `version`, `skills`, `update_source` (from the user), and `post_install_message` (from `greeting`). Seed team defaults most projects keep unchanged under `[bmod.config_defaults]`, keeping `[[bmod.config_questions]]` only for choices the user must answer at setup (`scope = "user"` where `user_setting` was true; `default` rewritten below).
- `agents` to `roster.toml`: `code`, `skill`, `name`, `icon`, `title`, and `description` as `persona`.
- `help_rows` to `help/routing.toml` (module rules and route table) + `[skill.help]` in each member's `bmod.toml` + optional frontmatter-indexed `help/<topic>.md` topics (`title`, `when`, `tags`, `related`) when a domain needs depth.
- Each skill: a `bmod.toml` with `[skill]` (`bmod`, `source`) and `scripts` when it ships any.

Config, old to new, one row per `legacy_reads` entry and per `legacy_placeholders` entry, each with its current bmod form. A skill reads every key it uses in one `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key ...` call at activation; placeholders of the keys it reads, such as `{output_folder}`, stay as they are.

- `output_folder` is `core.output_folder`.
- `planning_artifacts` and `implementation_artifacts` become the initiative folder, `{output_folder}/{active_initiative}`, read with `--key core.output_folder --key core.active_initiative` and without `/{active_initiative}` when it is unset. A document goes in `<type>-<slug>/<type>-<slug>.md` under it; a skill that ships `customize.toml` declares that path as `<type>_output_path`.
- `project_knowledge` has no current core key. Ask whether the module needs its own question for it; otherwise name the project's docs folder in the text.
- `user_name`, `communication_language`, `document_output_language` and `user_skill_level` have no current core key: their reads go, and a sentence built on one of their placeholders is rewritten without it.
- A module key is `modules.<code>.<key>`. A key equal to the code or starting with `<code>.` must be renamed; offer to drop a module name repeated inside a key.
- Fallbacks to the legacy per-module file go.

Cannot convert, listed from `unconvertible`, with what it means for the user:

- A select question becomes one string: put the options in the prompt and the default option in `default`, or drop it.
- Validation, directories and post-install notes have no equivalent, so the skill handles them or they go.
- Headless and inline-argument setup is gone because `bmad setup` has none.
- Existing answers in `_bmad/config.yaml` are not carried, so `bmad setup <code>` will ask again.

## Convert

On approval, convert in order:

1. Load `shapes/single-skill-module/shape.md` (one-skill) or `shapes/multi-skill-module/shape.md` (multi-skill) and emit its templates.
2. Update every member:
   - Rewrite legacy config reads and placeholders as planned, and update any member reading a changed output path.
   - Add cross-module invoked skills to the member's `bmod.toml` as `{ skill, source }`.
   - Remove steps that ran the setup skill or loaded `module-setup.md` when unregistered.
3. Write `retired.toml`, then delete `files_to_delete` and nothing else.

Then load `ship.md`.
