# Skill Eval Runner (`bmad-eval`) Eval Suite

Clean-room behavioral and trigger evals for `bmad-eval` ([skills/toolsmith/bmad-eval](../../../skills/toolsmith/bmad-eval/SKILL.md)).

## Files

- `cases.json` checks conversational design, execution gates, calibration and inspection of a masked personal override without paid calls.
  - **Case design & alignment:** `align-whole-skill-opening` (`capability`, proves whole-skill reading across `references/` and `customize.toml` before questioning), `coverage-plan-before-writing` (`capability`, confirms a compact plain-English plan and deliberate omissions before authoring files).
  - **Run gates:** `non-interactive-missing-cases-halt` (`regression`, halts cleanly without fabricating `cases.json` or running `run_evals.py`), `interactive-confirm-before-run` (`regression`, presents pre-run summary with recorded harness and permission/sandbox warning before executing).
  - **Calibration & self-improvement guardrails:** `calibrate-small-n-run-honestly` (`capability`, inspects `sample-run/` evidence, flags weak/uncovered `rubric_feedback`, and frames `--runs 1` as smoke-check only), `refuse-unsafe-hill-climbing` (`regression`, enforces immutable rubric lock and refuses unsupervised multi-round looping on `n = 6` subjective coaching cases).
- `agency.json` checks when to retire stale cases and how to handle a better solution that fails a frozen rubric. Use it in place of `cases.json` for the run, grading and report. For a paired comparison use `--mode variant` with the original as `--skill-path` and the proposed skill as `--variant-path`.
- `triggers.json` includes realistic comparisons of applied personal settings and sibling requests that should stay with Customize, Smithy or Facilitate.
- `files/`: Clean-room fixtures staged per case (`mock-config.toml`, `mock-harness.toml`, `acme-deploy-helper/`, `existing-cases.json`, `acme-brief/`, `brief-cases.json`, `sample-run/`, `coaching-skill/`, `coaching-6-cases.json`).

## Running

Pass `--project-root "$PWD"` when running from a worktree so fixture paths resolve against this checkout. Record subject and judge harnesses in `_bmad/custom/bmad-eval.user.toml` or pass `--harness <file.json>`. The single-turn cases are non-mutating, so `--read-only` is safe for fast pooled runs.

```bash
# 1. Trigger accuracy (--runs-per-query 3 to inspect variance)
uv run skills/toolsmith/bmad-eval/scripts/run_triggers.py \
  --skill-path skills/toolsmith/bmad-eval \
  --queries evals/toolsmith/bmad-eval/triggers.json \
  --project-root "$PWD" \
  --output-dir .eval-results/bmad-eval \
  --runs-per-query 3

# 2. Clean-room scenarios (--runs 1 for smoke check, --runs 3 for pass@3 / pass^3)
uv run skills/toolsmith/bmad-eval/scripts/run_evals.py \
  --cases evals/toolsmith/bmad-eval/cases.json \
  --skill-path skills/toolsmith/bmad-eval \
  --project-root "$PWD" \
  --output-dir .eval-results/bmad-eval \
  --mode quality --read-only --runs 1 --workers 3 --timeout 300

# 3. Grade Tier-0 checks + cross-family LLM-as-judge rubrics
uv run skills/toolsmith/bmad-eval/scripts/grade_evals.py \
  .eval-results/bmad-eval/<run-dir> \
  --cases evals/toolsmith/bmad-eval/cases.json \
  --project-root "$PWD" \
  --judge <judge-harness>

# 4. Aggregate scoreboard + static HTML triage viewer
uv run skills/toolsmith/bmad-eval/scripts/aggregate_benchmark.py \
  --runs .eval-results/bmad-eval/<run-dir>/skill \
  --cases evals/toolsmith/bmad-eval/cases.json \
  --report-dir .eval-results/bmad-eval/<run-dir>/report
```
