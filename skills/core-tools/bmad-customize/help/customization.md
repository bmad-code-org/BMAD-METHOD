---
title: "Customization Layers and Merge Rules"
when: "_bmad/custom/ & ~/.bmad/ overrides, merge rules, reset"
tags: [customize, customization, overrides, toml, config, user-toml, reset, prose, ai-slop, tone, voice, llm-writing]
related: [core-tools/team-adoption, bmad-facilitate/facilitate]
---

# How Customization Works

Skills with a `customize.toml` expose safe override fields under `{project-root}/_bmad/custom/` (and optional personal global layers under `~/.bmad/custom/`) so shipped skill files never need editing.

## Precedence (highest wins)

1. `{project-root}/_bmad/custom/<skill>.user.toml` — personal overrides (gitignored)
2. `{project-root}/_bmad/custom/<skill>.toml` — team overrides (committed)
3. `~/.bmad/custom/<skill>.toml` & `~/.bmad/custom/patterns.toml` — optional global user layers (when present)
4. `<skill>/customize.toml` — shipped defaults

Central config merges across `_bmad/custom/config.user.toml` > `_bmad/custom/config.toml` > `_bmad/config.toml` > `~/.bmad/config.toml`. Edit central config by hand (`bmad-customize` edits skill overrides, templates, and pattern rules).

## Merge rules & limits

| Value shape | Merge behavior |
|---|---|
| Scalar | Higher layer wins. |
| Table | Merged key by key. |
| Array of tables keyed by `code` or `id` | Matching key replaces that entry; new keys append. |
| Other arrays (`persistent_facts`, steps) | Appended in order (lower layer → higher layer). |

- Never invent fields absent from `customize.toml` and never copy the whole `customize.toml` (that blocks future shipped defaults).
- On agents, `agent.name` and `agent.title` are metadata; overriding them is a no-op. Use `activation_steps_prepend`, `activation_steps_append`, or `persistent_facts` to steer behavior.

## Troubleshooting & resetting

- Verify merged output with `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "<dir>" --project-root "{project-root}"` or `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}"`.
- Common causes when ignored: wrong filename, TOML syntax error, field under wrong table (`[agent]` vs `[workflow]`), personal `.user.toml` shadowing team file, or `uv` unavailable.
- Delete the field or file under `_bmad/custom/` (and remove `~/.bmad/custom/<skill>.toml` if set globally) to revert to shipped defaults.

## Improving prose & removing AI-sounding tone

- Set global writing, voice, and banned-phrase rules across every document or skill via `_bmad/custom/<skill>.toml` (`persistent_facts`, agent personality/style rules, or custom prompt instructions) and `bmad-customize` template or pattern rules.
- Keep universal house style rules in `AGENTS.md`, or add on-demand team references in `_bmad/custom/knowledge/*.md` (retrieved by agents that query `knowledge.py`).
