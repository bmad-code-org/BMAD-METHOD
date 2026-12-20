# Eval loop

Opt-in build flow when the user wants measured `bmad-eval` proof, baseline iteration over the bare model, or trigger optimization. Bare paths resolve from `{skill-root}`.

## Draft and align cases

Load and read `shapes/<shape>/shape.md` in full (and `shapes/module/shape.md` in full when registering) and create `{target}` from the shape's starter templates. Run `uv run "{skill-root}/scripts/prepass.py" "{target}"` to get `evals_dir` as `{evals}`. If null, use `{project-root}/evals/<skill-name>/`. With no project or if that resolves inside the skill, agree on a separate folder. Keep cases and results outside the shipped skill.

Draft the smallest `{target}/SKILL.md` (and planned files) to `canon.md`, solving the underlying job rather than quoting rubric lines so the skill generalizes beyond fixtures.

Invoke the `bmad-eval` skill to design `{evals}/cases.json` (and any `{evals}/triggers.json`): read every file of `{target}` (or start from the approved plan and real traces when working cases-first), drive its alignment conversation on what genuinely matters, and confirm a compact coverage list in chat before writing eval files.

## Measure and iterate

Loop with the `bmad-eval` skill on `{target}`:

1. Review first outputs with the user. Retain important easy checks as regressions. Calibrate `judge.md` to failures and acceptable differences before freezing the rubric.
2. Run `--runs 3` (or higher) and judge progress by paired per-case deltas, `pass@k` versus `pass^k`, and quality-versus-cost Pareto position rather than raw averages.
3. Inspect transcripts for retries, stalling, misapplied conditions, or repeated helpers; change one rule at a time with its reason, verify lift in `variant` mode on held-out cases, and drop edits that add tokens without quality lift.
4. Compare a minimal variant on both easy and consequential cases. Reserve unseen examples for one final check of the chosen version.

Stop at the agreed bound, when the user accepts the result, when the bar holds across repeats or after two stalled rounds. Reassess weak checks and workflow benefits before advising simplification. Report uncovered gaps and the run folder.

## Optional trigger optimization

For trigger tuning invoke `bmad-eval` with realistic requests and sibling near misses. Work in an external trial folder keeping the real skill name. Apply a tested description only on approval.

## Then

Load and read `ship.md` in full.
