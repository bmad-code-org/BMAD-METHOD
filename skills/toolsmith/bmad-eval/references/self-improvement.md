# Self-improvement: the bounded ratchet loop

This opt-in loop reviews a skill, evaluates it, proposes one focused edit, applies it, and keeps or reverts the edit based on measured lift, repeating until the pass bar or round bound is reached.

The benchmark is a guardrail, never the judge; the human stays the judge. A green run proves an edit cleared the bar you set, not that the edit is wise.

## When to run it, and how hard

The loop never starts unasked. Applying edits automatically is a higher-stakes action than reporting findings, so confirm the round bound and pass condition with the user before round 1 and record both in the run report.

Match loop depth to blast radius. An early draft can tolerate more rounds, while a shipped skill that other skills depend on calls for a short bound, a strict pass bar, and human review of every diff.

## Safe hill-climbing guardrails

Every mutate → measure → keep/revert cycle obeys four non-negotiable guardrails:

1. **Immutable rubric lock:** Complete the first-output calibration pass (`references/case-design.md`) before freezing `cases.json`, `checks[]`, and `rubric[]` for round 1 so the loop does not optimize against an uncalibrated or tautological rubric. Once frozen, keep assertions unchanged across rounds; if a broken assertion surfaces mid-loop, halt, fix the suite in a separate step, and start a fresh baseline.
2. **Fixed train/holdout split:** Partition cases into a fixed train set and a held-out validation set before round 1 (mirroring `references/description-optimization.md`). Diagnose failures from train only, keep a candidate only when it holds or improves the held-out set, and do not reshuffle the split between rounds.
3. **Pareto quality-vs-cost gate:** Inspect `aggregate_benchmark.py`'s paired delta and `pareto` output on every round. Reject candidates flagged `dominated` — edits that add prompt lines, tool steps, tokens, or latency without held-out pass-rate or `pass^k` lift — to stop Goodhart's Law gaming and cumulative prompt bloat.
4. **No unsupervised loops on small or subjective suites:** Do not run unsupervised multi-round or overnight optimization loops on suites with fewer than 15 cases (`n < 15`) or on subjective craft suites. Small-sample noise and metric gaming overpower signal there; run human error analysis on real failure traces (`references/case-design.md`) and confirm each change interactively instead.

## The loop

Each round runs four beats:

1. **Review:** Invoke the `bmad-toolsmith` skill to inspect the current skill and gather findings. Re-run review on subsequent rounds because prior edits shift behavior.
2. **Eval:** Execute `run_evals.py`, `grade_evals.py`, and `aggregate_benchmark.py` across the applicable modes (quality on train and holdout, variant for proposed cuts, baseline against the bare model, and `--compare` when craft quality matters). Treat unconfirmed review findings as notes for a human rather than auto-edits.
3. **Propose one edit:** Pick one confirmed train failure category and propose a single focused change targeting the underlying cause (see generalizing below). Bundling unrelated edits prevents attributing the score delta.
4. **Apply, re-eval, and ratchet:** Apply the edit, re-run beat 2, and check both the held-out split and the Pareto quality-vs-cost gate. Keep the edit only when it improves or preserves held-out quality without regressing any `regression` tier case or inflating cost without lift; otherwise revert it before the next round and log why.

Stop as soon as the pass condition holds or the round bound expires. Hitting the bound ends the loop and reports the best kept state rather than granting extra rounds.

## The trail is the run folder

Each round's diff, scores, transcripts, and keep/revert decision live in the run folder so a reviewer can audit what was tried, what moved the metrics, and why the loop stopped.

## Generalize to intent, do not overfit to the case

Most optimization loops fail by special-casing the failing fixture instead of fixing the class of problem. Read each train failure as one instance of a broader category: if a skill invented a metric absent from source notes, fix source-grounding rules rather than naming that memo.

Treat ALL-CAPS `ALWAYS`/`NEVER`/`MUST` stacks as a smell of symptom-patching. Prefer a sharper outcome statement, the explicit *why* behind a rule, or a minimal format line over louder commands.
