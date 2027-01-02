---
name: bmad-customize
description: 'Edits overrides, cross-skill rules, central and module settings, and facilitation templates under _bmad/custom/. Use when the user asks to customize BMad, remember or forget a working preference, override a skill, migrate overrides from a deprecated skill, apply a cross-skill rule, change config.toml or config.user.toml, inspect or reset overrides, or extend an existing facilitation template (such as a PRD, deck, or brief). Not for initial setup, installing or updating modules (use bmad), authoring new documents (use bmad-facilitate), or building new skills (use bmad-toolsmith).'
---

# BMad Customize

Start chat replies and progress updates with `{workflow.icon}` once after any speaker icon, then a space. Stop at handoff. Skip empty or disabled icons, artifacts, headless runs and exact outputs.

Translate the user's request into the right file under `{project-root}/_bmad/custom/` using two-way placement: committed team files (`*.toml`, `facilitate-templates/`) or gitignored personal files (`*.user.toml`), never modifying installed skill directories or setup-owned `_bmad/config.toml`. Discover, route, author, confirm, verify.

For chat language, document language and Markdown-only output use central settings, even without a module declaration. When an installed skill's `customize.toml` or module manifest does not expose what the user wants, say so plainly without inventing fields.

## Preflight

In a configured project, apply the guidance, languages and settings from the customization call before replying, including for advice. If local access is prohibited, use only the conversation.

- `{project-root}` is the nearest folder containing `_bmad/`, walking upward from the working directory (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). Confirm the target root with the user before writing if `{project-root}` sits outside the active worktree.
- Missing `{project-root}/_bmad/` -> offer to run the `bmad` skill's setup (installing `bmad` first if absent, the way `{skill-root}/bmod.toml` says this skill was installed), and stop if the user declines.
- Missing `{project-root}/_bmad/scripts/resolve_customization.py` -> proceed, falling back to manual layer inspection in Step 6.
- When the resolver is available, resolve the icon with `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key workflow`.

## Step 1: Routing and classification

Determine the surface and load the matching reference before authoring. A change to a document, even one naming its skill or agent, goes to **Document template**.

