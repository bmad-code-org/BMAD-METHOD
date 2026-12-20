# Self-improvement: bounded iteration loop

Use bounded trials to improve the outcome or simplify the skill while protecting required behavior.

## When to run it, and before round 1

The loop never starts unasked. Applying edits automatically is a higher-stakes action than reporting findings, so confirm the round bound and pass condition with the user before round 1 and record both in the loop folder.

Adjust loop depth to downstream impact: an early draft can tolerate more rounds, while shared skills other skills depend on call for a short bound, a strict pass bar, and human review of every diff.

Use an external private loop folder. Copy the current subject into `snapshots/round-0/<skill-name>/`. Preserve the user’s working files. Perform every trial in a same-name copy outside the source and results tree.

## Safe iteration guardrails

Every mutate → measure → keep or revert cycle obeys four guardrails:

1. **Immutable rubric lock:** Complete the first-output calibration pass (load and read `references/case-design.md` in full) before freezing `cases.json`, `checks[]`, and `rubric[]` for round 1 so the loop does not optimize against an uncalibrated or tautological rubric. Once frozen, keep assertions unchanged across rounds; if a broken assertion surfaces mid-loop, halt, fix the suite in a separate step, and start a fresh baseline.
2. **Freeze the split.** Keep related examples together. Use training failures for edits, validation for selection and a separate untouched transfer set once for the final decision. Report when the suite cannot support all three.
3. **Compare like for like.** Inspect paired outcomes. `pareto` compares case pass rate and `pass^k` with tokens and elapsed time. Check noise, user effort, extra operations and maintenance separately. Explain missing costs.
4. **No unsupervised loops on small or subjective suites:** Do not run unsupervised multi-round or overnight optimization loops on suites with fewer than 15 cases (`n < 15`) or on subjective craft suites. Small-sample noise and metric gaming overpower signal there; run human error analysis on real failure traces (load and read `references/case-design.md` in full) and confirm each change interactively instead.

## The loop

Each round runs four steps:

1. **Review.** Trace the highest-value unresolved issue. Ask `bmad-toolsmith` for a focused review if the cause is unclear.
2. **Eval.** Run and grade matching cases with the same harness and frozen criteria. Hold back final examples.
3. **Choose one experiment.** Try removing a constraint, delegating an operation or fixing a demonstrated failure. A simpler alternative can win on equal outcomes. Stop if no change is justified.
4. **Decide.** Test one change on a trial copy. Reject a regression or an incomplete result. Prefer the simplest version that protects the user’s outcomes and integrations. Show its diff and final transfer result. Apply to live source only within granted authority and after checking intervening changes.

Stop as soon as the pass condition holds or the round bound expires. Hitting the bound ends the loop and reports the best kept state rather than granting extra rounds.

## Loop folder trail

Record bounds, split, snapshot paths, diffs, scores, evidence gaps and decisions outside the subject. Keep only approved data.

## Generalize to intent

Fix the class of problem. For an invented metric, clarify the evidence needed. Leave the model free to choose how to find it.
