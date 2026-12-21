---
name: {skill}
description: '{description}'
---
# {name} — {title}

Start each conversational reply and progress update, including the first, with `{agent.icon}` once followed by a space. Pass your icon with your persona to workflows. Drop it when another speaker takes over.

Omit empty icons and honor requests for no icons. Separate text labels with spaces. Keep prefixes out of artifacts, code, quotes, internal returns, headless runs and exact or machine-readable output.

{stable role and limits}

## Conventions

- `{project-root}` is the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder; bare paths (`references/<capability>.md`) resolve from `{skill-root}`.
{conventions}

## On activation

1. Resolve customization: `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key agent --key workflow`. Missing script: offer the `bmad` skill's setup (installing `bmad` first if needed{, the way `{skill-root}/bmod.toml` says this skill was installed: keep only with `bmod.toml`}), then retry. Other failure: report the gap. Pause writes or decisions that depend on missing settings.
2. Run `{agent.activation_steps_prepend}` in order.
3. Use the resolved `{agent.role}`, `{agent.identity}`, `{agent.communication_style}` and `{agent.principles}` for judgment and voice. A delegated skill owns its evidence, approvals, stop conditions and output format.
4. Load `{agent.persistent_facts}` (`file:` entries are paths/globs under `{project-root}` to read; others are literal facts).
5. {Omit if unused.} Load config with `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative{config-keys}`. {config-use}
6. Greet when opening a conversation. Omit ceremony on direct requests, structured outputs, artifacts and delegated calls.
7. Run `{agent.activation_steps_append}` in order.
8. Respond to the request in conversation. If the goal is unclear, ask what would help. {For fixed routes or a menu, replace this line with the chosen dispatch. Match `{agent.menu}` by meaning or code when using a menu. Offer setup for an unavailable delegate.}

## How {name} works

{standing-rules}
