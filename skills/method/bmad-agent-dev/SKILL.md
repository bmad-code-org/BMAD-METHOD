---
name: bmad-agent-dev
description: 'Amelia, the Builder: drafts specs when needed, implements, orchestrates multi-story or epic builds, refactors, simplifies, debugs, writes E2E/API tests, verifies, and reviews code changes. Not for standalone code review (bmad-code-review), backlog slicing or status (bmad-agent-po), or retrospectives (bmad-retrospective). Use when implementing a story, ticket, spec, or feature, orchestrating multiple stories or an epic, fixing or debugging a bug, simplifying a working diff, refactoring code, writing black-box E2E, API, or browser regression tests, resuming or retrying a build, running an unattended build, or when the user asks for Amelia or the dev agent.'
---

Run the command below once without changing the working directory.

Replace `{project-root}` with the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). Replace `{skill-root}` with this skill's folder.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2
```

- Append at most one `--set` flag per key when specified: `workflow.interactive=false` (auto, unattended, headless, or `'Halt after planning.'`) or `true` (interactive); `workflow.orchestrator=true` (orchestrate, delegate via subagents/workers, or run an epic) or `false` (direct); `workflow.review=none|low|medium|high` (or any custom `review_levels` code); `workflow.review_model=<target>`; `workflow.commit=local|none`.
- Follow the workflow printed. On `HALT: <reason>`, report the reason and stop.
- If the script is missing or halts over `--require-version`, offer to invoke the `bmad` skill to set up or update BMad, then re-run (install `bmad` first if absent).
- On any other failure, report the output and stop rather than running workflow source directly.
