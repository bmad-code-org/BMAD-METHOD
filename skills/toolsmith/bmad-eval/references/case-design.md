# Designing eval cases

Start with the decision the user wants to make. A case copied from a skill heading can pass while the real task fails. Check the rubric against real outputs before trusting the scores.

## 1. Understand the behavior under test

For a whole-skill evaluation, read the entry and all behavior-bearing prompts, settings, assets and linked module material. For a specific change, follow the affected paths and shared contracts. Check script interfaces, existing cases and relevant traces. State any coverage gap.

Group failures by what went wrong for the user. Include successful alternatives that a narrow rubric could reject.

## 2. Align through a short natural conversation

Briefly explain the behavior and what could go wrong. Recommend whether evaluation would help and which mode answers the question.

Ask only about gaps that could change coverage. Consider the following when relevant.

- Concrete annoyances, broken runs, or regressions the user has already seen or fears most.
- How messy inputs actually arrive (incomplete notes, conflicting files, casual prompts, mid-workflow handoffs).
- What separates a genuinely useful output from a polished answer that still fails its consumer.
- Nearby requests that share vocabulary with this skill and belong elsewhere.
- Low-risk or well-settled behavior you actively recommend leaving untested.

When the user states a vague bar ("good quality", "clean output"), gently press for the observable difference between a pass and a fail. Respect pace: if the user already supplied failing traces, clear pain points, or asked to move fast, synthesize straight into the coverage plan and ask only about real gaps.

## 3. Confirm a compact coverage plan before writing files

Share a compact, scannable plain-English summary of what you propose to cover and wait for the user to approve or edit it before creating `cases.json`, `triggers.json`, or fixtures. Skip raw `cases.json` JSON dumps and walls of rubric lines at this stage so the user can judge coverage and priority directly.

Include four elements in the coverage plan:

- **Chosen mode(s) and goal:** Which mode runs and the specific decision it answers.
- **Proposed scenarios.** One line per case naming the messy or realistic situation and what matters most to grade, separating hard deterministic invariants from the real judgment call.
- **Near-miss trigger themes (when trigger testing applies):** A short summary of the positive request shapes and adjacent negative boundaries to separate.
- **Deliberately omitted coverage:** One line naming what you left out and why so the user can pull anything back in.

## 4. Author discriminating fixtures, tiers, and checks

Load and read `references/eval-format.md` in full for exact file schemas, then write fixtures, `cases.json`, and any `triggers.json` against the confirmed plan.

### Messy, realistic, and adversarial fixtures

Polished synthetic prompts that mirror skill headings test easy happy paths and miss production bugs. Mirror how work actually arrives:

- **Messy real inputs:** Include typos, incomplete details, casual speech, noisy source documents, and realistic file paths.
- **Adversarial and stacked-defect fixtures:** Combine realistic flaws into one fixture (such as broken config beside real business rules that must survive an edit, conflicting notes, missing prerequisites, or protected read-only files) to test judgment under pressure.
- **Adapt to the skill type:**
  - *Build and edit skills:* Stage real source files and use `state_prefix` to enter mid-workflow after an approval gate or discovery turn.
  - *Review and audit skills:* Stage multi-file defective fixtures containing both clear defects and genuine domain rules that a fix must preserve; verify read-only integrity.
  - *Routing and Q&A skills:* Use ambiguous user phrasing and run with `--read-only` plus `no_workspace_mutations`.
  - *Facilitation, coaching, and prose skills:* Use `state_prefix` to reach hard mid-conversation moments, paired with criterion-anchored rubrics (load and read `references/grader.md` in full) or blind position-swapped pairwise A/B (load and read `references/comparator.md` in full).

### Capability and regression tiers

Use `regression` for consequential obligations that must keep passing and `capability` for open questions. Investigate any regression failure.

When `saturated_capabilities` shows a case passed every repeat, ask what it still protects. Retain an important guarantee, merge duplicates or retire an obsolete check. Try omitting the supporting instruction if the model may handle it unaided. Add difficulty only for a real unmet need.

### Atomic outcome checks across Tier 0 and rubric

Apply three rules to every check you write:

