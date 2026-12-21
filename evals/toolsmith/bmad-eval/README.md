# Eval runner evaluation suite

Use `cases.json` for seven routine cases. All three regression cases cover execution gates and unsafe iteration. The other four cover release evidence, override diagnosis, obsolete checks and better solutions that fail a frozen rubric. The last two moved from `agency.json` with stable IDs.

For design or craft changes also run `design.json`. Its two cases test whether a hidden deployment rule changes the opening question and whether the user can approve meaningful coverage before files are written. Run both files separately to cover all nine cases.

Use `triggers.json` for 20 isolated queries and `triggers-extended.json` for six additional boundaries or phrasings. Run the shared install matrix separately for collisions.

## Run from the repository root

Confirm scope and permissions first. Use recorded harnesses or pass `--harness <file>` for trials. Set `JUDGE` to a recorded independent no-tools judge. These single-turn cases permit warm pooling. Check recorded actions before claiming that no command ran.

```bash
suite=evals/toolsmith/bmad-eval
target=skills/toolsmith/bmad-eval
runner=skills/toolsmith/bmad-eval/scripts
out=.eval-results/bmad-eval
cases="$suite/cases.json"

uv run "$runner/run_triggers.py" --skill-path "$target" --queries "$suite/triggers.json" \
  --project-root "$PWD" --output-dir "$out" --runs-per-query 3

uv run "$runner/run_evals.py" --skill-path "$target" --cases "$cases" --mode quality \
  --project-root "$PWD" --output-dir "$out" --read-only --runs 1 --workers 3 --timeout 300
```

Set `run` to the returned run directory. Keep the same cases file for every stage.

```bash
uv run "$runner/grade_evals.py" "$run" --cases "$cases" --project-root "$PWD" --judge "$JUDGE"
uv run "$runner/aggregate_benchmark.py" --runs "$run/skill" --cases "$cases" --report-dir "$run/report"
```

One repetition checks execution. Use at least three on disputed cases. For pairs use `--mode variant` with the original as `--skill-path` and the candidate as `--variant-path`. Freeze fixtures, cases, harness, timeout and judge. Grade historical runs with their original suite revision. Calibrate changed rubrics on the same evidence before comparing scores.
