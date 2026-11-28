---
title: "Team Adoption and Shared Rules"
when: "Team _bmad/custom/, AGENTS.md, hooks, .user.toml"
tags: [team, adoption, customization, config, baseline, overrides, user-toml]
related: [bmad-customize/customization, bmad-facilitate/facilitate]
---

# Team Adoption and Shared Rules

Teams enforce shared conventions through committed overrides under `{project-root}/_bmad/custom/` and short repo rules in `AGENTS.md`, while individuals keep experiments in gitignored `.user.toml` files (and optional global `~/.bmad/` layers).

## Choose the file by scope

| Scope | Where it goes | Committed |
|---|---|---|
| Every session, even outside BMad skills | `{project-root}/AGENTS.md` (keep short and verified) | Yes |
| Shared central paths or setup answers | `_bmad/config.toml` or `_bmad/custom/config.toml` | Yes |
| Every workflow one agent runs | `_bmad/custom/<agent-skill>.toml` via `bmad-customize` | Yes |
| One workflow skill | `_bmad/custom/<workflow-skill>.toml` via `bmad-customize` | Yes |
| Personal overrides / experiments | `_bmad/custom/<skill>.user.toml` (or `~/.bmad/custom/`) | No |
| Shared document templates / extensions | `_bmad/custom/facilitate-templates/` or `_bmad/custom/ingest-templates/` | Yes |
| Shared team knowledge & external sources | `_bmad/custom/knowledge/*.md` (`~/.bmad/knowledge/` personal) or `[[knowledge.sources]]` in `_bmad/custom/config.toml` | Yes |

## What teams configure most often

- **Standing facts (`persistent_facts`):** Short rules or pointers to existing standards docs (prefer linking a living standards doc over copying it).
- **Required tools & MCPs:** Name exact tools and when to call them.
- **Completion hooks (`on_complete`):** Post-run actions (e.g., publishing to a wiki or tracker); ask before any team-visible write.
- **Templates & extensions:** Extend shipped templates with `extends: <id>` in `_bmad/custom/facilitate-templates/` so upstream updates still arrive.
- **Weekly baseline promotion:** Let engineers experiment in `.user.toml` files and review weekly to promote proven rules into committed `_bmad/custom/<skill>.toml` files.
