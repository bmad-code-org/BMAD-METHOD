---
name: {name}
description: '{description}'
---
# {title}

{Keep the next paragraph for conversational skills with customization.}

Start chat replies and progress updates with `{workflow.icon}` once after any speaker icon, then a space. Stop at handoff. Skip empty or disabled icons, artifacts, headless runs and exact outputs.

{What result does the consumer need? Supply only the knowledge and limits that change the work.}

## On activation

{For chat or writing, combine configuration and customization. Add `--config-key modules.<code>.<key>` for extra module settings.}

- `{project-root}` is the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder; bare paths (`references/<topic>.md`) resolve from `{skill-root}`.
- If a required helper is missing or outdated, offer the `bmad` skill's setup (installing `bmad` first if needed{, the way `{skill-root}/bmod.toml` says this skill was installed: keep only with `bmod.toml`}), then retry.

If local access is prohibited, use only the conversation. In a configured project, apply the returned guidance, languages and settings before advising. Pass both languages through handoffs.

{Without `customize.toml`, keep the guidance call but omit `--key workflow`, the icon and workflow hooks.}

Run `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key workflow`. On other failures, report the gap. Pause writes or decisions that depend on missing settings. Run `{workflow.activation_steps_prepend}`, hold `{workflow.persistent_facts}` (`file:` entries are paths/globs under `{project-root}` to read), then run `{workflow.activation_steps_append}`.

- Output: `{workflow.{type}_output_path}/{workflow.run_folder_pattern}/{workflow.run_folder_pattern}.md` (drop `/{active_initiative}` when unset; `{slug}` in kebab-case). {Without `customize.toml`: `{output_folder}/{active_initiative}/{type}-{slug}/{type}-{slug}.md`.}

## {body}

{At each write, use document language for prose and labels. Preserve nested frontmatter keys, machine values and required headings. Return to chat language for summaries and choices.}

{Outcomes and reasons; exact procedure only where mistakes cost something. Name each reference only at its branch: "read `references/<topic>.md` fully and follow it". Run `{workflow.on_complete}` last when using `customize.toml`. For user-changeable keys, add one line: "To change <what>, invoke `bmad-customize` naming `workflow.<key>`."}
