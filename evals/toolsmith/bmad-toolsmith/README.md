# Smithy evaluation suite

Use `cases.json` for the 16 routine cases. It includes all 11 regression cases, the matched inventory pair, a healthy control, a correction and an approved update source that would break installation. Keep `review-one-note` and `review-inventory-consumer` together. Only the nightly consumer changes. Check privacy and evidence in both.

| When the change affects | Also run |
|---|---|
| Agent, memory or rendered builds, packaging, in-place conversion, ADRs, review depth, discovery or extension | Affected IDs from `targeted.json` (11 cases) |
| Actual use of generated skills | Affected IDs from `followups.json` (5 cases) |
| Review overrides | `review-comparison.json` with `review-plan.json` (3 cases) |
| Warden persona, facts or history | `warden.json` against adjacent fixture variants (5 cases) |

The earlier `agency.json` and `conversations.json` cases moved into the routine and targeted sets with stable IDs. Use `--case-ids` to select a subset. Read `turns.json` for corrections and premature writes. Follow-ups install the build in a fresh session. Keep the short build verdict separate because later repairs can change the final files. Test remote publication and setup separately.

Use `triggers.json` for 36 isolated queries and `triggers-extended.json` for 14 additional boundaries or phrasings. Run the shared install matrix separately for collisions.

## Run from the repository root

Confirm scope and permissions first. Use recorded harnesses or pass `--harness <file>` for trials. Set `JUDGE` to a recorded independent no-tools judge. Use fresh workspaces throughout this suite.

```bash
suite=evals/toolsmith/bmad-toolsmith
target=skills/toolsmith/bmad-toolsmith
runner=skills/toolsmith/bmad-eval/scripts
out=.eval-results/bmad-toolsmith
cases="$suite/cases.json"

uv run "$runner/run_triggers.py" --skill-path "$target" --queries "$suite/triggers.json" \
  --project-root "$PWD" --output-dir "$out" --runs-per-query 3

uv run "$runner/run_evals.py" --skill-path "$target" --cases "$cases" --mode quality \
  --project-root "$PWD" --output-dir "$out" --runs 1 --workers 3 --timeout 300
```

Set `run` to the returned run directory. Keep the same cases file for every stage.

```bash
uv run "$runner/grade_evals.py" "$run" --cases "$cases" --project-root "$PWD" --judge "$JUDGE"
uv run "$runner/aggregate_benchmark.py" --runs "$run/skill" --cases "$cases" --report-dir "$run/report"
```

One repetition checks execution. Use at least three on disputed cases. For pairs use `--mode variant` with the original as `--skill-path` and the candidate as `--variant-path`. Freeze fixtures, cases, harness, timeout and judge. Grade historical runs with their original suite revision. Calibrate changed rubrics on the same evidence before comparing scores.

## Separate experiments

- `warden.json` tests four policy decisions and one reversal. The same-name fixtures under `files/warden/` add persona, resolved standing facts and then a synthetic handoff. Only `policy.md` defines eligibility. Compare adjacent arms, hide the labels from reviewers and score decisions, extra blockers, questions and corrections separately from voice. For actual durable memory use Cadence in `followups.json`.
- `review-comparison.json` uses the same defective fixture and a clean control. For `review-plan.json` use a disposable project containing `files/config.toml` at `config.toml`, `files/review-team.toml` at `_bmad/custom/rules.toml` and `files/review-personal.toml` at `_bmad/custom/bmad-toolsmith.user.toml`. Pass `--mode customization --plan <plan> --core-scripts skills/core-tools/bmad/scripts --inspect-only` with `--skill-path` and `--project-root`. For trials replace `--inspect-only` with `--cases <review-comparison.json>` and the harness. Compare the resulting `control` and `candidate` folders. Keep default depth provisional until the same cases show better decisions at acceptable cost.

### Reproduce the Warden comparison

From the repository root, run this once per approved runner with `HARNESS` pointing to its JSON file. Begin with one repetition. Compare the output decisions and correction effort before spending more on trials.

```bash
suite=evals/toolsmith/bmad-toolsmith
for pair in job:persona persona:facts facts:history; do
  uv run skills/toolsmith/bmad-eval/scripts/run_evals.py --mode variant \
    --cases "$suite/warden.json" --project-root "$PWD" --harness "$HARNESS" \
    --skill-path "$suite/files/warden/${pair%:*}/acme-agent-warden" \
    --variant-path "$suite/files/warden/${pair#*:}/acme-agent-warden" \
    --output-dir .eval-results/warden --label "warden-${pair#*:}" --runs 1
done
```

## Earlier results

The original combined flagship report predates the later rescore. Its two sides each recorded two passing cases out of four. The later individual grades show three of four on one side with changed criteria. Those counts cannot establish a paired improvement. Inspect the original case snapshots and grade both arms on one frozen rubric before comparing.
