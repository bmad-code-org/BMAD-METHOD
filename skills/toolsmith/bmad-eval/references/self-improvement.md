# Self-improvement: bounded iteration loop

This opt-in loop reviews a skill, evaluates it, proposes one focused edit, applies it, and keeps or reverts the edit based on measured lift, repeating until the pass bar or round bound is reached.

## When to run it, and before round 1

The loop never starts unasked. Applying edits automatically is a higher-stakes action than reporting findings, so confirm the round bound and pass condition with the user before round 1 and record both in the loop folder.

Adjust loop depth to downstream impact: an early draft can tolerate more rounds, while shared skills other skills depend on call for a short bound, a strict pass bar, and human review of every diff.

Use an external private loop folder. Copy the current subject into `snapshots/round-0/<skill-name>/`. Preserve the user’s working files. Perform every trial in a same-name copy outside the source and results tree.

## Safe iteration guardrails

Every mutate → measure → keep or revert cycle obeys four guardrails:

1. **Immutable rubric lock:** Complete the first-output calibration pass (load and read `references/case-design.md` in full) before freezing `cases.json`, `checks[]`, and `rubric[]` for round 1 so the loop does not optimize against an uncalibrated or tautological rubric. Once frozen, keep assertions unchanged across rounds; if a broken assertion surfaces mid-loop, halt, fix the suite in a separate step, and start a fresh baseline.
2. **Freeze the split.** Keep related examples together. Use training failures for edits, validation for selection and a separate untouched transfer set once for the final decision. Report when the suite cannot support all three.
3. **Pareto quality-vs-cost gate:** Inspect `aggregate_benchmark.py`'s paired delta and `pareto` output on every round. Reject candidates flagged `dominated` — edits that add prompt lines, tool steps, tokens, or latency without held-out pass-rate or `pass^k` lift — to stop Goodhart's Law gaming and cumulative prompt bloat.
4. **No unsupervised loops on small or subjective suites:** Do not run unsupervised multi-round or overnight optimization loops on suites with fewer than 15 cases (`n < 15`) or on subjective craft suites. Small-sample noise and metric gaming overpower signal there; run human error analysis on real failure traces (load and read `references/case-design.md` in full) and confirm each change interactively instead.

## The loop

Each round runs four steps:

1. **Review:** Invoke the `bmad-toolsmith` skill to inspect the current skill and gather findings. Re-run review on subsequent rounds because prior edits shift behavior.
2. **Eval.** Run, grade and aggregate matching training and validation cases with the same harness and frozen criteria. Hold the final examples back.
3. **Propose one edit:** Pick one confirmed train failure category and propose a single focused change targeting the underlying cause (following "Generalize to intent" below). Bundling unrelated edits prevents attributing the score delta.
4. **Decide.** Test one change on a trial copy. Reject a regression or an incomplete result. Keep the best eligible snapshot, show the final transfer result and present its diff. Apply to live source only within granted authority and after checking intervening changes.

Stop as soon as the pass condition holds or the round bound expires. Hitting the bound ends the loop and reports the best kept state rather than granting extra rounds.

## Loop folder trail

Record bounds, split, snapshot paths, diffs, scores, evidence gaps and decisions outside the subject. Keep only approved data.

## Generalize to intent, do not overfit to the case

Most optimization loops fail by special-casing the failing fixture instead of fixing the class of problem. Read each train failure as one instance of a broader category: if a skill invented a metric absent from source notes, fix source-grounding rules rather than naming that memo.

Avoid stacking ALL-CAPS `ALWAYS`/`NEVER`/`MUST` directives to patch single-case failures. Prefer a sharper outcome statement, the explicit *why* behind a rule, or a minimal format line over louder commands.
