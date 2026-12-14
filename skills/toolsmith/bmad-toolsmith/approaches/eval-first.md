# Eval-first

Outcome: checkable cases exist before the skill does, the skill passes them over the bare model, and the passing run is on record. Bare paths resolve from `{skill-root}`.

## Scaffold

Run `uv run "{skill-root}/scripts/init_skill.py" --name <name> --dest <parent folder> --shape <shape> --description "<approved description>"`, adding `--bmod <record> --source <update_source>` when the execution plan registers it as a member. It refuses an existing folder, so run it before writing cases; use its `evals_dir` output as `{evals}`.

## Cases before the skill

Write `{evals}/cases.json` using `{id, input, rubric[], state_prefix, files[]}` (per the `bmad-eval` skill's eval-format reference; `state_prefix` places a case mid-flow):

- Seed inputs from the user's real requests verbatim where available, because invented inputs come out tidy and homogeneous.
- Write every rubric entry as a binary PASS/FAIL check over output, transcript, or files — never a quality adjective — preferring deterministic checks over model judges.

Show `{evals}/cases.json` and confirm it with the user before drafting, because cases they do not trust prove nothing.

## Smallest skill

Load `shapes/<shape>/shape.md`, plus any module shape named in the execution plan's registration line. Write `SKILL.md` to `canon.md`, solving the underlying task rather than quoting rubric lines verbatim, so the skill generalizes beyond the test fixtures.

## Eval loop

Iterate with the `bmad-eval` skill on `{target}` until a stop condition is reached:

1. Run `bmad-eval` in baseline mode so the skill and bare model receive the same inputs, then grade three runs per case in quality mode and read the delta between arms rather than the with-skill score alone. Drop or sharpen any assertion that passes in both arms.
2. Inspect transcripts alongside scores: repeated retries signal a vague rule (state what to do); stalling between options signals a missing default (name one); misapplied rules need narrower conditions; re-derived helpers belong in scripts.
3. Change one rule at a time with its reason, cut any line whose removal did not move results, and verify the delta via `bmad-eval` variant mode against the prior snapshot.

Stop when every grader passes three runs, the user accepts the current run, two rounds move nothing (re-check cases for weak assertions or tidy inputs), or the skill stays behind the bare model (propose retiring it).

Before leaving, state in one line what the cases omit and whether any assertion passed trivially. Tell the user which run folder holds the passing run (and any remaining failures if stopped early), then load `ship.md`.
