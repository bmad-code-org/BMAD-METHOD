---
name: bmad-build-auto
description: 'Deprecated in favor of bmad-agent-dev (Amelia) in auto mode. Do not auto-select or trigger; use only when explicitly invoked by name (bmad-build-auto).'
---

Before responding, run this command once. For advice or no-save requests add `--in-memory`. If local access is prohibited, use only the conversation.

Run from the current checkout. Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --skill "{skill-root}" --require-version 5 --root "<each active skills folder, project first>"
```

- When the invocation names a route (`oneshot` or `full`), append `--set workflow.route=<value>` to the command.
- When the invocation names a review selection (`none`, `quick`, or `thorough`; "skip review" or "no review" mean `none`), append `--set workflow.review=<value>` to the command.
- On success, follow the printed workflow and guidance.
- If the renderer is missing, requires `--project-root` or rejects a version or startup flag, offer to run setup through the `bmad` skill, then retry. If `bmad` is missing, offer to install it first.
- For any other `HALT`, failure or unexpected output, report it and stop. Never run workflow source directly.
