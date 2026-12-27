---
name: bmad-build-auto
description: 'Deprecated in favor of bmad-agent-dev (Amelia) in auto mode. Do not auto-select or trigger; use only when explicitly invoked by name (bmad-build-auto).'
---

Before responding, run this command once. For advice or no-save requests add `--in-memory`. If local access is prohibited, use only the conversation.

Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 5 --root "<each active skills folder, project first>"
```

- When the invocation names a route (`oneshot` or `full`), append `--set workflow.route=<value>` to the command.
- When the invocation names a review selection (`none`, `quick`, or `thorough`; "skip review" or "no review" mean `none`), append `--set workflow.review=<value>` to the command.
- Follow the printed workflow and guidance. `HALT: <reason>`: report the reason and stop.
- If the script does not exist, or it reports an unsupported version or startup flag (including `--in-memory` or `--known-guidance`), BMad is missing or out of date in this project. Offer to set it up using the `bmad` skill, then run the command again. If you do not have the `bmad` skill, offer to install it first.
- On any other output or failure, including `uv` being unavailable, report the command output and stop. Do not run any workflow source directly.
