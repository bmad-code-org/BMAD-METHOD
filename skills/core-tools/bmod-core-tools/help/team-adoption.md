---
title: "Team Adoption and Shared Rules"
when: "Team _bmad/custom/, rules.toml, AGENTS.md, hooks, .user.toml, polyrepo, worktrees, standalone, skill placement"
tags: [language, team, adoption, customization, config, rules, baseline, overrides, user-toml, polyrepo, workspace, standalone, worktree]
related: [bmad-customize/customization, bmad-facilitate/facilitate]
---

# Team Adoption and Shared Rules

If a dependency needs a newer release, check its pin and scope first. An ordinary update keeps the pin. Choose whether to keep it or move to a compatible tag.

After an upgrade, the BMad Agent introduces language preferences once per user on this machine if either choice is unset. Skipping the offer leaves all settings unchanged. You can ask to set either language later.

Share `core.document_output_language` in `_bmad/custom/config.toml`. Personal overrides belong in `config.user.toml` beside it. An override stays personal even when its value matches the team setting. Keep `core.communication_language` personal or leave it to the tool. Without Core, supply preferences in personal instructions. A document translation leaves chat unchanged. Preserve frontmatter keys at every depth, machine values and headings used by scripts.

Teams share conventions through committed files under `{project-root}/_bmad/custom/` and short rules in `AGENTS.md`, while individuals keep personal preferences in gitignored `*.user.toml` files.

Each person can ask BMad to remember how they like to work across modules in this installation. A private `working_preferences` note in `[core]` of `config.user.toml` guides the first response, order of work and collaboration. A one-off request takes precedence for that task. Shared requirements still apply.

## Choose the file by scope

| Scope | Where it goes | Committed |
|---|---|---|
| Every session, even outside BMad skills | `{project-root}/AGENTS.md` (keep short and verified) | Yes |
| Central defaults or module settings | `_bmad/config.toml` (`bmad`) or `_bmad/custom/config.toml` (`bmad-customize`) | Yes |
| Cross-skill shared rules by glob | `_bmad/custom/rules.toml` via `bmad-customize` | Yes |
| Every workflow one agent runs | `_bmad/custom/<agent-skill>.toml` via `bmad-customize` | Yes |
| One workflow skill | `_bmad/custom/<workflow-skill>.toml` via `bmad-customize` | Yes |
| Personal rules, overrides, or central settings | `_bmad/custom/rules.user.toml`, `<skill>.user.toml`, or `config.user.toml` | No |
| Shared document templates / extensions | `_bmad/custom/facilitate-templates/` | Yes |
| Team knowledge & external sources | `_bmad/custom/knowledge/*.md` or `[core.knowledge_sources.<id>]` in `_bmad/custom/config.toml` | Yes (`config.user.toml`: No) |

## What teams configure most often

- **Shared rules (`rules.toml`):** Apply `persistent_facts`, `activation_steps_prepend`, or `on_complete` across matching `bmad-*` skills in one file without duplicating overrides.
- **Standing facts (`persistent_facts`):** Short rules or `file:` pointers to living team docs.
- **Required tools & MCPs:** Name exact tools and when to consult them, or register `[core.knowledge_sources.<id>]` / `[core.artifact_destinations.<id>]`.
- **Completion hooks (`on_complete`):** Post-run actions such as publishing after explicit confirmation.
- **Templates & extensions:** Extend shipped templates with `extends: <id>` in `_bmad/custom/facilitate-templates/` so upstream updates still arrive.
- **Weekly baseline promotion:** Experiment in `.user.toml` files and promote proven rules into committed team `.toml` files.

## Workspace and multi-repo layouts

Choose how `_bmad/` maps to your repositories; installed skills can live in any project or global tool folder independently:

- **Single repo:** Put `_bmad/` in the repository root.
- **Shared-parent polyrepo:** Put workspace `_bmad/` in the parent folder above sibling repos so every repo inherits team/personal config and output folders, while an individual repo may still keep its own `_bmad/` layered on top.
- **Scattered polyrepo:** When repos sit in separate folders without a common `_bmad/` parent, run `git config bmad.workspace <path-to-workspace>` inside each repo so local git config points to the shared workspace `_bmad/`.
- **Out-of-tree worktrees:** Linked git worktrees automatically resolve their main checkout's `_bmad/` via git `commondir` (and fall back read-only to main-checkout `*.user.toml` files).
- **Standalone opt-out:** Set `core.standalone = true` in a repo's `_bmad/config.toml`, `_bmad/custom/config.toml`, or `config.user.toml` (or pass `--no-workspace`) to block outer workspace inheritance cleanly.
- **Harness skill placement:** Harnesses that stop skill discovery at `.git` (such as Antigravity) will not load skills placed only above sibling repos; install skills user-globally or inside each repo instead, separate from `_bmad/`.
