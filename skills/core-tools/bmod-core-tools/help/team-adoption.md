---
title: "Team Adoption and Shared Rules"
when: "Team _bmad/custom/, rules.toml, AGENTS.md, hooks, .user.toml"
tags: [team, adoption, customization, config, rules, baseline, overrides, user-toml]
related: [bmad-customize/customization, bmad-facilitate/facilitate]
---

# Team Adoption and Shared Rules

Teams share conventions through committed files under `{project-root}/_bmad/custom/` and short rules in `AGENTS.md`, while individuals keep personal preferences in gitignored `*.user.toml` files.

## Choose the file by scope

| Scope | Where it goes | Committed |
|---|---|---|
| Every session, even outside BMad skills | `{project-root}/AGENTS.md` (keep short and verified) | Yes |
| Central defaults or module settings | `_bmad/config.toml` (`bmad`) or `_bmad/custom/config.toml` (`bmad-customize`) | Yes |
| Cross-skill shared rules by glob | `_bmad/custom/rules.toml` via `bmad-customize` | Yes |
| Every workflow one agent runs | `_bmad/custom/<agent-skill>.toml` via `bmad-customize` | Yes |
| One workflow skill | `_bmad/custom/<workflow-skill>.toml` via `bmad-customize` | Yes |
| Personal rules, overrides, or central settings | `_bmad/custom/rules.user.toml`, `<skill>.user.toml`, or `config.user.toml` | No |
| Shared document templates / extensions | `_bmad/custom/facilitate-templates/` or `_bmad/custom/ingest-templates/` | Yes |
| Team knowledge & external sources | `_bmad/custom/knowledge/*.md` or `[core.knowledge_sources.<id>]` in `_bmad/custom/config.toml` | Yes (`config.user.toml`: No) |

## What teams configure most often

- **Shared rules (`rules.toml`):** Apply `persistent_facts`, `activation_steps_prepend`, or `on_complete` across matching `bmad-*` skills in one file without duplicating overrides.
- **Standing facts (`persistent_facts`):** Short rules or `file:` pointers to living team docs.
- **Required tools & MCPs:** Name exact tools and when to consult them, or register `[core.knowledge_sources.<id>]` / `[core.artifact_destinations.<id>]`.
- **Completion hooks (`on_complete`):** Post-run actions such as publishing after explicit confirmation.
- **Templates & extensions:** Extend shipped templates with `extends: <id>` in `_bmad/custom/facilitate-templates/` so upstream updates still arrive.
- **Weekly baseline promotion:** Experiment in `.user.toml` files and promote proven rules into committed team `.toml` files.
