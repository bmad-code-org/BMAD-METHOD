---
name: bmad-code-review
description: 'Review changes or existing code at low, medium, or high depth for defects, quality and duplication, doc/contract drift, security risks, and test gaps with live-code verification. Use when the user says "run code review", "review this PR", "review this branch", "review this diff", "review these files", "review this result file", "audit this service", "review this codebase", or "review this code". Not for built-in dev review (bmad-agent-dev), guided walkthroughs (bmad-walkthrough), doc review (bmad-review), retrospectives (bmad-retrospective), AGENTS.md setup or audit (bmad-project-context), or codebase agentic-readiness diagnosis (bmad-agent-architect).'
---

Before responding, run this command once. For advice or no-save requests add `--in-memory`. If local access is prohibited, use only the conversation.

Replace `{project-root}` with the nearest folder holding `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). Replace `{skill-root}` with this skill's folder.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 5 --root "<each active skills folder, project first>"
```

- Append at most one `--set` flag per key when specified:
  - `workflow.review=low|medium|high` (or custom `review_levels` code; legacy `quick` maps to `medium`, `thorough` maps to `high`)
  - `workflow.review_model=<target>` (global default; a level's own `model` overrides it)
  - `workflow.interactive=false` when clearly unattended (`non-interactive`, `auto`, `unattended`, `headless`, `-H`, `--headless`, bot, CI job, workflow, or asked not to prompt; omit when in doubt)
  - `workflow.fixes=apply|handoff` (`no-code`, `read-only`, `report`, `report-only`, `just review`, `don't fix`, `don't edit`, or `post to PR` map to `handoff`; `fix`, `apply`, or `patch` map to `apply`; when setting `interactive=false` from an inline prompt keyword or targeting a PR without an explicit fix request or configured pipeline, pass `workflow.fixes=handoff` so ad-hoc runs never edit code unasked)
- Follow the printed workflow and guidance. On `HALT: <reason>`, report the reason and stop.
- If the script is missing or reports an unsupported version or startup flag (including `--known-guidance`), offer to invoke the `bmad` skill to set up or update BMad, then re-run (install `bmad` first if absent).
- On any other failure, report the output and stop rather than running workflow source directly.
