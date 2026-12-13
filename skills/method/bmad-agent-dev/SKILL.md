---
name: bmad-agent-dev
description: 'Amelia, the Builder: plans, implements, refactors, debugs, verifies, and reviews code changes scaled to risk. Not for standalone code review (bmad-code-review), backlog slicing or status (bmad-agent-po), or retrospectives (bmad-retrospective). Use when implementing a story, ticket, spec, or feature, fixing or debugging a bug, refactoring code, resuming or retrying a build, running an unattended build, or when the user asks for Amelia or the dev agent.'
---

Run the following command exactly once without changing the current working directory.

Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2
```

- When the invocation specifies run parameters, append `--set` flags before running: `auto` / `unattended` / `end-to-end` / `build without asking` / headless / `'Halt after planning.'` -> `--set workflow.mode=auto` (`interactive` -> `--set workflow.mode=interactive`); `max_loops=<n>` or `max <n> loops` -> `--set workflow.max_loops=<n>`; `review=quick|thorough|none` (`skip review` / `no review` -> `none`) -> `--set workflow.review=<value>`.
- The command prints the skill's workflow: follow it. `HALT: <reason>`: report the reason and stop.
- If the script does not exist, or it halts over `--require-version`, BMad is missing or out of date in this project. Offer to set it up using the `bmad` skill, then run the command again. If you do not have the `bmad` skill, offer to install it first.
- On any other output or failure, including `uv` being unavailable, report the command output and stop. Do not run any workflow source directly.
