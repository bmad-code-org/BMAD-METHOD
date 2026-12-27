---
title: "Evaluating Skills with bmad-eval"
when: "Design cases, compare customizations and team defaults, benchmark or test routing"
tags: [customization, overrides, rules, evals, bmad-eval, trigger, matrix, baseline, variant, quality, grading, harness, cases]
related: [bmad-eval/eval-best-practices, toolsmith/modes-and-approaches, toolsmith/craft]
---

# Evaluating Skills with `bmad-eval`

Use `bmad-eval` to design tests, compare skill behavior or grade results. Inspect an override locally before running a comparison.

Before a live run, BMad previews the selected command with `scripts/eval_common.py`. The preview leaves environment values private and creates no run folder.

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

Use a nonempty list of cases with distinct string or integer IDs. Zero is valid. Keep leading zeros in strings. All readers reject malformed rows and IDs that collide as folder names even when the case differs. Use `--case-ids` for focused runs, keeping the same suite for grading and reporting.

- **Designing cases** starts with the skill for a broad assessment or the affected paths for a focused change. Agree on the decision and cases before writing files. Check the first grades against real outputs together. Non-interactive runs halt if cases are absent.
- **Harnesses:** Default CLI config lives under `[workflow.harness]` via `bmad-customize`; add named `[workflow.harnesses.<name>]` entries to compare tools/models or define dedicated no-tools cross-family judge harnesses.
- **Execution** freezes fixtures across arms. Reserve `--read-only` for single questions that need no writes or source previews. Grading and comparison lock the run even for one attempt. Wait for the writer to finish before resuming unchanged trials with `--resume <run-dir>`.
- **Grading** uses deterministic checks, rubric judging and optional escalation. Guide judges with `judge.md` beside the suite or `--judge-guidance`. Use `--compare` for blind position-swapped pairs and `--calibrate` to check agreement with human labels.
- **Aggregation and triage:** `aggregate_benchmark.py` combines `timing.json` and `grading.json` into `pass@k`, `pass^k`, Wilson 95% CI, paired per-case deltas, Pareto quality-vs-cost, optional capability/regression tier rollups (`--cases`), and static zero-server `index.html` + `scoreboard.md` (`--report-dir`).
- Keep private run folders outside the target for customization comparisons. Agree on retention. Resume only when inputs, including linked skill files, are unchanged. Regrade after editing a separate expected file. Reports show known failures from partial grades but only complete, current grades count as verified. Calibrate complete grades only. Include `config` and `run` for comparisons and repeats. Use a zero-based `index` in place of duplicate criterion text.

Older captures with executable files can fail permission checks. Inspect a copy with the original Eval version or start a fresh run.

## Can a judge check a brief against my notes?

For approved notes, add `{"from":"fixtures/memo.md","to":"memo.md","judge_source":true}` to the case’s `files`. Use a fresh workspace. Older runs without matching `sources.json` records need a fresh capture for previews. Both ordinary and blind judges see an excerpt of the unchanged memo separately from the brief. Add a `file_unchanged` check on `memo.md` to catch edits against the original staged copy. Review the transcript for other quoted material before sharing it.

## Did my customization improve our reviews?

Use `bmad-customize` to add an owner section to an existing template and check the merged template. To assess the change, compare the same reviews with and without the new section. Did reviewers assign a real follow-up to the right owner, leave unknowns open and respect a request to stop?

For skill overrides, inspect the team and personal layers, including matching rules. Inspection runs Core installed alongside Eval or your trusted `--core-scripts <folder>`. Resume with the same helpers. Stop on equivalent effective inputs. Compare the same cases with and without the override. Include a healthy control and check a sibling skill that should remain unaffected. Show regressions and unmatched trials. Route approved changes to `bmad-customize`. Test template merges separately from skill overrides.
