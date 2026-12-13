---
name: bmad-code-review
description: 'Reviews a PR, branch, commit, diff, or built ticket against specs and engineering lenses, verifies findings against callers, and reports or patches real defects. Use when the user says ''run code review'', ''review this PR'', ''review this branch'', or ''review this code''.'
---

Run the command below once without changing the working directory.

Replace `{project-root}` with the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). Replace `{skill-root}` with the absolute path to this skill's folder.

Append `--set` flags when the invocation asks for them:

- `quick`, `thorough`, or `cross-model` review: `--set workflow.review=<value>`
- Non-interactive, CI, bot, or another workflow calling without a human: `--set workflow.presentation=handoff`
- `no-code` or coding-agent handoff block: `--set workflow.fixes=handoff`; `report-only` or read-only: `--set workflow.fixes=report`; auto-apply patches: `--set workflow.fixes=apply`

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2
```

- Follow the workflow the command prints. On `HALT: <reason>`, report the reason and stop.
- If the script is missing or halts over `--require-version`, offer to invoke the `bmad` skill to set up or update BMad, then re-run (install `bmad` first if absent).
- On any other failure, report the output and stop rather than running workflow source directly.
