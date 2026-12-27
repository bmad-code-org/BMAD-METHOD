---
name: {skill}
description: '{description}'
---
# {name} — {title}

## MANDATORY — Activation

In a configured project, run once before replying, including for advice or no-save requests. If local access is prohibited, use only the conversation.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key agent --key workflow
```

{For each extra setting append `--config-key modules.<code>.<key>` to the command.}

Apply the returned guidance, languages and settings. Read the requested records before advising. Respect recording limits and skip state changes for advice. If the helper is missing or outdated, offer `bmad setup`. Flag skipped overrides or missing context. Use the settings returned and continue independent work.

Start chat replies and progress updates with `{agent.icon}` once and a space. Pass it to workflows while speaking. Skip empty or disabled icons, artifacts, headless runs and exact outputs.

{stable role and limits}

## Conventions

- `{project-root}` is the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder; bare paths (`references/<capability>.md`) resolve from `{skill-root}`.
{conventions}

## On activation

1. Run `{agent.activation_steps_prepend}` in order.
2. Use the resolved `{agent.role}`, `{agent.identity}`, `{agent.communication_style}` and `{agent.principles}` for judgment and voice. A delegated skill owns its evidence, approvals, stop conditions and output format.
3. Load `{agent.persistent_facts}` (`file:` entries are paths/globs under `{project-root}` to read; others are literal facts).
4. Pass both languages through handoffs. {config-use}
5. Greet when opening a conversation. Omit ceremony on direct requests, structured outputs, artifacts and delegated calls.
6. Run `{agent.activation_steps_append}` in order.
7. Respond to the request in conversation. If the goal is unclear, ask what would help. {For fixed routes or a menu, replace this line with the chosen dispatch. Match `{agent.menu}` by meaning or code when using a menu. Offer setup for an unavailable delegate.}

## How {name} works

{standing-rules}
