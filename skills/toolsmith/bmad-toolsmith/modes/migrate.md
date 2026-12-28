# Migrate

Convert an old-format module into a bmod in place, updating its packaging and config reads. The old format is a `<code>-setup` skill — or `assets/module-setup.md` in a single-skill module — carrying `module.yaml`, `module-help.csv`, and merge scripts that wrote `_bmad/config.yaml` and `_bmad/module-help.csv`. Bare paths resolve from `{skill-root}`. <!-- legacy migration input -->

## Read the legacy module

`{target}` is the folder holding the member skills and setup skill, or a one-skill module's own folder. Inspect `{target}` directly:

- Read `module.yaml` (code, version, greeting, optional `agents` roster, config keys with `prompt`, `default`, `user_setting`, and any `single-select`, `multi-select`, `confirm`, or validation fields) and `module-help.csv` if present. <!-- legacy migration input -->
- Identify legacy packaging files to remove: the `<code>-setup` skill folder (or `assets/module-setup.md`), `module.yaml`, `module-help.csv`, `bmad-manifest.json`, and merge scripts (`merge-config.py`, `merge-help-csv.py`, `cleanup-legacy.py`). <!-- legacy migration input -->
- Search remaining member skills (`.md`, `.toml`, `.yaml`, `.yml`, `.json`, `.py`) for legacy config reads (`_bmad/config.yaml`, `_bmad/<code>/config.yaml`, `config.user.yaml`, `module.yaml`, `module-help.csv`, `module-setup.md`, or setup-skill invocations) and legacy v6 placeholders (`{user_name}`, `{communication_language}`, `{document_output_language}`, `{user_skill_level}`, `{planning_artifacts}`, `{implementation_artifacts}`, `{project_knowledge}`). <!-- legacy migration input -->

Ask the user only for `update_source` (`github:<owner>/<repo>` or `github:<owner>/<repo>/<path>`).

## The Smithy execution plan

Show the full migration plan as tables in chat and wait for approval:

Files, old to new:

- Legacy packaging files: deleted. `retired.toml` lists the old setup skill under `removed` when one existed.
- `module.yaml` to the record's `bmod.toml` (`bmod-<code>/`, or the skill's own folder for one skill): `code`, `version`, `skills`, `update_source`, and `post_install_message` (from `module_greeting`). Put defaults most teams leave unchanged under `[bmod.config_defaults]`, keeping `[[bmod.config_questions]]` only for choices users must answer (`scope = "user"` where `user_setting` was true). <!-- legacy migration input -->
- Move each agent’s identity and personality into its skill’s `[agent]` settings. Preserve recurring characters and parties in `workflow.party_members` and `workflow.party_groups` with the same codes and IDs.
- `module-help.csv` rows to `help/routing.toml` (module rules and routes), `[skill.help]` in each member's `bmod.toml`, and optional frontmatter-indexed `help/<topic>.md` files (`title`, `when`, `tags`, `related`) when a domain needs depth. <!-- legacy migration input -->
- Each member skill: `bmod.toml` with `[skill]` (`bmod`, `source`, and `scripts` when it ships any).

Config reads and placeholders, old to new (one row per match). Each skill reads every key it uses in one `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key ...` call at activation; placeholders for active keys (`{output_folder}`) stay intact:

- `output_folder` becomes `core.output_folder`.
- `planning_artifacts` and `implementation_artifacts` become `{output_folder}/{active_initiative}` via `--key core.output_folder --key core.active_initiative` (omitting `/{active_initiative}` when unset). Documents land at `<type>-<slug>/<type>-<slug>.md`; skills with `customize.toml` expose that path as `<type>_output_path`.
- `project_knowledge` has no core key: ask whether the module needs its own question or name the project's docs folder in prose.
- Map `communication_language` and `document_output_language` to the Core language guidance. Add `--resolve-languages` to the existing activation call for plain skills. Remove copied fallback rules. In rendered skills use `language_guidance` at entry, `document_language_guidance` before writing and `conversation_language_guidance` before choices. Keep chat personal and allow personal overrides of project document language.
- Remove reads of `user_name` and `user_skill_level` and rewrite sentences that relied on them.
- Module keys become `modules.<code>.<key>`. Rename keys equal to `<code>` or prefixed with `<code>.`; offer to drop redundant module names inside keys.
- Remove fallbacks to legacy per-module config files.

Unconvertible features and their impact:

- Select or boolean questions become plain string questions (list options in `prompt` with the default option in `default`) or are dropped.
- Validation rules, auto-created directories, and post-install notes have no manifest equivalent; move them into the skill or drop them.
- Headless and inline-argument setup disappears because `bmad setup` is interactive.
- Prior `_bmad/config.yaml` answers are not imported, so `bmad setup <code>` will ask again.

## Convert

After approval, stage the module in a temporary project with a recovery copy. Keep prior answers available for re-entry and preserve user assets in any retiring folder.

Load and read `shapes/module/shape.md` in full. Write the record, member manifests, help and retirements. Apply the planned config changes and remove only the listed legacy files in staging.

Validate the replacement, setup answers, dependencies, routes and retained assets there. On failure leave the original intact. On success apply only the approved diff to the unchanged source, preserving the recovery copy through verification.

Then load and read `ship.md` in full.