- **One atomic outcome per check:** Test one concrete claim per item. Compound checklists with three or four clauses mask which part failed and obscure trends across runs.
- **Allow better solutions.** Grade what the user can do with the result. Require a method or artifact only for an explicit obligation such as consent, a read-only boundary or a consuming system. Score task success separately from workflow compliance.
- **Match the check to the right tier:**
  - Put machine-verifiable mechanics in **Tier-0 deterministic `checks[]`** (`file_exists`, `file_not_exists`, `glob_not_exists`, `file_contains`, `file_not_contains`, `file_unchanged`, `no_workspace_mutations`, `command`). Load and read `references/eval-format.md` in full for exact fields.
  - Put factual fidelity, completeness, craft, and judgment in **criterion-anchored `rubric[]`** items judged by an independent model (load and read `references/grader.md` in full). Keep each item short and atomic; put shared domain taste rules and contrastive good/bad exemplars in `judge.md` beside `cases.json` rather than stuffing multi-clause essays into every rubric string. Exclude word counts or line counts as quality proxies.

### Near-miss trigger queries

When trigger accuracy is in scope, place trigger tests in `triggers.json` beside `cases.json` as `{query, should_trigger}` objects anchored in the agreed boundaries:

- Balance positives and near misses. Cover the disputed boundaries.
- Vary surface form across casual asks, pasted snippets, terse commands, and multi-sentence context.
- Ground negative queries in vocabulary-sharing near misses from adjacent jobs (such as debugging a workflow when the skill builds one). Unrelated topics pass trivially and reveal nothing about description boundaries.

## 5. Calibrate on real outputs before trusting scores

Treat the first run of a new or substantially revised suite as calibrating the eval rather than scoring the skill. Real outputs expose criteria nobody thought to specify upfront, reveal checks the bare model already passes cleanly, and show where a cold LLM judge rewards safe polish over real craft.

1. **Grade with an independent cross-family judge:** Run the initial cases (against `bare` when validating skill lift), then load and read `references/grader.md` in full for cross-family rubric grading or `references/comparator.md` in full for blind position-swapped pairwise A/B (`--compare`).
2. **Walk through representative outputs with the user:** Review 2–3 graded outputs together alongside judge `evidence` and `rubric_feedback` (`weak` assertions and `uncovered` wins or defects). Ask what passed that should fail, what failed that should pass, and which checks the bare model already passes cleanly without the skill.
3. **Teach the judge what good and bad feel like (`judge.md`):** For subjective, coaching, creative, or craft skills, mechanical checklists miss quality and cold judges default toward polite, slightly polished answers. Present contrasting anonymized outputs across fresh inputs (such as bare vs. skill or multiple models) and ask the user to label each `PASS`, `MID`, or `FAIL` with a one-line reason.
   Distill those labels into `judge.md` beside `cases.json` with short contrastive excerpts showing polished mediocrity (`FAIL`/`MID`), ungrounded hype (`FAIL`), and genuine quality (`PASS`). `grade_evals.py` loads `judge.md` automatically for both rubric grading and `--compare`.
4. Drop tautologies and criteria that exclude equally valid solutions. Vary a deciding fact and an irrelevant detail to check discrimination.
5. **Verify judge alignment before freezing:** Copy a passing output, plant the exact defect a check guards, and confirm the check fails the broken copy while citing the defect. Match each human label to a single attempt and expectation, e.g. `[{"case_id":"brief","config":"skill","run":"run-1","text":"Cites the memo","passed":true}]`. Include `config` and `run` for comparisons and repeats. Check agreement with the judge using this command.

```text
uv run "{skill-root}/scripts/grade_evals.py" --calibrate <run-dir> --labels <labels.json>
```

Inspect `tpr`, `tnr`, and `mismatches`, refining `judge.md` exemplars, ambiguous assertions, or the cross-family judge harness until verdicts agree with human labels. Freeze `cases.json` and `judge.md`, and treat scores as settled only after calibration closes.

For conversational skills use actual follow-ups and `session: fresh` after installation. Include stopping, correction and reuse of approved state. For agent comparisons keep policy evidence equal and vary role, voice, standing facts and synthetic history separately. For overrides include a clean sibling and a higher-priority exception.
