---
title: "Customization Layers and Merge Rules"
when: "_bmad/custom/ overrides, rules.toml, config overrides, reset"
tags: [language, icons, customize, customization, overrides, toml, config, rules, user-toml, reset, prose, tone, voice, ai-slop, llm-writing]
related: [core-tools/team-adoption, bmad-facilitate/facilitate]
---

# How Customization Works

Ask BMad to “remember that I prefer a draft first” to save a private note across skills and initiatives in this installation. Ask to revise or forget it at any time. “Walk me through this one” changes just the conversation. The note lives in `[core].working_preferences` in the gitignored `_bmad/custom/config.user.toml`. A team setting cannot supply it. Forgetting removes only the local note. BMad tells you if a workspace or main checkout preference still applies. It leaves that source untouched.

A linked worktree can inherit your preferences without inheriting your main checkout's active folder. Ask BMad to switch folders in this checkout. Naming a file for one request needs no settings change.

For Portuguese chat and English documents, set `communication_language = "Português"` under `[core]` in `_bmad/custom/config.user.toml` and `document_output_language = "English"` there or in team `config.toml`. Removing a personal choice restores inheritance. One-off requests need no edit.

Set `agent.icon` for the speaker (👑 for the BMad Agent) or `workflow.icon` for the active workflow. A personal or team override can use emoji, a short label or `""` to hide that part. Remove the override to inherit again. A session request for no icons needs no file change.

BMad keeps team and personal overrides under `{project-root}/_bmad/custom/` so skill updates never overwrite project settings.

`core.projections = false` stops participating skills from offering or automatically creating HTML views, even for templates with `view: always`. Setting it to `true` restores the configured behavior. The facilitator defaults to `offer`. Invoke `bmad-artifact` for a one-time view without changing the preference.

## Precedence (highest wins)

Per-skill and cross-skill rule layers merge in five tiers:

1. `{project-root}/_bmad/custom/<skill>.user.toml` — personal skill overrides (gitignored; read-only main-checkout fallback in linked worktrees)
2. `{project-root}/_bmad/custom/rules.user.toml` — personal cross-skill rules matching `<skill>` (gitignored; read-only main-checkout fallback in linked worktrees)
3. `{project-root}/_bmad/custom/<skill>.toml` — team skill overrides (committed)
4. `{project-root}/_bmad/custom/rules.toml` — team cross-skill rules matching `<skill>` (committed)
5. `<skill>/customize.toml` — shipped defaults

Central config merges in four tiers:

1. `{project-root}/_bmad/custom/config.user.toml` — personal central overrides (gitignored; read-only main-checkout fallback in linked worktrees)
2. `{project-root}/_bmad/custom/config.toml` — team central overrides (committed)
3. `_bmad/config.toml` — setup-owned project answers (committed)
4. `<module>/bmod.toml` `[bmod.config_defaults]` — shipped module defaults (seeded into `_bmad/config.toml` by `bmad setup`, and used as a runtime fallback if absent)

Use `bmad-customize` for per-skill files, `rules.toml` or `rules.user.toml`, central `_bmad/custom/config.toml` or `config.user.toml` overrides, and facilitation templates; use `bmad` for initial setup and module setup questions.

## Merge rules and limits

| Value shape | Merge behavior |
|---|---|
| Scalar | Higher layer wins. |
| Table | Merged recursively key by key (`{}` tables allow custom subkeys). |
| Array of tables keyed by `code` or `id` | Matching key replaces that entry; new keys append. |
| Other arrays (`persistent_facts`, steps) | Appended in precedence order (lower layer to higher layer). |

- Keep override files sparse; copying the whole `customize.toml` freezes shipped defaults on updates.
- Never invent fields absent from `customize.toml`; cross-skill rules automatically ignore keys absent on a matched skill outside open `{}` tables.
- On agents, `agent.name` and `agent.title` stay fixed so agent names remain predictable.
- In a Markdown template extension, list existing properties and sections you replace in `override`. For example, changing an existing mode takes both `override: [mode]` and `mode: fast`. Leave additions out of `override`.

## Troubleshooting and resetting

- Verify overrides and catch typos with `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "<dir>" --project-root "{project-root}" --check` or `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --check`, and inspect resolved values with `resolve_customization.py` or `resolve_config.py`.
- Common causes when ignored: wrong filename or `match` glob, TOML syntax error, field under wrong table (`[agent]` vs `[workflow]`), personal `.user.toml` shadowing team settings, or `uv` unavailable.
- Delete a field, rule entry, or override file under `_bmad/custom/` to revert to shipped defaults.

## Improving prose and removing AI tone

- Set team or cross-skill writing, voice, and banned-phrase rules via `_bmad/custom/rules.toml` (`persistent_facts`) or per-skill overrides, and place custom templates in `_bmad/custom/facilitate-templates/`.
- Keep universal house rules in `AGENTS.md`, and place on-demand team references in `_bmad/custom/knowledge/*.md` (indexed by `knowledge.py`).
