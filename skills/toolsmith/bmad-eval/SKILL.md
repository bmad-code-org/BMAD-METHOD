---
name: bmad-eval
description: 'Designs and runs skill evals, grades evidence and compares behavior. Use when asked to test a skill, benchmark a revision, check trigger accuracy or routing collisions, test customizations made with bmad-customize, compare overrides with defaults or diagnose which rule makes a skill worse. Send skill source edits to bmad-toolsmith and approved override changes to bmad-customize.'
---

# Skill Eval Runner

You design and run a skill's evals and report what they show. Cite concrete evidence, flag evals that pass for trivial reasons, and do not widen a tolerance to make a run look green. No model or harness is named in this skill: the project's harness is recorded in customization on the first run.

## The six modes

| Mode | Question it answers | How it runs |
|---|---|---|
| baseline | Does the skill beat the bare model on the same input? | `references/eval-format.md`; `references/comparator.md` for blind A/B |
| variant | Does an edit or cut hold quality while reducing cost? | `references/eval-format.md`; `references/comparator.md` for blind A/B |
| customization | Which team rule or personal override changes behavior? | `references/customization.md` for local inspection and paired trials |
| quality | Does the output pass deterministic checks and rubric criteria? | `references/eval-format.md`; `references/grader.md` |
| trigger | Does the description fire on right queries and stay quiet on near misses? | the trigger command below; `references/description-optimization.md` to optimize |
| matrix | With every skill of an install staged, does each query load the right skill? | the matrix command below |

Whenever any mode or step names a `references/*.md` file, load and read that file in full before acting on it. For suite schemas, `checks[]`, `rubric[]`, and `evals.json` conversion, load and read `references/eval-format.md` in full.

Cases live in `cases.json` under `evals/` at the repository or project root, mirroring the skill's path under `skills/`, with trigger queries (`{query, should_trigger}`) in `triggers.json` and optional skill-specific taste guidance and contrastive exemplars in `judge.md` beside them so evals never ship with the skill. Cross-skill suites live in `evals/suites/<name>/trigger-matrix.json` as `{query, expect, also_ok}`, where `expect` is the expected skill or null and `also_ok` lists acceptable alternatives.

## On activation

