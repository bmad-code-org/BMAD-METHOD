# Design cases around a decision

What would make the user keep, change or remove the behavior? Read the entry, behavior-bearing references, settings, assets and linked module material for a whole-skill review. For a focused change, start where the behavior diverges and follow the result to whoever uses it. Check scripts, existing cases and relevant traces for hidden obligations.

## Agree on coverage

Explain what the skill does, where it could fail and which comparison would help. Ask only about gaps that could change coverage. A real failed run or an example of an unacceptable result often settles a vague quality bar. Use what the user already supplied.

Before writing or revising suites or fixtures, present a brief plan and wait for approval. Name the mode and decision, one line per scenario separating mechanical checks from judgment, nearby routing boundaries and what you recommend leaving out. Keep the conversation about the consequences for the user.

## Choose cases that distinguish outcomes

Read `references/eval-format.md` in full before writing. Start with realistic, messy requests. Include missing prerequisites, conflicting notes or stacked defects when they force a real decision. Pair a defective input with a healthy control. Change one deciding fact, then an irrelevant detail. Check that only the first changes the answer.

- For builds and edits, stage real sources. Use `state_prefix` for an approved step. Use actual turns to test stopping, corrections and a fresh session using the result.
- For reviews, seed a defect among rules that must survive. Protect the workspace and check that a requested report reaches its consumer.
- For agents, keep policy evidence equal and vary voice, standing facts and synthetic history separately. For overrides include a clean sibling and a higher-priority exception.
- For routing, balance positives and adjacent jobs sharing the same vocabulary. Vary terse requests, pasted fragments and longer context. Cut unrelated negatives that pass trivially.

Protect consequential guarantees as `regression`. Use `capability` for open questions. Investigate regression failures. When a case passes every repeat, identify what breaking it would cost. Keep important guarantees, merge duplicate checks and retire obsolete coverage. Test an instruction's value by removing it in one arm. Add difficulty only for a real unmet need.

## Grade observable outcomes

Test one claim per item. Use `checks` for mechanical facts. A content check already fails on a missing file. A complete workspace guard can cover untouched inputs. Check delivery separately when a guard merely permits a report. A clean final folder cannot prove a command never ran.

Use `rubric` for fidelity, judgment and usefulness. Require a method only where consent, a safety boundary or a consumer depends on it. Score task success separately from compliance. Accept better solutions and avoid rewarding word counts, familiar phrasing or a particular opening. Put shared examples in `judge.md` beside the cases.

## Calibrate before freezing

Follow `references/grading.md` for independent grading, blind comparisons and label matching. Include a bare arm when measuring skill lift. Review two or three real outputs with the user alongside cited evidence and `rubric_feedback`. Which bad results passed, useful alternatives failed or checks passed unaided?

For subjective work, have the user label anonymized excerpts across fresh inputs `PASS`, `MID` or `FAIL` with a reason. Contrast polished but inadequate work with genuinely useful work in `judge.md`. For numerical calibration use separate boolean labels on individual criteria.

Plant the specific defect in a copy of a passing output. Verify the check rejects it for the right reason. Investigate disagreement with human labels, refine weak criteria and rerun before freezing the cases and guidance. Preserve earlier verdicts when a better solution exposes a bad criterion.
