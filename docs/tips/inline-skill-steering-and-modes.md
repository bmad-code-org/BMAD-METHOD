---
title: Steer Any Skill Inline with Natural Language and V7 Modes
description: Combine natural-language instructions with deterministic V7 mode keywords on any single run without editing installed skill files.
tags:
  - steering
  - routing
contributor: Brian & Darq
validated: v7.1+
---

You never need to edit an installed skill file to steer a single run. V7 retired legacy `YOLO` mode and replaced it with natural-language inline steering plus explicit per-skill mode keywords:

- `bmad-facilitate` (the adaptive document and coaching engine): choose `freeform`, `fast`, `step-by-step`, or `headless`.
- For `bmad-code-review`, choose `low`, `medium` (default), or `high`. Add `focus on <topic>`, `review_model=<target>`, or `re-review since <sha>`. Combine `headless` (also `-H`, `--headless`, `auto`, or `non-interactive`) with `report-only` for a handoff or `apply` for automatic fixes on your working tree.
- `bmad-agent-dev`: specify capabilities (`BUILD`, `ORCHESTRATE`, `DEBUG`, `REFACTOR`, `SIMPLIFY`, `TEST`), `auto` / `unattended` (`interactive=true|false`), `orchestrate` (`orchestrator=true|false`), `review=none|low|medium|high` (or any custom `review_levels` code), `commit=local|none`, and optional `review_model=<target>` (model name, alias, family, or runtime/CLI target).
- `bmad-party-mode`: pass `--non-interactive` or choose `--mode session`, `--mode subagent`, or `--mode agent-team`.

## Try This in Chat

```text
/bmad-code-review Review ticket 1.2 at high depth. Focus on rounding errors. Headless, report-only.
```

To make a preference sticky across future runs for yourself or your team, tell `bmad-customize` in everyday language (for example, `"Default bmad-agent-dev to low reviews"` or `"Always run uv run pytest in verify_commands"`).

See [Customize BMad](../customize/customize-bmad.md) and [Review a Change](../build/review-a-change.md).
