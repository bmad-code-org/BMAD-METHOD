---
title: "Eval Design and Execution Best Practices"
when: "Case design, clean-room pooling, tiered judging, safe iteration"
tags: [evals, case-design, clean-room, rubrics, grading, read-only, pooling, confidence, calibration, best-practices]
related: [bmad-eval/evals, toolsmith/craft]
---

# Eval Design and Execution Best Practices

## Case design and tiers

- **Read the full skill and align first:** Inspect every skill file (`SKILL.md`, references, modes, shapes, assets, config, linked module templates/help, script `--help`, and existing `evals/`), hold a short open-ended conversation to pick the right mode and real failure modes, and confirm a compact coverage plan before writing `cases.json` or `triggers.json`.
- **Error analysis and messy fixtures:** Start from real failing traces using open coding then axial coding so cases target observed defects; use messy, realistic, and adversarial fixtures rather than tidy synthetic prompts.
- **Capability and regression tiers:** Tag stretch targets as `capability` and settled invariants as `regression`, graduating saturated capability cases (`pass^k == 1.0`) into regression gates so suites keep measuring headroom.
- **One atomic outcome per check:** Split multi-part assertions so partial regressions stay visible; grade final outcomes rather than tool trajectories, reserving trajectory checks strictly for hard safety invariants like read-only rules or approval gates.

## Isolation, execution, and reliability

- **Clean-room workspaces and `--read-only` pooling:** Run mutating suites in isolated temp workspaces with fresh `HOME` folders, and pass `--read-only` on Q&A or routing suites to reuse warm `HOME` pools guarded by `workspace_mutations`.
- **Resumable runs:** Pass `--resume <run-dir>` to `run_evals.py` to skip `ok` attempts and rerun only errored, timed-out, or missing trials into the same run folder.
- **Variance over false certainty:** Treat `--runs 1` as a quick smoke check and `--runs 3` as measuring variance and reliability (`pass@3` vs `pass^3`) with paired per-case outcomes, not statistical proof on small `n`.

## Tiered judging, blind A/B, and calibration

- **Deterministic Tier-0 + cross-family LLM judges:** Put machine-verifiable invariants in `checks[]` (Tier 0) and criterion-anchored craft checks in `rubric[]` (never word or line counts). Use `grade_evals.py` with evidence-first verdicts (`evidence` and `confidence` before `passed`) and Tier-1 to Tier-2 escalation across a cross-family no-tools judge harness.
- **Blind position-swapped A/B:** Use `grade_evals.py --compare` for baseline, variant, and subjective craft quality so swapped `A/B` and `B/A` passes cancel position bias and flag disagreements as `inconsistent`.
- **First-run calibration and taste exemplars (`judge.md`):** Treat the first run of a new or revised suite as calibrating the eval: review graded outputs, `evidence`, and `rubric_feedback`, keep easy consequential checks as regressions, and for subjective/craft skills distill human-labeled `PASS` / `MID` / `FAIL` contrastive exemplars into `judge.md` beside `cases.json` (auto-loaded by `grade_evals.py` for grading and `--compare`). Plant defects and run `grade_evals.py --calibrate` against human labels to verify judge TPR and TNR before freezing `cases.json` and `judge.md`.

## Safe hill-climbing

- **Lock calibrated rubrics, split train/holdout, and gate on Pareto cost:** Freeze assertions only after first-run calibration, keep edits only on held-out quality lift without dominated cost inflation (`aggregate_benchmark.py`), and skip unsupervised multi-round loops on small (`n < 15`) or subjective suites.

Use scripted follow-ups for corrections and `fresh` sessions for installed behavior. Check the final replies in `turns.json` against the raw transcript if a harness mixes progress with answers. Keep warm pooling for independent single-turn questions. Report verified passes over planned attempts. Leave truncated evidence unresolved. A single repeat is a smoke check. Keep final transfer cases separate from candidate selection.
