# Standards

The technical contract a BMad skill meets; `canon.md` covers prompt quality.

## Frontmatter

- Keys: `name` and `description` only, plus optional `disable-model-invocation: true` for name-only skills where the host honours it.
- `name` matches the folder name in kebab-case. `bmad-` is reserved for `bmad-code-org` modules (`^bmad-[a-z0-9]+(?:-[a-z0-9]+)*$`); other module skills prefix with their module code, and lone skills use a plain name (ideally with the user's prefix).
- `description` is a single-quoted YAML string in `canon.md`'s two-part format, at most 1024 characters.

## Layout

- `SKILL.md` at root; `references/` for branch-loaded prompt files (one level deep); `scripts/` for deterministic code (tests live outside the skill in `{tests}`); `assets/` for templates and output examples; `doc-templates/` in a module record for `bmad-facilitate` templates.
- Keep folders flat using filename prefixes (`scan-*.md`) rather than subfolders; only rendered skills keep `workflow.md` and step files at root.
- Multi-axis agents whose routes would overcrowd a flat folder may group routes into subfolders (like `bmad-toolsmith`), provided each route file states the conventions it relies on in case `SKILL.md` leaves context.

## Paths

- `{project-root}` is the nearest folder containing `_bmad/` (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). If absent, check the trusted `bmad.workspace` link. `{skill-root}` is the skill’s folder.
- Run skill scripts as `uv run "{skill-root}/scripts/<name>.py"`, core scripts as `uv run "{project-root}/_bmad/scripts/<name>.py"`, and module scripts as `uv run "{project-root}/_bmad/<code>/scripts/<name>.py"`. Never use bare `scripts/` paths or `python`/`python3`/`pip`; `uv run` resolves PEP 723 dependencies.
- Every backticked path must resolve to a real file. Never link into another skill's folder; write "invoke the `<name>` skill".
- Use current manifests and configuration. Mark an intentional migration example with `<!-- legacy migration input -->` at the end of that line.
- Read config with `resolve_config.py --key core.<key>` or `--key modules.<code>.<key>`, and customization with `resolve_customization.py --key workflow` or `--key agent`. Config paths already include `{project-root}`; never prefix them.

## Language

- For chat or writing, use the languages returned at activation. A separate config lookup can request `--resolve-languages`. Keep fallback policy out of skills and rendered loaders.
- Rendered workflows use `language_guidance` at entry, `document_language_guidance` at writes and `conversation_language_guidance` when returning to chat. Pass both choices through handoffs.
- Localize human labels and conditions. Preserve all frontmatter keys, including nested ones, machine values and parser headings. Show a literal example when punctuation determines whether a record can be read.

## Output

Documents land at `<type>-<slug>/<type>-<slug>.md` under `{output_folder}/{active_initiative}/`.

## customize.toml

- Skills use `[workflow]`: `activation_steps_prepend`, `activation_steps_append`, `persistent_facts`, `on_complete`, `<purpose>_output_path`, `run_folder_pattern`, and skill scalars, each commented with when to override it.
- Agents use `[agent]`: `name`, `title`, `icon`, `role`, `identity`, `communication_style`, `principles`, both step arrays, `persistent_facts`, and optional `[[agent.menu]]` (`code`, `description`, and exactly one of `skill` or `prompt`), plus a sibling `[workflow]` table for scalars resolved in the same call. Conversational and fixed-route agents can omit menus.
- Memory agents keep `name`, `title`, `icon`, both step arrays, `persistent_facts`, and `[[agent.dominion]]` under `[agent]`; persona and capabilities live in the sanctum.

For conversational skills, choose a distinctive person for `agent.icon` or an activity symbol for `workflow.icon`. Allow text labels and `""` for users who disable icons. Only chat replies and progress updates carry prefixes.

Discovery reads the installed skill’s `[agent]` persona. Any skill can offer recurring characters and named parties through `[[workflow.party_members]]` and `[[workflow.party_groups]]` in `customize.toml`. Use distinct character codes and reference installed agents by their skill IDs.

Discovery consumes `workflow.party_members` and `workflow.party_groups` directly. Read every other declared key in the body as `{workflow.<key>}` or `{agent.<key>}`; unused declarations make overrides silent no-ops.

Scalars override, ordinary arrays append and matching `code` or `id` entries replace the whole item. Reserve booleans for genuine binary choices such as `dry_run` or `private`. Test that each override reaches its reader.

Use `resolve_customization.py` to read overrides and `bmad-customize` to write them. Never merge TOML or invent missing settings. Offer `bmad` setup for required dependencies. Only these other writes are allowed under `_bmad/custom/`.

- During First Breath a memory agent may write restated `[[agent.dominion]]` entries to its own `<skill>.toml` or `.user.toml`.
- `bmad-review` may write Markdown lenses in `personal/reviews/` or `team/reviews/`. `bmad-artifact` may write Markdown presets in `personal/artifact-presets/` or `team/artifact-presets/`. Each may create its personal library’s local `.gitignore`.

For user-changeable keys, add one body line naming the key and telling users to invoke `bmad-customize`.

## bmod.toml

- Module member: `[skill]` with `bmod` (record folder), `source` (record's `update_source`), `required_skills`, `recommended_skills`, skill-owned `scripts`, and `[skill.help]` (`phase`, `when`, optional `not_when`, `writes`, `after`). Dependencies use a plain name for the same source or `{ skill, source, version? }` across sources.
- Single-skill module: `[bmod]` (`code`, `version`, `update_source`, `required_skills`, optional `scripts`), an empty `[skill]`, and `[skill.help]` in one file.
- Multi-skill module: `[bmod]` (with `skills` listing every member) in a `bmod-<code>` record folder with `help/routing.toml` and module-wide shared `scripts`.
- Unregistered skills omit `bmod.toml`.

For practices shared across a module, declare one optional `guidance = "guide.md"` under `[bmod]`. Ship a short, nonblank UTF-8 Markdown file inside the record folder. Reserve template guidance for the document itself.

Plain skills use `resolve_customization.py --with-guidance` for languages, selected work and guidance. Use `--config-key` for additional module settings. Renderer version 5 supplies guidance automatically. Pass one `--root` per active skills folder, project first. Apply guidance before advising. Keep personal notes private. Pass `--known-guidance <id>` only during handoffs retaining the text.

## Help files

`bmad` reads three help owners via `knowledge.py`: `help/routing.toml` in the record (or single-skill folder) for module rules, `[[routes]]`, and `[[slots]]`; each skill's `[skill.help]` plus optional `<skill>/help/<topic>.md`; and `doc-templates/*.md` / `assets/template-*.md` metadata.

Every `help/<topic>.md` declares YAML frontmatter (`title`, crisp `when`, `tags`, optional `related` using module-relative `<owner>/<topic>` IDs validated by `validate_manifests.py`). Omit install mechanics and `bmod.toml` key details from help files; the help agent cannot act on them.

## Scripts

Apply the three-rung prose, inline shell, and script ladder in `canon.md` before bundling code. Every bundled script under `scripts/` meets these rules:

- PEP 723 header with `requires-python = ">=3.11"` and declared dependencies; prefer stdlib, and on missing optional imports fall back to stdlib (recording which method ran) or exit non-zero naming the package.
- For YAML frontmatter, copy `shapes/memory-agent/assets/frontmatter-template.py` unchanged into `scripts/frontmatter.py` instead of hand-parsing YAML or importing `_bmad/scripts/frontmatter.py`.
- Use `argparse` with `--help`, emit JSON for structured results, and exit non-zero with a reason on error. The copied memory helpers (`wake.py` and `init-sanctum.py`) use their documented text output.
- Add `unittest` tests at `{tests}/test_<name>.py` (hyphens as underscores) asserting script output only, never model output or prompt prose.
- Omit pinned model IDs and wall-clock time estimates from every skill file.

## Document templates

- Agents offering document templates delegate facilitation to `bmad-facilitate` and never write template documents themselves; with a `bmod.toml`, list `bmad-facilitate` in `required_skills`.
- Registered agents store templates and rubrics in their module record's `doc-templates/` (with `agents:` frontmatter naming offering skills); unregistered agents store them in `assets/`.

## Memory agents

- The sanctum at `{project-root}/_bmad/memory/{name}/` holds only learned state; built-in capabilities and scripts stay in the skill, and work facts stay in `[[agent.dominion]]` areas.
- Get storage consent before personal questions. On decline work session-only. Gate scheduled work before facts and hooks. In an agreed session load identity and a bounded map. Check correction and erasure through raw, distilled, pending and session files.
- Owner name and language enter `BOND.md` from First Breath, never from config.
