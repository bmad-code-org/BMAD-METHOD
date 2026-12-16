---
name: {name}
description: '{description}'
---
# {title}

{purpose: one paragraph. The stance the skill acts from, the outcome it produces, who consumes that output, and what must be true of it for them to act. Said once; nothing below restates it.}

## On activation

{Keep only the steps this skill needs. A skill outside BMad keeps none and this section goes.}

- `{project-root}` is the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder; bare paths such as `references/<topic>.md` resolve from `{skill-root}`.
- If a `_bmad/scripts/` script is missing, BMad is not set up here: offer the `bmad` skill's setup, installing `bmad` first if needed{, the way `{skill-root}/bmod.toml` says this skill was installed: keep this clause only when the skill ships a `bmod.toml`}, then retry.

1. Config: `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative`. {Add `--key modules.<code>.<key>` for each module setting this skill reads.}
2. Customization: `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`. On any other failure, use `{skill-root}/customize.toml` as shipped and say the overrides were not applied. Run each entry of `{workflow.activation_steps_prepend}`, hold every entry of `{workflow.persistent_facts}` as fact for the run (`file:` entries are paths or globs under `{project-root}` to read), then run each entry of `{workflow.activation_steps_append}`.

- Output: the document lands at `{workflow.{type}_output_path}/{workflow.run_folder_pattern}/{workflow.run_folder_pattern}.md`, with config values filled in and `/{active_initiative}` dropped when unset. `{slug}` is what the document is about, in kebab-case. {Without `customize.toml`, write the path as `{output_folder}/{active_initiative}/{type}-{slug}/{type}-{slug}.md`.}

## {body}

{What the skill does, as outcomes with their reason. Exact procedure only where a wrong move costs something. Name a reference when its branch is reached, never ahead of it: "read `references/<topic>.md` fully and follow it". A skill with `customize.toml` runs `{workflow.on_complete}` last. When users will change a value it reads, one line: "To change <what>, invoke the `bmad-customize` skill and name `workflow.<key>`."}
