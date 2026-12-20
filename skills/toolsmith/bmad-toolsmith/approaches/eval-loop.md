# Eval loop

Opt-in build flow when the user wants measured `bmad-eval` proof, baseline iteration over the bare model, or trigger optimization. Bare paths resolve from `{skill-root}`.

## Draft and align cases

Load and read `shapes/<shape>/shape.md` in full (and `shapes/module/shape.md` in full when registering) and create `{target}` from the shape's starter templates. Run `uv run "{skill-root}/scripts/prepass.py" "{target}"` to get `evals_dir` as `{evals}` (falling back to `{target}/evals` when `evals_dir` is null).

Draft the smallest `{target}/SKILL.md` (and planned files) to `canon.md`, solving the underlying job rather than quoting rubric lines so the skill generalizes beyond fixtures.

Invoke the `bmad-eval` skill to design `{evals}/cases.json` (and any `{evals}/triggers.json`): read every file of `{target}` (or start from the approved plan and real traces when working cases-first), drive its alignment conversation on what genuinely matters, and confirm a compact coverage list in chat before writing eval files.

## Measure and iterate

Loop with the `bmad-eval` skill on `{target}`:

1. Run the first baseline pass against the bare model and review graded outputs with the user: drop checks the bare model already passes, and calibrate a skill-local `judge.md` from labeled exemplars before freezing `cases.json` for iteration.
2. Run `--runs 3` (or higher) and judge progress by paired per-case deltas, `pass@k` versus `pass^k`, and quality-versus-cost Pareto position rather than raw averages.
3. Inspect transcripts for retries, stalling, misapplied conditions, or repeated helpers; change one rule at a time with its reason, verify lift in `variant` mode on held-out cases, and drop edits that add tokens without quality lift.
4. When a skill grows past ~2,000 tokens or several edits accumulate, run `variant` mode against a stripped minimal version (outcome, hard invariants, and failure-backed rules only) and cut any section that fails to beat both it and the bare model.

Stop when every case clears the bar across repeated runs (graduating saturated capability cases to regression gates), the user accepts the current run, two rounds stall (re-check cases for weak assertions or tidy inputs), or the bare model wins (propose retiring the skill). Name any uncovered gaps in one line and record the passing run folder for the user.

## Optional trigger optimization

When the user wants trigger tuning and `{evals}/triggers.json` is absent, invoke the `bmad-eval` skill to align on real user phrasings and near-miss boundaries before seeding it. Copy `{target}` to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-trial/` (re-resolving `{reports_folder}` via `SKILL.md` activation steps 1 and 5 if absent from context) and run `bmad-eval` trigger description optimization on that copy, because the loop rewrites its target. Show the winning description and apply it to `{target}/SKILL.md` only on approval.

## Then

Load and read `ship.md` in full.
