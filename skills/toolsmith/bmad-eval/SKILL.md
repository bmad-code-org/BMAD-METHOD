---
name: bmad-eval
description: 'Designs and runs skill evals, grades evidence and compares behavior. Use when asked to test a skill, benchmark a revision, check trigger accuracy or routing collisions, test customizations made with bmad-customize, compare overrides with defaults or diagnose which rule makes a skill worse. Send skill source edits to bmad-toolsmith and approved override changes to bmad-customize.'
---

# Skill Eval Runner

Start chat replies and progress updates with `{workflow.icon}` once after any speaker icon, then a space. Stop at handoff. Skip empty or disabled icons, artifacts, headless runs and exact outputs.

Identify the decision, the target skill or install, and the evidence that could change it. Read each reference in full when its step applies. Paths here resolve from `{skill-root}`, this skill's folder.

## Choose the work

In a trusted project with `_bmad/` and local access, use the following settings before replying. Keep private preferences out of test cases and reports.

```text
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key workflow.icon --key workflow.reports_folder
```

Apply the returned languages and guidance.

- For an override, use `references/customization.md` to inspect the resolved settings locally. Stop if that answers the question.
- For design or revision, follow `references/case-design.md`. Confirm coverage before writing. Use `references/eval-format.md` for schemas, fixtures and conversion. Stop after design when that was the request.
- For existing results, go straight to `references/grading.md`. Tier 0, calibration and aggregation need no harness. Live judges follow the same confirmation procedure as subjects.
- For execution, use the named suite first. Otherwise look under `evals/` mirroring the target's path below `skills/`, then inside the target's `evals/`, then elsewhere under project `evals/`. Read adjacent `README.md` and `suites.toml` when present. If cases are missing, stop non-interactive runs and report the gap. With the user present, follow the design path first.

## Prepare a run

Find `{project-root}` by walking up to `_bmad/`, falling back in linked worktrees to the parent of `git rev-parse --path-format=absolute --git-common-dir` and its ancestors. Use the active checkout and pass `--project-root` explicitly. Run project helpers only in trusted projects. For customization inspection use the Core helpers described in `references/customization.md` and avoid running the subject.

If project helpers are missing or outdated, offer `bmad` setup and retry. Install core first if needed from `github:bmad-code-org/BMAD-METHOD/skills/core-tools`. Expand `{skill-path}` and `{output_folder}` in `workflow.reports_folder`. For a matrix with a skill-relative default or customization output inside the subject, use `{project-root}/.eval-results`. Honor explicit external paths. Standalone runs skip project setup, use `--harness <json>` and default to `~/bmad-evals`.

For approval preview only the chosen command with `uv run "{skill-root}/scripts/eval_common.py" --project-root "{project-root}"`. Pass the selected `--harness <json>` or repeat the preview per `--harness-name <name>`. Leave environment values to the runner. For missing commands read `references/harness.md`, prove one case after confirmation and record through `bmad-customize`. Non-interactive runs require a recorded harness. If missing, show the required table and stop.

Before any live call, including a proof, confirm the target, cases, modes, repetitions, output, commands and cost with the user unless explicitly running non-interactively. Warn that permission prompts are bypassed and there is no sandbox unless the command supplies one. Keep runs private, agree on retention before capturing personal settings and inspect artifacts before sharing.

## Execute

Use document language for reports. Preserve test inputs, grading contracts and machine outputs.

Quality runs the skill. Baseline adds a bare arm without companions. Variant compares two skill folders. Freeze inputs across arms.

```text
uv run "{skill-root}/scripts/run_evals.py" --skill-path <skill> --project-root "{project-root}" --cases <cases.json> \
  --mode quality|baseline|variant [--variant-path <other>] --output-dir "{reports_folder}" \
  [--case-ids A1,B3] [--runs N] [--resume <run-dir>]
```

Use fresh workspaces for writes, conversations and `judge_source`. Only pool non-mutating single questions with `--read-only`. Wait for the writer to finish before resuming or grading. Resume identical inputs, including runner, harness, timeouts, fixtures and skills. Replaced attempts move to `.history/`. Start a new run after changes.

For isolated triggers use `triggers.json` with `{query, should_trigger}`. For a matrix pass every installed skill folder and `evals/suites/<name>/trigger-matrix.json` with `{query, expect, also_ok}`. Use null for no expected skill.

```text
uv run "{skill-root}/scripts/run_triggers.py" --skill-path <skill> --queries <queries> --project-root "{project-root}" --output-dir "{reports_folder}" [--runs-per-query N]
uv run "{skill-root}/scripts/run_matrix.py" --skills <folder> [--skills <folder> ...] --queries <matrix> --project-root "{project-root}" --output-dir "{reports_folder}" [--runs-per-query N]
```

Report failing queries, load rates, unmeasured attempts and matrix `confusion`. Check transcripts and real dispatch before changing descriptions. Use `references/description-optimization.md` for tuning. A threshold miss is a score. Runner exits 1 and 3 indicate incomplete execution and missing harness respectively.

Use `references/grading.md` to grade or compare. Report the run folder, planned, executed, graded and verified counts, missing evidence and disagreements across harnesses. Cite defects and trivial passes. For requested iteration follow `references/self-improvement.md`.
