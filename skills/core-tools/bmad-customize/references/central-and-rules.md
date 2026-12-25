# Central Config and Cross-Skill Rules

Use this reference when the user wants to configure settings under `[core]` or `[modules.<code>]`, or apply one rule across multiple skills through `_bmad/custom/`.

Show the exact TOML change (or diff against the existing file), wait for an explicit confirmation, write under `{project-root}/_bmad/custom/`, and run the verification command before finishing.

## Language preferences

Use plain language names under `[core]`. Show the effective pair and sources from `--resolve-languages` before and after a change. Keep one-offs in the session. If the personal file is tracked or unprotected, explain how to protect it before saving.

- `communication_language` belongs only in gitignored `config.user.toml`. Offer to adopt a legacy shared value personally. Remove the personal key to follow the host or the user’s language.
- `document_output_language` belongs in `config.toml` for the team or `config.user.toml` for a personal override. Explain who inherits a team change before confirmation. Removing the personal key restores inheritance. Without a stored choice, new documents follow chat.

## Cross-skill rules (`rules.toml` / `rules.user.toml`)

Define shared rules once instead of duplicating per-skill override files. Team rules live in `{project-root}/_bmad/custom/rules.toml` (committed); personal rules live in `{project-root}/_bmad/custom/rules.user.toml` (gitignored, with read-only main-checkout fallback inside a fresh linked worktree when absent locally).

Each `[[rules]]` entry targets installed skills by directory name glob and provides `[rules.agent]` and/or `[rules.workflow]` tables using only keys that target skills expose in `customize.toml`:

```toml
[[rules]]
id = "check-docs"
match = "bmad-*"

[rules.workflow]
persistent_facts = ["Check the project docs before editing configuration."]
```

- `match`: a glob string or list of globs matched against each skill's folder name (defaults to `"*"`).
- `id`: optional rule identifier, unique within the file, for clarity and validation diagnostics.
- `surface`: optional `"agent"` or `"workflow"` when a rule applies exclusively to one surface.
- **Schema filtering:** keys absent from a matched skill's shipped `customize.toml` or incompatible in type with that skill's field schema (outside open `{}` tables) are skipped for that skill at runtime and surfaced as warnings by `--check`.
- **Precedence (lowest to highest):** `<skill-dir>/customize.toml` < `rules.toml` < `<skill>.toml` < `rules.user.toml` < `<skill>.user.toml`.

### Verify matching rules

For each matched installed skill, run both schema validation and effective merge resolution:

```
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "<install-path>" --project-root "{project-root}" --check
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "<install-path>" --project-root "{project-root}"
```

Fix any `errors[]` before concluding, and report `warnings[]` if any rule key did not match all targeted skills.

## Central and module settings (`config.toml` / `config.user.toml`)

Setup creates and upgrades `_bmad/config.toml`, so never edit `_bmad/config.toml` here. Write shared team overrides to `{project-root}/_bmad/custom/config.toml` (committed) and personal settings to `{project-root}/_bmad/custom/config.user.toml` (gitignored).

Effective central config merges four layers in ascending priority:

1. Shipped module `[bmod.config_defaults]` (lowest runtime fallback when a key is not in `_bmad/config.toml`, read from installed module records)
2. `_bmad/config.toml` (setup defaults)
3. `{project-root}/_bmad/custom/config.toml` (team overrides)
4. `{project-root}/_bmad/custom/config.user.toml` (personal overrides; or read-only main-checkout fallback inside a fresh linked worktree)

- **Inspect available module keys:** run `uv run "{skill-root}/scripts/list_customizable_skills.py" --project-root "{project-root}"` and inspect `modules[]` (`defaults` and `question_keys`) and `central_config` before composing `[core]` or `[modules.<code>]` entries.
- **Scalars and lists under `[core]` and `[modules.<code>]`:** edit `{project-root}/_bmad/custom/config.toml` or `{project-root}/_bmad/custom/config.user.toml` directly via `bmad-customize`, keeping `_bmad/config.toml` untouched for `bmad` setup upgrades.
- **Structured `[core]` blocks (`models`, `capabilities`, `tooling`, `knowledge_sources`, `artifact_destinations`):** edit `{project-root}/_bmad/custom/config.toml` (team) or `{project-root}/_bmad/custom/config.user.toml` (personal; `models`, `capabilities`, and `tooling` are personal-only) directly and validate with `resolve_config.py --check`.

### Verify central config

```
uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --check
uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key <key>
```

Repeat `--root <skills-dir>` when installed skills live outside the project's default folders or home harness folders. Use `--resolve-models`, `--resolve-capabilities`, `--resolve-sources`, or `--resolve-destinations` when verifying semantic `[core]` blocks, fix any `errors[]`, and show the resolved output to confirm the override landed.
