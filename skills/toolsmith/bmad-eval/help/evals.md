---
title: "Evaluating Skills with bmad-eval"
when: "5 eval modes (baseline/variant/quality/trigger/matrix)"
tags: [evals, bmad-eval, trigger, matrix, baseline, variant, quality, harness, cases]
related: [bmad-eval/eval-best-practices, toolsmith/modes-and-approaches, toolsmith/craft]
---

# Evaluating Skills with `bmad-eval`

`bmad-eval` executes skills in clean-room workspaces with fresh `HOME` directories through the user's configured CLI harnesses (`claude`, `codex`, `opencode`, `gemini`, etc.).

## The five modes

| Mode | Question answered | Use when |
|---|---|---|
| **Baseline** | Does the skill beat the bare model on the same inputs? | Deciding whether a skill earns its keep; retire a skill that ties or loses. |
| **Variant** | Does a change/cut keep the same quality with fewer tokens? | Testing stripped versions or PR edits against `--variant-path`. |
| **Quality** | Does the output pass every expectation in the rubric? | Verifying deterministic and content rubrics with zero partial credit. |
| **Trigger** | Does `SKILL.md` `description` fire on right queries and ignore near misses? | After building or editing descriptions; supports blinded optimization rounds. |
| **Matrix** | Across all installed skills, does each query load the right skill? | Catching description collisions (`evals/suites/<name>/trigger-matrix.json`). |

## Harnesses, runs & artifacts

- **Harness configuration:** On first run, `bmad-eval` records CLI command, `skill_dir`, `env`, and `home_files` under `[workflow.harness]` (or named `[workflow.harnesses.<name>]` for multi-tool comparison) via `bmad-customize`. Non-interactive runs bypass permission prompts; wrap in a sandbox if needed.
- **Run floor:** Single runs are noisy; use `--runs 3` (or more) to treat results as settled.
- **Cases & reports:** Cases live outside the skill under `evals/<mirror-of-skills-path>/cases.json` and `triggers.json` (convertible via `convert_cases.py`). Reports never overwrite; by default each run writes to `<skill-path>/.eval-results/<run>/` (or the configured `reports_folder` / `--output-dir`).
