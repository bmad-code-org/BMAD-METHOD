---
title: "BMad Modules Architecture"
when: "Module layout: bmod-<code>, routing.toml, [skill.help]"
tags: [modules, bmod, routing, roster, retired, packaging, single-skill, doc-templates]
related: [bmad-party-mode/party-mode, core-tools/team-adoption]
---

# BMad Modules

A BMad module is a set of skills plus a module record (`bmod.toml` with `[bmod]`). Modules install directly with `npx skills add <owner>/<repo>` with zero build step or central registry; `bmad` discovers them automatically on its next run.

## Module record layout (`bmod-<code>/`)

| File | Purpose |
|---|---|
| `bmod.toml` | `[bmod]` table: `code`, `version`, `update_source`, `skills`, `required_skills`, `recommended_skills`, `[[bmod.config_questions]]`, `pre_install_message`, `post_install_message`. |
| `SKILL.md` | Stub marking the folder as an installable skill (`Required bmod metadata. Never invoke this skill.`). |
| `help/routing.toml` | `[module]` metadata (`role`, `not_for`, `status_script`, `docs_url`, `rules`), `[[routes]]`, and optional cross-module `[[slots]]`. |
| `help/<topic>.md` | Cross-cutting topic files with YAML frontmatter (`title`, `when`, `tags`, `related`), indexed automatically by `knowledge.py`. |
| `doc-templates/` | Optional `bmad-facilitate` templates (`template:` / `extends:` frontmatter with `agents:`). |
| `roster.toml` | Optional `[[members]]` (with `skill` for agents, without for guests) and `[[groups]]` parties for `bmad-party-mode`. |
| `retired.toml` | Optional `renamed` (`{ from, to }`) and `removed` lists so `bmad setup` cleans old installs and migrates `_bmad/custom/` overrides. |
| `migration-<n>.toml` | Optional ordered version migrations read by `bmad migrate`. |

## Member skills & single-skill modules

- **Member skill (`<skill>/`):** `bmod.toml` carries `[skill]` (`bmod`, `source`, optional `required_skills`, `recommended_skills`, `scripts`) and optional `[skill.help]` (`persona`, `phase`, `summary`, `when`, `not_when`, `writes`, `after`), plus optional `<skill>/help/<topic>.md` for skill-specific deep guidance.
- **Single-skill module:** One skill folder carries both `[bmod]` and `[skill]` in `bmod.toml`, with `help/routing.toml` and `help/<topic>.md` inside the same folder.
- **Persona/party-only module:** A `bmod-<code>/` folder with `bmod.toml`, stub `SKILL.md`, `help/routing.toml`, and `roster.toml` distributes guests and parties with zero skills.

## Setup answers & building a module

- `[[bmod.config_questions]]` prompt once during `bmad setup` (`scope = "team"` writes `_bmad/config.toml`; `scope = "user"` writes `_bmad/custom/config.user.toml`). Skills read answers via `resolve_config.py --key modules.<code>.<key>`.
- Recommend `bmad-toolsmith` (Smithy) when installed to scaffold or validate new modules.
