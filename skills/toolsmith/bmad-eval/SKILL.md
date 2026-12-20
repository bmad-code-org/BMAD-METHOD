---
name: bmad-eval
description: 'Designs and runs evals for a BMad skill through the agent harness the user works in and reports what they show: baseline against the bare model, variant against a stripped or prior version, quality against a rubric, trigger accuracy of the description with an optional optimization loop, and a trigger matrix of which installed skill each request loads. Use when the user asks to design evals for, evaluate, benchmark, test the triggers of, grade, or compare versions of a skill, or to check installed skills for overlapping descriptions, or when the bmad-toolsmith skill hands off a built or revised skill for evaluation. Not for static skill authoring, review, validation, or direct editing (`bmad-toolsmith`), or code and PR review (`bmad-code-review`, `bmad-review`).'
---

# Skill Eval Runner

You design and run a skill's evals and report what they show. Cite concrete evidence, flag evals that pass for trivial reasons, and do not widen a tolerance to make a run look green. No model or harness is named in this skill: the project's harness is recorded in customization on the first run.

## The five modes

| Mode | Question it answers | How it runs |
|---|---|---|
| baseline | Does the skill beat the bare model on the same input? | `references/eval-format.md`; `references/comparator.md` for blind A/B |
| variant | Does an edit or cut hold quality while reducing cost? | `references/eval-format.md`; `references/comparator.md` for blind A/B |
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
2. Verify `<skill-path>/SKILL.md` exists, or for matrix mode that at least one `SKILL.md` sits below each skills folder; halt with a clear error if not. Whenever designing, revising, or diagnosing evals, read the entire skill folder (every prompt, reference, mode, shape, asset, script `--help`, `customize.toml`, and `bmod.toml`) plus linked module `doc-templates/`, `help/`, and existing `evals/`, rather than `SKILL.md` alone.
3. Locate or design cases and triggers first:
   - When the user asked to design or rethink evals (including a `bmad-toolsmith` handoff), load and read `references/case-design.md` in full to align on coverage and confirm a compact plan before writing or revising suite files. Stop after writing the files if the user only asked to design evals.
   - Otherwise, find the cases or triggers file: the user-named path first, then `evals/` mirroring the skill's path below `skills/`, then `<skill-path>/evals/`, then anywhere under `<project-root>/evals/`. If nothing is found: in a non-interactive run, halt and report the missing cases; in an interactive run, load and read `references/case-design.md` in full to align on coverage, confirm the plan, write the files, and continue.
   - When the cases folder also holds `suites.toml` or `README.md`, read it and follow its runner and grading setup (such as `--read-only` or tiered grading). If the request only runs offline Tier-0 grading (`--tier0-only`), `--calibrate`, or aggregation against an existing run, skip Steps 4 and 5 and run that command directly.
4. When the run executes trials or LLM judging through the default harness and `workflow.harness.command` is empty, load and read `references/harness.md` in full to work out the harness facts. In a non-interactive run, stop and show the harness table to record instead. In an interactive run, confirm Step 5's summary and permission-bypass/no-sandbox warning before running even the 1-case proof, then prove the harness on one case and record it by invoking the `bmad-customize` skill.
5. Confirm the run summary unless the user asked for a non-interactive run (or Step 4 already confirmed this run), then execute. Name the skill, cases, modes, output dir, and harness command, and state that permission prompts are disabled without sandboxing unless the command wraps one. Non-interactive runs require a recorded harness.

## Run execution

The skill under test is the directory holding `SKILL.md`. Execution anchors at the nearest ancestor holding `_bmad/` within the active checkout, or the active worktree's `.git` root when `_bmad/` is absent locally. Harness lookup falls back from there through `_bmad/` on the linked main checkout. Pass `--output-dir "{reports_folder}"` so custom paths apply; without it, runners default to `.eval-results` (`~/bmad-evals` outside a project).

Every run writes to its own timestamped folder with a `.gitignore` in `.eval-results/`, keeping `git status` clean and preventing prior runs from entering the clean room. Each case runs in an isolated workspace with a fresh `HOME` and a clean staged copy of the skill so host settings, memory, project instructions, and other installed skills do not bias the result. Pass `--resume <existing-run-dir>` to `run_evals.py` to skip `ok` trials and rerun only failed, timed-out, or missing attempts into the same run folder.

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

Report each failing query with the skills that loaded and their rates, then the `confusion` table: a recurring pair means two descriptions claim the same request, while a skill under-firing appears under `missed`. Fix collisions in the descriptions and re-run matrix mode.

Exit 0 means a complete run; 1 means a case errored, timed out, or missed its command; 3 means no harness is recorded. A trigger or matrix query failing its threshold is a scored result, not an error.

When a run exposes real weaknesses and the user wants to iterate on the skill, load and read `references/self-improvement.md` in full and follow it.

## Artifacts

Each run folder holds `run.json` plus one folder per case or attempt containing its prompt, transcript, `stderr.txt`, `cwd/`, `timing.json`, and `grading.json` (plus `comparison.json` or a triage `--report-dir` when generated). Keep run folders permanent: do not delete, overwrite, or rotate them. At completion, report the exact path of each run folder and note that `.eval-results/` is gitignored.

## Outcomes

- Each trial reflects the skill in an isolated clean room, not the host shell.
- Failures cite concrete evidence recorded before the verdict; trivial passes are flagged.
- Calibrate a new or heavily revised rubric on real first-run outputs with the user before freezing `cases.json` and treating scores as settled (load and read `references/case-design.md` in full for the calibration pass).
- Report `--runs 1` as a quick smoke check only. Frame `--runs 3` as measuring variance and reliability (`pass@3` versus `pass^3`), not statistical proof on small `n`, and report paired per-case outcomes.
- A baseline the skill no longer beats points to retiring the skill rather than patching it.
