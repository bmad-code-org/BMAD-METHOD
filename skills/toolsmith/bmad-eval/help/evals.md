---
title: "Evaluating Skills with bmad-eval"
when: "Design cases, compare customizations and team defaults, benchmark or test routing"
tags: [customization, overrides, rules, evals, bmad-eval, trigger, matrix, baseline, variant, quality, grading, harness, cases]
related: [bmad-eval/eval-best-practices, toolsmith/modes-and-approaches, toolsmith/craft]
---

# Evaluating Skills with `bmad-eval`

Use `bmad-eval` to design tests, compare skill behavior or grade results. Inspect an override locally before running a comparison.

## The six modes

| Mode | Question answered | Use when |
|---|---|---|
| **Baseline** | Does the skill beat the bare model on identical inputs? | Check value, including power to preserve a policy or save repeated user effort. |
| **Variant** | Does an edit or cut hold quality while lowering token or step cost? | Comparing a stripped skill or PR change against `--variant-path`. |
| **Customization** | What changes when one override is removed or revised? | Inspect masking and duplication without a harness, then compare control and candidate. |
| **Quality** | Does the output pass Tier-0 `checks[]` and criterion-anchored `rubric[]`? | Verifying deterministic invariants and evidence-first judge verdicts. |
| **Trigger** | Does `SKILL.md` `description` fire on right prompts and skip near misses? | Testing or optimizing descriptions across bounded blinded rounds. |
| **Matrix** | Across all installed skills, does each request load the intended skill? | Catching description collisions via `evals/suites/<name>/trigger-matrix.json`. |

## Workflow, scripts, and artifacts

- **Case design and missing suites:** When asked to design evals (directly or from a `bmad-toolsmith` handoff) or when interactive runs have no cases yet, `bmad-eval` reads every file in the skill, holds a short alignment conversation, confirms a compact plain-English coverage plan before writing `cases.json` or `triggers.json`, and calibrates the rubric with the user on first-run outputs. Non-interactive runs halt if cases are absent.
- **Harnesses:** Default CLI config lives under `[workflow.harness]` via `bmad-customize`; add named `[workflow.harnesses.<name>]` entries to compare tools/models or define dedicated no-tools cross-family judge harnesses.
- **Execution and grading:** `run_evals.py` supports `--read-only` warm pooling and `--resume <run-dir>` for failed trials. `grade_evals.py` runs Tier-0 deterministic `checks[]`, Tier-1 rubric judging with optional Tier-2 escalation (auto-loading optional skill-local `judge.md` taste exemplars beside `cases.json`, or `--judge-guidance`), `--compare` blind position-swapped A/B, and `--calibrate` human-label TPR/TNR checks.
- **Aggregation and triage:** `aggregate_benchmark.py` combines `timing.json` and `grading.json` into `pass@k`, `pass^k`, Wilson 95% CI, paired per-case deltas, Pareto quality-vs-cost, optional capability/regression tier rollups (`--cases`), and static zero-server `index.html` + `scoreboard.md` (`--report-dir`).
- Keep private run folders outside the target for customization comparisons. Agree on retention. Resume only when inputs, including linked skill files, are unchanged. Regrade after editing a separate expected file. Reports show known failures from partial grades but only complete, current grades count as verified. For calibration across comparisons or repeats, include `config` and `run` with each label.

## Can a judge check a brief against my notes?

For approved notes, add `{"from":"fixtures/memo.md","to":"memo.md","judge_source":true}` to the case’s `files`. Use a fresh workspace. Both ordinary and blind judges see an excerpt of the unchanged memo separately from the brief. Add a `file_unchanged` check on `memo.md` to catch edits against the original staged copy. Review the transcript for other quoted material before sharing it.

## Did my customization improve our reviews?

Use `bmad-customize` to add an owner section to an existing template and check the merged template. To assess the change, compare the same reviews with and without the new section. Did reviewers assign a real follow-up to the right owner, leave unknowns open and respect a request to stop?

For skill overrides, inspect the team and personal layers, including matching rules. If the resolver is outdated, refresh the project helpers with `bmad setup` after updating core. Stop on equivalent effective inputs. Compare the same cases with and without the override. Include a healthy control and check a sibling skill that should remain unaffected. Show regressions and unmatched trials. Route approved changes to `bmad-customize`. Test template merges separately from skill overrides.
