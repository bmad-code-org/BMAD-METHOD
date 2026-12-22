# Grade, compare and report

Use the exact suite and revision that produced the evidence. Read its local instructions. Before a live judgment confirm the harness, permissions and scope as in `SKILL.md`. Use a separate, no-tools judge, preferably from a different model family. Check transcripts, source previews and outputs for private data before sending them.

## Grade one run

Validate checks without executing them by omitting the run directory and passing `--cases <file> --tier0-only`. To grade captured attempts use the same command with the run directory.

```text
uv run "{skill-root}/scripts/grade_evals.py" <run-dir> --cases <file> \
  [--tier0-only | --judge <name> | --judge-harness <json>] \
  [--tier2-judge <name>] [--confidence-threshold 0.85] [--judge-guidance <file>] [--force]
```

Tier 0 evaluates deterministic checks first. Commands run on separate workspace copies. Tier 1 receives the rubric, visible evidence and `references/grader.md`. For both grading and comparison the runner loads `judge.md` beside the cases unless given explicit guidance. Manual judges use the same contract. Keep prior decisions and revisions in the run.

When configured, Tier 2 rechecks failed, undecided or low-confidence items. Invalid Tier 1 output after retry, including missing required confidence, sends the whole rubric to Tier 2. Tier 0 stands. Missing optional confidence stays unknown. Investigate truncated evidence before deciding. A partial grade can establish a failure but cannot verify a pass.

## Compare blind

Pair only completed attempts on the same input, fixtures, criteria and repetition. Check deliverables for identifying text. Report excluded pairs.

```text
uv run "{skill-root}/scripts/grade_evals.py" --compare <dir-a> <dir-b> \
  --cases <file> --judge <name> [--judge-guidance <file>] [--output <path>]
```

The judge receives `references/comparator.md` and anonymized evidence twice in independent contexts with order reversed. Require the same underlying winner or two ties. Inspect `inconsistent` results and leave disagreement unresolved. Lock `comparison.json` before revealing arms or costs. Compare consumer usability, approvals, missing prerequisites, corrections and user effort. On a tie check whether either arm preserves a useful integration.

## Calibrate

Review real outputs with the user before freezing a new or substantially changed rubric. Use `references/case-design.md` for the calibration process. Match each human label to one complete attempt and expectation. Include config and run for comparisons and repeats. For repeated criterion text replace `text` with the zero-based `index`.

```json
[{"case_id":"brief","config":"skill","run":"run-1","text":"Cites the memo","passed":true}]
```

```text
uv run "{skill-root}/scripts/grade_evals.py" --calibrate <run-dir> --labels <labels.json>
```

Inspect `tpr`, `tnr` and `mismatches`. Regrade after changing guidance, rubric, expected files or judge policy. Preserve the original scores and never widen a tolerance to clear a failure.

## Report

```text
uv run "{skill-root}/scripts/aggregate_benchmark.py" --runs <config-dir> [--cases <file>] [--report-dir <dir>]
uv run "{skill-root}/scripts/aggregate_benchmark.py" --baseline <config-a> --variant <config-b> \
  [--cases <file>] [--report-dir <dir>]
```

Report verified passes over planned attempts, errors, partial grades and unknown usage. Include paired case changes and regressions. One repeat is a smoke check. Three give an early view of variance. Contrast at least one pass (`pass@k`) with every repeat passing (`pass^k`). Show the Wilson interval and avoid firm conclusions from a small sample. Withhold cost claims for incomplete pairs or missing or cached usage. The report directory contains `index.html` and `scoreboard.md`.
