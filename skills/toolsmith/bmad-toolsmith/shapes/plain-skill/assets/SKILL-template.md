---
name: {name}
description: '{description}'
---
# {title}

{Keep the next two paragraphs for conversational skills with customization.}

Start each conversational reply and progress update, including the first, with `{workflow.icon}` once followed by a space. Place it immediately after the speaking persona’s icon. Show only the foreground workflow, switching at handoff and restoring it on return.

Omit empty icons and honor requests for no icons. Separate text labels with spaces. Keep prefixes out of artifacts, code, quotes, internal returns, headless runs and exact or machine-readable output.

{What result does the consumer need? Supply only the knowledge and limits that change the work.}

## On activation

{Omit this entire section unless the job uses these paths or settings. Keep only the calls it needs.}

- `{project-root}` is the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder; bare paths (`references/<topic>.md`) resolve from `{skill-root}`.
- If a `_bmad/scripts/` script is missing, offer the `bmad` skill's setup (installing `bmad` first if needed{, the way `{skill-root}/bmod.toml` says this skill was installed: keep only with `bmod.toml`}), then retry.

1. Config: `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative`. {Add `--key modules.<code>.<key>` for each module key read.}
2. Customization: `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`. On other failures, report the gap. Pause writes or decisions that depend on missing settings. Run `{workflow.activation_steps_prepend}`, hold `{workflow.persistent_facts}` (`file:` entries are paths/globs under `{project-root}` to read), then run `{workflow.activation_steps_append}`.

- Output: `{workflow.{type}_output_path}/{workflow.run_folder_pattern}/{workflow.run_folder_pattern}.md` (drop `/{active_initiative}` when unset; `{slug}` in kebab-case). {Without `customize.toml`: `{output_folder}/{active_initiative}/{type}-{slug}/{type}-{slug}.md`.}

## {body}

{Outcomes and reasons; exact procedure only where mistakes cost something. Name each reference only at its branch: "read `references/<topic>.md` fully and follow it". Run `{workflow.on_complete}` last when using `customize.toml`. For user-changeable keys, add one line: "To change <what>, invoke `bmad-customize` naming `workflow.<key>`."}