- **Personal working preference** (how to help across skills) -> follow [Working preferences](references/central-and-rules.md#working-preferences) and finish there. Confirm a saved change or removal only from the writer’s verified result. A one-time request changes only this conversation.
- **Per-skill override** (specific agent or workflow behavior) -> continue in Steps 2–6 below (`{project-root}/_bmad/custom/<skill>.toml` or `.user.toml`).
- **Cross-skill rule** (same rule across multiple skills or matching a pattern) -> read `references/central-and-rules.md` and author `{project-root}/_bmad/custom/rules.toml` or `rules.user.toml`.
- **Central or module setting** (`[core]` or `[modules.<code>]`) -> read `references/central-and-rules.md` and author `{project-root}/_bmad/custom/config.toml` or `config.user.toml` (never editing setup-owned `_bmad/config.toml`).
- **Document template** (sections, prompts, rubric, or format of a facilitated document) -> read `references/document-templates.md`.
- **Audit / explore** ("what can I customize?" or review active overrides) -> run Discovery below first.

## Step 2: Discovery

```
uv run "{skill-root}/scripts/list_customizable_skills.py" --project-root "{project-root}"
```

Repeat `--extra-root <path>` when skills live in additional folders. Summarize installed `agents`, `workflows`, `modules` (`defaults` and `question_keys`), `rules`, and `central_config` override status, surfacing any `errors[]`.

## Step 3: Choose the per-skill surface

Read the target skill's `customize.toml` and any existing `{project-root}/_bmad/custom/<skill>.toml` or `.user.toml` (plus matching entries in `rules.toml` / `rules.user.toml`) before composing changes.

- **Chat icons** use `agent.icon` for a speaker or `workflow.icon` for an activity. Accept emoji, short labels and `""` to hide the icon. Removing the key restores inheritance.
- **Agent surface** (`[agent]`): persona focus, tone, principles, persistent facts loaded in every capability, menu shortcuts.
- **Workflow surface** (`[workflow]`): output path, template choice, step hooks (`activation_steps_prepend`/`append`), completion hooks (`on_complete`), workflow-specific options.
- **Several specific skills or cross-cutting rules:** prefer `{project-root}/_bmad/custom/rules.toml` (or `.user.toml`) per `references/central-and-rules.md` instead of repeating identical overrides across files.
- **Missing field in `customize.toml`:** state what is unexposed and offer `activation_steps_prepend`/`append` or `persistent_facts`, or suggest `bmad-toolsmith` to build a custom skill.
- **Migrating overrides from a deprecated or renamed skill:** read the replacement skill's `customize.toml`, transfer only matching keys (such as `activation_steps_*`, `persistent_facts`, `on_complete`, or `review`) into `{project-root}/_bmad/custom/<target-skill>.toml` or `.user.toml`, drop retired keys, confirm the diff, and validate in Step 6.

## Step 4: Compose sparse TOML

Write only changed fields so shipped defaults continue arriving on updates.

- **Scalars:** highest layer wins.
- **Tables:** merged recursively by key; open `{}` tables accept custom subkeys.
- **Keyed arrays of tables (`code` or `id`)** replace matching entries in full. Preserve untouched fields in the entry you edit. New keys append.
- **Other arrays (`persistent_facts`, `activation_steps_*`, `principles`):** append in precedence order (`customize.toml` < `rules.toml` < `<skill>.toml` < `rules.user.toml` < `<skill>.user.toml`).

For an existing Party Mode group, start from its full definition, including unavailable member IDs. If the caller has not supplied it, run `uv run "<install-path>/scripts/resolve_party.py" --skill "<install-path>" --project-root "{project-root}" --root "<each active skills folder, project first>" --definition "<id>"` using Party Mode’s install path.

For custom template swaps (`*_template`), offer to copy the shipped template under `{project-root}/_bmad/custom/{skill-name}-{purpose}-template.md` and point the override there.

## Step 5: Team vs personal placement

Confirm placement under `{project-root}/_bmad/custom/` before writing:

- **Team (committed):** `{skill-name}.toml`, `rules.toml`, `config.toml`, `facilitate-templates/`.
- **Personal (gitignored):** `{skill-name}.user.toml`, `rules.user.toml`, `config.user.toml`.

## Step 6: Show, confirm, write, verify

1. Show the full TOML or diff and wait for explicit approval before writing.
2. Create `{project-root}/_bmad/custom/` if absent and write the approved file.
3. Verify schema validation and effective resolved output:
   ```
   uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "<install-path>" --project-root "{project-root}" --check
   uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "<install-path>" --project-root "{project-root}" --key <agent-or-workflow>
   ```
   Fix any `errors[]` or unexpected merge outcome before concluding. When `_bmad/scripts/resolve_customization.py` is unavailable, inspect `<skill>/customize.toml`, matching entries in `rules.toml` and `rules.user.toml`, and `<skill>.toml` / `<skill>.user.toml` (including read-only main-checkout `*.user.toml` fallbacks in a linked worktree when absent locally) manually.
4. Summarize what changed, where the file lives (noting to commit team files), and wait for user acknowledgement.

## When this skill can't help

- **Initial setup, module install/removal, or interactive setup prompts:** invoke the `bmad` skill.
- **Workflow step logic absent from `customize.toml`:** use `bmad-toolsmith` to build a custom skill.
- **Skills without `customize.toml`:** cannot take per-skill TOML overrides (still check central `[modules.<code>]` settings if the module exposes them).

## Complete when

The personal preference writer confirms an explicitly requested change, or the approved override, setting or template passes the matching `--check` with zero errors. Summarize what changed. Give commit guidance only for team files.
