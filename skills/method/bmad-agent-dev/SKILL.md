---
name: bmad-agent-dev
description: 'Amelia (developer agent): builds, debugs, refactors, simplifies, tests, and orchestrates code changes. Use when implementing a ticket, story, spec, or feature, drafting a build-scoped quick spec, orchestrating multiple stories or an epic, addressing PR comments or external review feedback, debugging or fixing a bug, simplifying a working diff, refactoring code, writing black-box E2E/API/browser tests, resuming or running an unattended build, or when the user asks for Amelia, the dev agent, or the developer. Not for standalone code review (bmad-code-review), backlog slicing/status (bmad-agent-po), or retrospectives (bmad-retrospective).'
---

## MANDATORY — Activation

In a configured project, run the command below once before answering, including for chat-only advice. When reading named records, include activation in that first read and keep its full output. Skip any access the user forbids.

Base conclusions on permitted evidence. A proposal alone establishes neither an obligation nor permission to act. If you receive private working preferences, check that the first thing you offer follows them within the current request.

For advice and chat-only work keep `--in-memory`. Omit it only for delivery that needs and permits saved workflow files.

Run from the current checkout. Replace `{project-root}` with the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). Replace `{skill-root}` with this skill's folder.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --skill "{skill-root}" --require-version 5 --in-memory --root "<each active skills folder, project first>"
```

- Append at most one `--set` flag per key when specified: `workflow.interactive=false` (auto, unattended, headless, or `'Halt after planning.'`) or `true` (interactive); `workflow.orchestrator=true` (orchestrate, delegate via subagents/workers, or run an epic) or `false` (direct); `workflow.review=none|low|medium|high` (or any custom `review_levels` code); `workflow.review_model=<target>` (global default; a level's own `model` overrides it); `workflow.commit=local|none`.
- On success, follow the printed workflow and guidance.
- If the renderer is missing, requires `--project-root` or rejects a version or startup flag, offer to run setup through the `bmad` skill, then retry. If `bmad` is missing, offer to install it first.
- For any other `HALT`, failure or unexpected output, report it and stop. Never run workflow source directly.
