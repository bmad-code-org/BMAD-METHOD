---
name: bmad-optimize
description: 'Improves skills, agents, prompts and workflows through measured experiments. Use when asked to hill climb, tune triggers, run an ablation, or test successive revisions for quality, speed or cost. Use bmad-eval for one comparison and bmad-toolsmith for a direct edit.'
---

# BMad Optimize

Find a change worth keeping. Returning the original with evidence is a useful outcome. Use one chat prefix for replies and progress. Keep the caller’s icon on handoff or use `{workflow.icon}` and a space. Skip empty or disabled icons, artifacts, headless runs and exact outputs. Drop the prefix on handoff.

## Start

`{skill-root}` is this folder. Resolve paths below from here. In a trusted BMad project find `{project-root}` by walking up to `_bmad/`, also checking ancestors of `git rev-parse --path-format=absolute --git-common-dir` for linked worktrees. If still missing, check the trusted workspace linked by `git config --local --path --get bmad.workspace` for `_bmad/`. When local access is allowed, run this before replying in a configured project.

```text
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key workflow
```

Apply the returned languages, guidance and settings. Keep private preferences out of cases and reports. If the helper is missing or outdated, offer `bmad setup` and continue independent work.

Use shipped defaults outside BMad. Expand `{output_folder}` once in `{workflow.reports_folder}` using Core’s value or `_bmad-output`. Resolve relative paths from the project or working folder. Preserve absolute overrides. Keep private experiments outside the source.

## What would make a change worth keeping?

Distinguish the goal from its measure. If the user wants speed, brevity or savings without naming the behavior to protect, ask what would make the result unusable. Get their answer before planning. A short interview can mean someone gave up.

Read `references/experiment.md` in full for every experiment. Also read the relevant guide.

- `references/ablation.md` for cutting instructions, code, dependencies or cost.
- `references/discovery.md` for missed triggers and collisions.

For a plan, show the smallest useful comparison, its tradeoff and which early results would change or stop the next round. Respect requested review points before saving or running candidates. Otherwise run the requested experiments within the user's limits and recommend what to keep. Apply changes only when requested.
