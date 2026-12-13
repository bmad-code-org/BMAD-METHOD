---
name: bmad-build-auto
description: 'Direct autonomous build workflow. Upgraded and integrated into bmad-agent-dev (Amelia) in auto mode, where all dev capabilities live.'
disable-model-invocation: true
---

Run the following command exactly once without changing the current working directory.

Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2
```

- When the invocation specifies run parameters, append `--set` flags before running: `interactive` -> `--set workflow.mode=interactive` (`auto` / `unattended` / `end-to-end` / `build without asking` / headless / `'Halt after planning.'` -> `--set workflow.mode=auto`); `max_loops=<n>` or `max <n> loops` -> `--set workflow.max_loops=<n>`; `review=quick|thorough|none` (`skip review` / `no review` -> `none`) -> `--set workflow.review=<value>`.
- The command prints the skill's workflow: follow it. `HALT: <reason>`: report the reason and stop.
- If the script does not exist, or it halts over `--require-version`, BMad is missing or out of date in this project. Offer to set it up using the `bmad` skill, then run the command again. If you do not have the `bmad` skill, offer to install it first.
- On any other output or failure, including `uv` being unavailable, report the command output and stop. Do not run any workflow source directly.
