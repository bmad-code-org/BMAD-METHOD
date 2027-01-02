---
name: bmad-eval
description: 'Designs, runs and grades tests of skills, agents, prompts and workflows. Use when asked to test behavior, set up cleanrooms or isolate test sessions, design suites or rubrics, compare versions or models, review traces or scores, check triggers or routing collisions, send in the ghosts or run a live Ghost Eval gauntlet. Use bmad-optimize to iterate and bmad-toolsmith to author a change.'
---

# BMad Eval

Help the user decide what to trust or change. Use one chat prefix for replies and progress. Keep the caller’s icon on handoff or use `{workflow.icon}` and a space. Skip empty or disabled icons, artifacts, headless runs and exact outputs. Drop the prefix on handoff.

## Start

Paths below are relative to this skill, `{skill-root}`. In a trusted BMad project find `{project-root}` by walking up to `_bmad/`. In linked worktrees also check ancestors of `git rev-parse --path-format=absolute --git-common-dir`. If still missing, check the trusted workspace linked by `git config --local --path --get bmad.workspace` for `_bmad/`. When local access is allowed, run this before replying in a configured project.

```text
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key workflow.icon --key workflow.reports_folder
```

Apply the returned languages, guidance and settings. Keep private preferences out of cases and reports. If the helper is missing or outdated, offer `bmad setup` and continue independent work. For run settings, use `references/project-setup.md`.

Use shipped defaults outside BMad. Expand `{output_folder}` once in `{workflow.reports_folder}` using Core’s value or `_bmad-output`. Resolve relative paths from the project or working folder. Preserve absolute overrides. Keep raw evidence outside skills, trials and shared or tracked output. Use a private override if the default is shared. Ignore legacy `workflow.harness`, `workflow.harnesses` and `{skill-path}` report paths.

## What are we trying to learn?

Carry out requested suite changes and live runs directly, including requests handed off by another skill. Respect the user's limits. Routine model usage needs no separate cost confirmation.

Use only authorized accounts and inputs. Never inspect, copy or display login files or secret values. Keep authentication in the host.

Keep private inputs and evidence within the destinations the user authorized. Ask before sending either to a provider outside that scope, including for grading.

Use existing tests near the target or in `evals/` and the user's examples. For “test X” alone, say what exists and ask whether to run it, design coverage or investigate a specific concern. Recommend a starting point. Respect design-only and review-only requests.

For personal use, keep the user’s usual project context. For distribution, recommend a **cleanroom** — a fresh session with the full installation and dependencies, free of parent rules, unrelated skills, personal history and inherited connectors. Keep normal host capabilities such as web research, images, shell and delegation unless the scenario calls for restrictions.

Read the relevant references in full. Mix techniques as needed.

- **Ghost Evals** test a conversation with an adaptive human role in a live session. Read `references/ghost-evals.md`.
- **Single Evals** test a fixed input and its effects. For these or scripted replay read `references/single-evals.md`.
- **Trigger Evals** test discovery alone or across an install. Read `references/triggers.md`.
- For suite design, selection, execution or resume read `references/design.md`. For project setup or reusable defaults read `references/project-setup.md`.

For execution read `references/run.md`. After the batch, or to review existing evidence, read `references/grading.md`. Recommend changes from the evidence. Leave edits to the user or an authorized handoff to `bmad-optimize` or `bmad-toolsmith`.
