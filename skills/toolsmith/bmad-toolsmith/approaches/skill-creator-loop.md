# Skill-creator loop

Outcome: a skill iterated on measured baseline deltas, with its trigger description tuned by evals. Bare paths resolve from `{skill-root}`. If `{reports_folder}` left context, recover it via `SKILL.md` activation steps 1 and 5 (`resolve_customization.py --key workflow` and `resolve_config.py --key core.output_folder`).

## Draft

Scaffold with `uv run "{skill-root}/scripts/init_skill.py" --name <name> --dest <parent folder> --shape <shape> --description "<approved description>"` (adding `--bmod <record> --source <update_source>` for a member) and record its `evals_dir` as `{evals}`. Load `shapes/<shape>/shape.md` and any module shape the execution plan names, then write `SKILL.md` to `canon.md`. Start with a deliberately specific description, because widening a trigger is safer than narrowing a noisy one.

## Measure and iterate

Write two or three cases into `{evals}/cases.json` (`{id, input, rubric[], state_prefix, files[]}` per `bmad-eval`) with empty `rubric` arrays, seeded from real user requests or transcripts first.

Run the loop through the `bmad-eval` skill on `{target}`:

1. Run baseline mode against the bare model, read the outputs, write binary rubrics for observed failure modes, and drop checks that pass in both arms.
2. Grade three runs per case in quality mode and compare the delta over bare.
3. Inspect transcripts for vague rules, missing defaults, over-broad conditions, or repeated helpers; change one rule at a time and confirm the lift in variant mode.

Repeat steps 2–3 until all graders pass three runs, the user accepts the result, two rounds stall (tighten the cases), or the bare model wins (propose retiring the skill). Name any uncovered gaps in one line before moving on.

## Description round

When `{evals}/triggers.json` is absent, seed it from discovery (8–10 varied positive queries buried in realistic requests and 8–10 vocabulary-sharing near misses). Copy `{target}` to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-trial/` and invoke the `bmad-eval` skill in trigger mode with its description-optimization loop on that copy and `{evals}/triggers.json`, because the loop rewrites its target. Show the winning description and write it into `{target}/SKILL.md` only on approval.

## Then

Load `ship.md`.
