# Smithy (`bmad-toolsmith`) Eval Suite

Clean-room behavioral and trigger evals for Smithy ([skills/toolsmith/bmad-toolsmith](../../../skills/toolsmith/bmad-toolsmith/SKILL.md)).

## Files

- `cases.json`: 10 single-turn clean-room scenarios (`state_prefix` + staged fixtures) covering greeting/activation, execution-plan approval gate + `bmad-facilitate` document-template routing, read-only `review` mode catching canon test 10 anti-slop and structural defects, `cut` mode stripping slop while preserving rules + non-obvious whys + verbatim protected text, standalone `plain-skill` build, `agent` build with concrete persona free of buzzword filler, scoped `edit` mode, `convert` mode from a `.cursor/rules/*.mdc` file, read-only `validate` mode via `check_skill.py`, and `memory-agent` build verifying byte-for-byte scripts and current templates.
- `triggers.json`: 53 trigger queries (`24` positive, `29` near-miss distractors covering sibling skills).
- `files/`: Compact fixtures staged into each clean room (`config.toml`, `slop-skill/`, `wordy-skill/`, `sql-migration-notes.md`, `acme-changelog/`, `api-review.mdc`, `broken-skill/`).

## Running

Pass `--project-root "$PWD"` when running from a worktree so fixture resolution targets this suite. Record your subject harness(es) in gitignored `_bmad/custom/bmad-eval.user.toml` or pass `--harness <file.json>`.

```bash
# 1. Trigger accuracy (--runs-per-query 3 for settled rates)
uv run skills/toolsmith/bmad-eval/scripts/run_triggers.py \
  --skill-path skills/toolsmith/bmad-toolsmith \
  --queries evals/toolsmith/bmad-toolsmith/triggers.json \
  --project-root "$PWD" \
  --output-dir .eval-results/toolsmith \
  --runs-per-query 3

# 2. Clean-room scenarios (--runs 1 for smoke check, --runs 3 for settled comparison)
uv run skills/toolsmith/bmad-eval/scripts/run_evals.py \
  --cases evals/toolsmith/bmad-toolsmith/cases.json \
  --skill-path skills/toolsmith/bmad-toolsmith \
  --project-root "$PWD" \
  --output-dir .eval-results/toolsmith \
  --mode quality --runs 1 --workers 3 --timeout 300
```

Grade each captured run against its rubric following `skills/toolsmith/bmad-eval/references/grader.md` (writing `grading.json` per case), and compare multi-run arms with `aggregate_benchmark.py`.
