---
name: bmad-build-auto
description: 'Deprecated: compatibility alias for bmad-agent-dev (Amelia) in auto mode. Do not select for natural-language unattended build requests — route those to bmad-agent-dev. Use when explicitly invoked by name (bmad-build-auto) by a user, orchestrator, or wrapper skill.'
---

Run the command below once without changing the working directory.

Replace `{project-root}` with the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). Replace `{skill-root}` with this skill's folder.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2
```

- Append at most one `--set` flag per key when specified: `workflow.mode=interactive` or `auto` (unattended, headless, or `'Halt after planning.'`); `workflow.max_loops=<n>`; `workflow.review=quick|thorough|none|auto`.
- Follow the workflow printed. On `HALT: <reason>`, report the reason and stop.
- If the script is missing or halts over `--require-version`, offer to run the `bmad` skill to set up or update BMad, then re-run (install `bmad` first if absent).
- On any other failure, report the output and stop rather than running workflow source directly.
