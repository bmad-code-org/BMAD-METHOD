---
name: bmad-forge-ideas
description: 'Pressure-tests one idea or a set of proposals and records what survives. Use when the user says "forge an idea", "pressure-test these ideas", "stress-test my thinking", "poke holes in this idea", or "harden this idea".'
---

Determine the forging mode from the user's input first (if they have not given an input yet, ask what they want to forge before rendering). When resuming, find the matching session record and use it to determine the mode.

- `--set workflow.mode=single` — one rough idea (or continuing a single-idea session).
- `--set workflow.mode=multi` — a set of ideas, a list, or an input document containing multiple ideas (or continuing a multi-idea session).

Then run the following command exactly once without changing the current working directory.

Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2 --set workflow.mode=<single|multi>
```

- The command prints the skill's workflow: follow it. `HALT: <reason>`: report the reason and stop.
- If the script does not exist, or it halts over `--require-version`, BMad is missing or out of date in this project. Offer to set it up using the `bmad` skill, then run the command again. If you do not have the `bmad` skill, offer to install it first.
- On any other output or failure, including `uv` being unavailable, report the command output and stop. Do not run any workflow source directly.
