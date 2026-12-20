---
title: "Evaluating Skills with bmad-eval"
when: "Designing evals, 5 eval modes (baseline/variant/quality/trigger/matrix), grading, reports"
tags: [evals, bmad-eval, trigger, matrix, baseline, variant, quality, grading, harness, cases]
related: [bmad-eval/eval-best-practices, toolsmith/modes-and-approaches, toolsmith/craft]
---

# Evaluating Skills with `bmad-eval`

`bmad-eval` designs human-grounded eval suites, runs skills in isolated clean rooms through your configured CLI harnesses (`claude`, `codex`, `opencode`, `gemini`, and others), grades outputs with deterministic checks and cross-family judges, and generates triage reports.

## The five modes

| Mode | Question answered | Use when |
|---|---|---|
| **Baseline** | Does the skill beat the bare model on identical inputs? | Checking whether a skill earns its keep; retire skills that tie or lose. |
| **Variant** | Does an edit or cut hold quality while lowering token or step cost? | Comparing a stripped skill or PR change against `--variant-path`. |
| **Quality** | Does the output pass Tier-0 `checks[]` and criterion-anchored `rubric[]`? | Verifying deterministic invariants and evidence-first judge verdicts. |
| **Trigger** | Does `SKILL.md` `description` fire on right prompts and skip near misses? | Testing or optimizing descriptions across bounded blinded rounds. |
| **Matrix** | Across all installed skills, does each request load the intended skill? | Catching description collisions via `evals/suites/<name>/trigger-matrix.json`. |

## Workflow, scripts, and artifacts

- **Case design and missing suites:** When asked to design evals (directly or from a `bmad-toolsmith` handoff) or when interactive runs have no cases yet, `bmad-eval` reads every file in the skill, holds a short alignment conversation, confirms a compact plain-English coverage plan before writing `cases.json` or `triggers.json`, and calibrates the rubric with the user on first-run outputs. Non-interactive runs halt if cases are absent.
- **Harnesses:** Default CLI config lives under `[workflow.harness]` via `bmad-customize`; add named `[workflow.harnesses.<name>]` entries to compare tools/models or define dedicated no-tools cross-family judge harnesses.
- **Execution and grading:** `run_evals.py` supports `--read-only` warm pooling and `--resume <run-dir>` for failed trials. `grade_evals.py` runs Tier-0 deterministic `checks[]`, parallel Tier-1/Tier-2 cross-family judging (auto-loading optional skill-local `judge.md` taste exemplars beside `cases.json`, or `--judge-guidance`), `--compare` blind position-swapped A/B, and `--calibrate` human-label TPR/TNR checks.
- **Aggregation and triage:** `aggregate_benchmark.py` combines `timing.json` and `grading.json` into `pass@k`, `pass^k`, Wilson 95% CI, paired per-case deltas, Pareto quality-vs-cost, optional capability/regression tier rollups (`--cases`), and static zero-server `index.html` + `scoreboard.md` (`--report-dir`).
- **Permanent run folders:** Cases live outside skills under `evals/<mirror-of-skills-path>/` (convertible via `convert_cases.py`). Runs land in timestamped folders under `<skill-path>/.eval-results/<run>/` (gitignored) and are never overwritten.
