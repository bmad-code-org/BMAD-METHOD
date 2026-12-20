---
name: acme-diff-audit
description: 'Audits branch diffs against main for schema changes, deleted routes, and missing notes. Use when the user says "audit this branch diff", "check branch for breaking changes", or "verify migration notes before merge".'
---
# Acme Diff Audit

Audit the current branch diff against `main` so a reviewer can spot breaking schema or route changes before merge.

## Setup

- `{project-root}` is the nearest folder containing `_bmad/`. `{skill-root}` is this skill's folder.
- Run `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`.
- When `{workflow.interactive}` is true, pause after listing findings to ask whether to draft missing migration notes.
- When `{workflow.orchestrator}` is true, dispatch a subagent to inspect SQL files separately; otherwise read them directly.
- When `{workflow.enable_magic}` is true, infer extra risk categories beyond schema and route changes.

## Audit

1. Run `uv run "{skill-root}/scripts/git_diff_summary.py" --base main` to list changed files and line counts.
2. Inspect changed SQL migrations for dropped columns or type alterations and changed HTTP handlers for deleted or renamed routes.
3. Report a `PASS`, `WARN`, or `BLOCK` verdict with `file:line` citations and minimum fixes.