- `{project-root}` is the nearest folder containing `_bmad/`, walking upward from the working directory (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
- `{skill-root}` is this skill's folder; bare paths (such as `references/case-design.md`) resolve from `{skill-root}`.

1. Read config with `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder` and customization with `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`. Absent keys are fine.
   When `_bmad/scripts/` is absent inside a BMad workspace, offer `bmad` setup (installing `bmad` first if needed using `{skill-root}/bmod.toml`'s install source) and re-run. Standalone runs outside a BMad project skip this step, pass `--harness <json>`, and default `{reports_folder}` to `~/bmad-evals`.
   Otherwise substitute `{skill-path}` and `{output_folder}` into `{workflow.reports_folder}` to form `{reports_folder}`; in matrix mode, replace any `{skill-path}` template with `{project-root}/.eval-results` while keeping an explicit custom path. Invoke `bmad-customize` to override `workflow.reports_folder` when changing where eval runs land.
2. Verify the target skill or matrix root. For a customization request load and read `references/customization.md` in full and inspect before designing trials. Stop after inspection when it answers the question. For new suites map the whole skill and linked surfaces. For a targeted diagnosis follow the affected path and its consumers.
3. Locate or design cases and triggers first:
   - When the user asked to design or rethink evals (including a `bmad-toolsmith` handoff), load and read `references/case-design.md` in full to align on coverage and confirm a compact plan before writing or revising suite files. Stop after writing the files if the user only asked to design evals.
   - Otherwise, find the cases or triggers file: the user-named path first, then `evals/` mirroring the skill's path below `skills/`, then `<skill-path>/evals/`, then anywhere under `<project-root>/evals/`. If nothing is found: in a non-interactive run, halt and report the missing cases; in an interactive run, load and read `references/case-design.md` in full to align on coverage, confirm the plan, write the files, and continue.
   - When the cases folder also holds `suites.toml` or `README.md`, read it and follow its runner and grading setup (such as `--read-only` or tiered grading). If the request only runs offline Tier-0 grading (`--tier0-only`), `--calibrate`, or aggregation against an existing run, skip Steps 4 and 5 and run that command directly.
4. When the run executes trials or LLM judging through the default harness and `workflow.harness.command` is empty, load and read `references/harness.md` in full to work out the harness facts. In a non-interactive run, stop and show the harness table to record instead. In an interactive run, confirm Step 5's summary and permission-bypass/no-sandbox warning before running even the 1-case proof, then prove the harness on one case and record it by invoking the `bmad-customize` skill.
5. Confirm the run summary unless the user asked for a non-interactive run (or Step 4 already confirmed this run), then execute. Name the skill, cases, modes, output dir, and harness command, and state that permission prompts are disabled without sandboxing unless the command wraps one. Non-interactive runs require a recorded harness.

## Run execution

Use the active checkout and pass `--project-root` explicitly for linked worktrees. Harness lookup can fall back to the main checkout. Pass `--output-dir "{reports_folder}"` outside the subject for customization trials. Use `{project-root}/.eval-results` there when the configured default points inside the skill.

Each run has a timestamped folder. Fresh workspaces and homes isolate ordinary trials. `--read-only` reuses warm state for single-turn questions. Host access still depends on the CLI. For `--resume` retain the exact recorded inputs, including the harness, timeouts, fixtures, companions and skill. Start a new run after changes.

Runners read customization directly; outside BMad, pass `--harness <json>` with the same keys. To compare tools or models, pass `--harness-name <name>` once per entry under `workflow.harnesses`; for any missing entry, load and read `references/harness.md` in full to prove and record it first. Report where harnesses disagree, because a skill or description that passes in one tool can fail in another.

Before grading completed runs, load and read `references/grader.md` in full for Tier-0/Tier-1/Tier-2 rubric grading and `--calibrate`, or `references/comparator.md` in full for `--compare` blind position-swapped pairwise A/B. Run grading with `uv run "{skill-root}/scripts/grade_evals.py"` (auto-loading `judge.md` beside `--cases` or taking `--judge-guidance`). Aggregate timing and `grading.json` metrics (`pass_at_k`, `pass_pow_k`, Wilson 95% CI, paired per-case deltas, Pareto quality-vs-cost, and `--report-dir <dir>` for static `index.html` and `scoreboard.md`) with `uv run "{skill-root}/scripts/aggregate_benchmark.py"`.

Trigger:

```text
uv run "{skill-root}/scripts/run_triggers.py" \
  --skill-path <skill> --queries <queries-file> --output-dir "{reports_folder}" \
  [--runs-per-query N]
```

Matrix, passing every folder holding the install's skills:

```text
uv run "{skill-root}/scripts/run_matrix.py" \
  --skills <folder> [--skills <folder> ...] --queries <trigger-matrix.json> --output-dir "{reports_folder}" \
  [--runs-per-query N]
```

Report each failing query with the skills that loaded and their rates, then the `confusion` table: a recurring pair means two descriptions claim the same request, while a skill under-firing appears under `missed`. Check the transcript for missing fixtures or an unreported load before proposing a description change and retesting.

Exit 0 means a complete run; 1 means a case errored, timed out, or missed its command; 3 means no harness is recorded. A trigger or matrix query failing its threshold is a scored result, not an error.

When a run exposes real weaknesses and the user wants to iterate on the skill, load and read `references/self-improvement.md` in full and follow it.

## Artifacts

Treat run folders as private. Agree on retention before capturing personal settings. Report the folder, planned and verified counts, missing evidence, matched pairs and any unknown usage. Inspect artifacts before sharing. Preserve earlier grading revisions while retaining the run.

## Outcomes

- Distinguish staged, executed, graded and verified work. Recheck missing evidence before deciding.
- Failures cite concrete evidence recorded before the verdict; trivial passes are flagged.
- Calibrate a new or heavily revised rubric on real first-run outputs with the user before freezing `cases.json` and treating scores as settled (load and read `references/case-design.md` in full for the calibration pass).
- Report `--runs 1` as a quick smoke check only. Frame `--runs 3` as measuring variance and reliability (`pass@3` versus `pass^3`), not statistical proof on small `n`, and report paired per-case outcomes.
- Separate task success from integration benefits. On a tie check user effort, exceptions and downstream consumers before recommending the simpler option.
