# Self-improvement: bounded iteration loop

This opt-in loop reviews a skill, evaluates it, proposes one focused edit, applies it, and keeps or reverts the edit based on measured lift, repeating until the pass bar or round bound is reached.

## When to run it, and before round 1

The loop never starts unasked. Applying edits automatically is a higher-stakes action than reporting findings, so confirm the round bound and pass condition with the user before round 1 and record both in the loop folder.

Adjust loop depth to downstream impact: an early draft can tolerate more rounds, while shared skills other skills depend on call for a short bound, a strict pass bar, and human review of every diff.

Before round 1, require a clean git working tree (or explicit user approval to snapshot uncommitted work), create a dedicated loop folder under `{reports_folder}` (for example `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-loop/`), and copy `<skill-path>` into `snapshots/round-0/` as the initial kept snapshot.

## Safe iteration guardrails

Every mutate → measure → keep or revert cycle obeys four guardrails:

1. **Immutable rubric lock:** Complete the first-output calibration pass (load and read `references/case-design.md` in full) before freezing `cases.json`, `checks[]`, and `rubric[]` for round 1 so the loop does not optimize against an uncalibrated or tautological rubric. Once frozen, keep assertions unchanged across rounds; if a broken assertion surfaces mid-loop, halt, fix the suite in a separate step, and start a fresh baseline.
2. **Fixed train/holdout split:** Partition cases into a fixed train set and a held-out validation set before round 1 (load and read `references/description-optimization.md` in full for the stratified split rules). Diagnose failures from train only, keep a candidate only when it holds or improves the held-out set, and do not reshuffle the split between rounds.
3. **Pareto quality-vs-cost gate:** Inspect `aggregate_benchmark.py`'s paired delta and `pareto` output on every round. Reject candidates flagged `dominated` — edits that add prompt lines, tool steps, tokens, or latency without held-out pass-rate or `pass^k` lift — to stop Goodhart's Law gaming and cumulative prompt bloat.
4. **No unsupervised loops on small or subjective suites:** Do not run unsupervised multi-round or overnight optimization loops on suites with fewer than 15 cases (`n < 15`) or on subjective craft suites. Small-sample noise and metric gaming overpower signal there; run human error analysis on real failure traces (load and read `references/case-design.md` in full) and confirm each change interactively instead.

## The loop

Each round runs four steps:

1. **Review:** Invoke the `bmad-toolsmith` skill to inspect the current skill and gather findings. Re-run review on subsequent rounds because prior edits shift behavior.
2. **Eval:** Execute `run_evals.py`, `grade_evals.py`, and `aggregate_benchmark.py` across the applicable modes (quality on train and holdout, variant for proposed cuts, baseline against the bare model, and `--compare` when craft quality matters). Treat unconfirmed review findings as notes for a human rather than auto-edits.
3. **Propose one edit:** Pick one confirmed train failure category and propose a single focused change targeting the underlying cause (following "Generalize to intent" below). Bundling unrelated edits prevents attributing the score delta.
4. **Apply, re-eval, and keep or revert:** Apply the edit to `<skill-path>`, re-run step 2, and check both the held-out split and the Pareto quality-vs-cost gate. Keep the edit only when it improves or preserves held-out quality without regressing any `regression` tier case or inflating cost without lift, and copy `<skill-path>` to `snapshots/round-<n>/` as the new kept snapshot. Otherwise restore `<skill-path>` from the last kept snapshot in the loop folder rather than destructive `git checkout`, and log why it was rejected.

Stop as soon as the pass condition holds or the round bound expires. Hitting the bound ends the loop and reports the best kept state rather than granting extra rounds.

## Loop folder trail

Store the round bound, pass condition, train/holdout split, kept snapshots, and each round's diff, scores, run-folder references, and keep/revert decision in the dedicated loop folder under `{reports_folder}` so a reviewer can audit what was tried, what moved the metrics, and why the loop stopped.

## Generalize to intent, do not overfit to the case

Most optimization loops fail by special-casing the failing fixture instead of fixing the class of problem. Read each train failure as one instance of a broader category: if a skill invented a metric absent from source notes, fix source-grounding rules rather than naming that memo.

Avoid stacking ALL-CAPS `ALWAYS`/`NEVER`/`MUST` directives to patch single-case failures. Prefer a sharper outcome statement, the explicit *why* behind a rule, or a minimal format line over louder commands.
