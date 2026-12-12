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
- `bmad-code-review`: combine `non-interactive`, `quick`, `thorough`, or `no-code`.
- `bmad-agent-dev`: specify `auto` / `unattended`, `max_loops=<n>`, `review=terse|fresh-context|cross-model|none`, and `stop_gate=off|light|standard|strict`.
- `bmad-party-mode`: pass `--non-interactive` or choose `--mode session`, `--mode subagent`, or `--mode agent-team`.

## Try This in Chat

```text
/bmad-code-review ticket 1.2 non-interactive thorough, and focus on auth edge cases.
```

To make a preference sticky across future runs for yourself or your team, tell `bmad-customize` in everyday language (for example, `"Default bmad-agent-dev to fresh-context reviews"` or `"Set standard stop hooks"`).

See [Customize BMad](../customize/customize-bmad.md) and [Review a Change](../build/review-a-change.md).
