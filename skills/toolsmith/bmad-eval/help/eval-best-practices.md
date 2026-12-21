---
title: "Eval Design and Execution Best Practices"
when: "Case design, clean-room pooling, tiered judging, safe iteration"
tags: [evals, case-design, clean-room, rubrics, grading, read-only, pooling, confidence, calibration, best-practices]
related: [bmad-eval/evals, toolsmith/craft]
---

# Eval Design and Execution Best Practices

## Case design and tiers

- Map the whole skill for a new suite. For a focused change trace the affected paths and consumers. Agree on coverage before writing cases or triggers.
- Start with actual failures and one healthy control. Check that the rubric accepts an unexpected solution that meets the user’s requirements.
- Use `capability` to explore and `regression` to protect important obligations. When a case always passes, keep what matters, combine duplicates or retire obsolete checks.
- **One atomic outcome per check:** Split multi-part assertions so partial regressions stay visible; grade final outcomes rather than tool trajectories, reserving trajectory checks strictly for hard safety invariants like read-only rules or approval gates.

## Isolation, execution, and reliability

- **Clean-room workspaces and `--read-only` pooling:** Run mutating suites in isolated temp workspaces with fresh `HOME` folders, and pass `--read-only` on Q&A or routing suites to reuse warm `HOME` pools guarded by `workspace_mutations`.
- **Resumable runs:** Pass `--resume <run-dir>` to `run_evals.py` to skip `ok` attempts and rerun only errored, timed-out, or missing trials into the same run folder.
- **Variance over false certainty:** Treat `--runs 1` as a quick smoke check and `--runs 3` as measuring variance and reliability (`pass@3` vs `pass^3`) with paired per-case outcomes, not statistical proof on small `n`.

## Tiered judging, blind A/B, and calibration

- Remove duplicate checks when one failure already proves the other. Content checks require a readable file. A workspace guard can protect every staged input while allowing new reports. Verify report delivery separately. Judge missing evidence as undecided when the capture cannot establish what happened.
- **Deterministic Tier-0 + cross-family LLM judges:** Put machine-verifiable invariants in `checks[]` (Tier 0) and criterion-anchored craft checks in `rubric[]` (never word or line counts). Use `grade_evals.py` with evidence-first verdicts (`evidence` and `confidence` before `passed`) and Tier-1 to Tier-2 escalation across a cross-family no-tools judge harness.
- **Blind position-swapped A/B:** Use `grade_evals.py --compare` for baseline, variant, and subjective craft quality so swapped `A/B` and `B/A` passes cancel position bias and flag disagreements as `inconsistent`.
- **First-run calibration and taste exemplars (`judge.md`):** Treat the first run of a new or revised suite as calibrating the eval: review graded outputs, `evidence`, and `rubric_feedback`, keep easy consequential checks as regressions, and for subjective/craft skills distill human-labeled `PASS` / `MID` / `FAIL` contrastive exemplars into `judge.md` beside `cases.json` (auto-loaded by `grade_evals.py` for grading and `--compare`). Plant defects and run `grade_evals.py --calibrate` against human labels to verify judge TPR and TNR before freezing `cases.json` and `judge.md`.

## Safe hill-climbing

- Freeze calibrated criteria and reserve fresh examples. Test one change, including removal. Compare user effort and maintenance alongside measured quality, time and tokens. Keep the original when the evidence is weak. Avoid unattended optimization on subjective or small suites (fewer than 15 cases).

Use scripted follow-ups for corrections and `fresh` sessions for installed behavior. Check the final replies in `turns.json` against the raw transcript if a harness mixes progress with answers. Keep warm pooling for independent single-turn questions. Report verified passes over planned attempts. Leave truncated evidence unresolved. A single repeat is a smoke check. Keep final transfer cases separate from candidate selection.
