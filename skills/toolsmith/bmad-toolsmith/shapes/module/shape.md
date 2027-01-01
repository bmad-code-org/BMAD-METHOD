# Shape: module

Packages one skill or several related skills for `bmad` setup, help routing, agent rosters, and update checks. Bare paths resolve from `{skill-root}`.

## Layouts

### Single-skill module

One folder is both the module record and its only skill (folder name is free; `bmad` detects `[bmod]`). Keep `SKILL.md` and skill files from the chosen skill shape beside:

- `bmod.toml` from `shapes/module/assets/single-bmod-template.toml` (`[bmod]`, empty `[skill]`, `[skill.help]`; drop `[[bmod.config_questions]]` when asking nothing, leave unused install messages empty).
- `help/routing.toml` from `shapes/module/assets/routing-template.toml`, plus optional `help/<topic>.md`, `doc-templates/`, and `migration-<n>.toml`.

### Multi-skill module

An inert `bmod-<code>/` record folder (named `bmod-` plus `code` exactly) beside member skill folders. A skill belongs to one module; skills called from other modules are dependency entries, not members.

In `bmod-<code>/`:

- `SKILL.md` (fill `{code}` and `{title}`):

  ```markdown
  ---
  name: bmod-{code}
  description: Required bmod metadata. Never invoke this skill.
  ---
  This folder is the {title} module's record, not something to run. Invoke the `bmad` skill with `setup {code}`; it sets the module up if it never was, and otherwise reports its state.
  ```

- `bmod.toml` from `shapes/module/assets/record-bmod-template.toml` (`code`, `version`, `update_source`, `skills` listing every member, `required_skills`, optional `recommended_skills`, `[bmod.config_defaults]` / `[[bmod.config_questions]]`, install messages).
- `help/routing.toml` from `shapes/module/assets/routing-template.toml`, plus optional `help/<topic>.md`, `doc-templates/`, and `migration-<n>.toml`.
- `retired.toml`, only when renaming or removing a skill (include only applicable keys; never reuse a retired name):

  ```toml
  # Skills this module no longer ships. `bmad setup` offers to delete any still installed and moves a
  # renamed skill's `_bmad/custom/` files to the new name. A retired name is never reused.
  renamed = [{ from = "<old-skill>", to = "<new-skill>" }]
  removed = ["<old-skill>"]
  ```

In each member folder: `bmod.toml` from `shapes/module/assets/member-bmod-template.toml` with `bmod = "bmod-<code>"`, `source` matching the record's `update_source`, `[skill.help]` (`phase`, `when`, optional `not_when`, `writes`, `after`), and its own `required_skills`, `recommended_skills`, and `scripts` (paths under `scripts/` installed into `_bmad/<code>/scripts/`).

## Optional Journeys

For an approach a person might choose, add `journeys/<slug>.toml` beside the module record. Use lowercase words joined by hyphens. Write short top-level strings `name`, `when`, `why` and optional `next = ["module/slug"]`. Add phase tables like `[try]` in suggested order with `suggest = ["skill", "agent:CODE", "template-id"]`, `guidance` or both. Keep execution in the referenced skills. Check `knowledge.py --journeys` and `--journey <module/slug>` against the installation, including a missing optional choice.

## Shared rules

- **Code & source:** `code` is the config namespace and `bmad setup <code>` name — short, lowercase, unused. `update_source` is where `npx skills add` fetches the module (`github:<owner>/<repo>` or `github:<owner>/<repo>/<path>`); point GitHub sources at the parent containing the installable folders. Verify the path against the pushed layout. Confirm the channel and actual source for URL or plugin installs.
- **Config:** Each `[[bmod.config_questions]]` entry has only `key`, `prompt`, `default`, and optional `scope = "team"|"user"` (`user` for personal uncommitted values; team for shared paths). Keep `key` distinct from `<code>` without a `<code>.` prefix, and keep `{project-root}` literal in defaults. Put sensible silent defaults in `[bmod.config_defaults]` so `bmad setup` seeds `_bmad/config.toml` without prompting. Read configured values with `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key modules.<code>.<key>` rather than hardcoding; ask each shared path once on the record.
- **Dependencies:** List `{ skill = "bmad", version = "{bmad_version}", source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools" }` in `required_skills` (skills run `_bmad/scripts`) plus invoked skills. Record the minimum tested version. Find the available candidate at `bmad.version` via `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"`; ask when null. Plain names resolve from this module's source; `{ skill, source, version? }` tables name external skills. Module-wide needs go in the record; single-skill needs go in the member's `bmod.toml`.
- **Help:** `help/routing.toml` serves `bmad` help and specialist agents querying `knowledge.py`: state module scope, rules, states, and disambiguations (not 1:1 `[skill.help]` copies), keep `when` crisp, and omit install mechanics or manifest keys. Optional `help/<topic>.md` files use YAML frontmatter (`title`, `when`, `tags`, optional `related`) so `knowledge.py --digest` indexes them and `--search`/`--topic` loads them on demand.
- **Parties.** Installed agents supply their own personas. In the owning skill’s `customize.toml`, add recurring characters under `[[workflow.party_members]]` with unique `code`, `name`, `title` and `persona`. Use `[[workflow.party_groups]]` for named parties with `id`, `name`, `scene`, `members` (skill IDs or character codes) and optional `memory`. A module-wide party can live in the record’s `customize.toml`.
- **Document templates:** Include `doc-templates/` only for `bmad-facilitate` templates — `template-<id>.md` with `template: <id>` and `agents:` frontmatter, rubrics beside them (`shapes/document-template/shape.md`).
- **Migrations:** Include `migration-<n>.toml` only when a release updates files in users' projects (`bmad migrate` runs in `<n>` order); ask the user for contents.

## Joining an existing record

Write the member `bmod.toml` from `shapes/module/assets/member-bmod-template.toml` (`bmod = "bmod-<code>"`, `source` matching the record's `update_source`), then update the record (keep `version` unchanged; list edits in the plan):

- Add the skill name to `[bmod].skills`.
- Fill `[skill.help]` in the member's `bmod.toml`; update `help/routing.toml` (and `help/<topic>.md` only if needed) when routing or disambiguation changes.

When migrating a record’s `roster.toml`, convert all its characters and groups together. Adding any party definition to the record’s `customize.toml` suppresses its whole legacy roster. Check for lost codes, scenes, members and memory flags before removing the old file.

## Upgrading a single-skill module

If the original skill still has a `roster.toml`, migrate it first or move it intact to the new record.

Before a second skill joins, create `bmod-<code>/`. Keep `code`, `version`, `update_source`, dependencies, `[bmod.config_defaults]` and `[[bmod.config_questions]]` so installed answers still resolve.

Move `help/`, `doc-templates/`, `journeys/` and `migration-<n>.toml` into that folder. Rewrite the original skill’s `bmod.toml` from `shapes/module/assets/member-bmod-template.toml`.

Write filled templates directly into `{target}`, keeping `{if-...}...{/if-...}` blocks only when applicable, stripping conditional markers, keeping `{project-root}` literal, and leaving runtime placeholders untouched.
