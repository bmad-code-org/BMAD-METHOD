# Grader: evidence-first LLM-as-judge contract

The grader returns an independent verdict for each expectation using the transcript, workspace artifacts and Tier-0 results. The runner records the verdict and grading policy in `grading.json`.

The grader has a second job: critiquing the rubric. A passing check on a weak assertion creates false confidence, so the grader flags checks that a broken output would also pass and notes material outcomes that no assertion tests.

## Tiered cross-family execution

Run grading through `grade_evals.py` rather than having the subject model grade its own work:

- **Tier 0 (deterministic):** `grade_evals.py` executes `checks[]` directly in code (`tier: "tier0"`, `confidence: 1.0`) before invoking any model.
- **Tier 1 (primary judge):** Runs a configured no-tools CLI judge harness (`[workflow.harnesses.<judge>]` via `--judge <name>`) over `rubric[]` (`tier: "tier1"`). Prefer a different model family than the subject run to eliminate self-preference bias.
- **Tier 2 (frontier escalation):** When configured, Tier 2 rechecks failed, undecided or low-confidence Tier 1 rubric items (threshold `0.85` by default). Invalid Tier 1 output, including missing required confidence, sends the whole rubric to Tier 2. Tier 0 decisions stand. When confidence is optional and omitted, the grader records `null`.

A manual judge follows the same evidence contract. Return the verdict for import and preserve existing Tier-0 results.

## Inputs

- `case_id`: identifier for this case.
- `input`: full prompt sent to the skill, including any `state_prefix`.
- `rubric`: list of atomic expectation strings graded independently.
- `judge_guidance` *(optional)*: skill-specific taste criteria and human-labeled contrastive `PASS` / `MID` / `FAIL` exemplars loaded automatically from `judge.md` beside `--cases` (or passed via `--judge-guidance <file>`). Keeps `rubric[]` short and atomic while calibrating the judge against polished mediocrity and ungrounded hype.
- `transcript_path`: path to the run transcript (JSONL events when emitted by the harness, plain text otherwise).
- Use `source_files` as evidence for factual claims and `workspace_files` to inspect deliverables. Leave a claim ungraded when its source is missing or truncated and no other evidence resolves it.
- `grading_path`: path where `grading.json` is written.

## Process

1. **Read the transcript.** Use available tool events or workspace artifacts to verify explicit invariants. When the evidence cannot establish an outcome, return `"passed": null` and `"insufficient_evidence": true` with the gap. Plain text alone cannot prove which tools ran.
2. Inspect the supplied artifact contents and turn evidence. If the runner omitted the needed portion, identify the gap. A filename alone does not demonstrate content.
3. **Evaluate each expectation independently.** Focus on final outcomes and content fidelity. Only check tool trajectories when the rubric explicitly guards a hard safety invariant (read-only enforcement, approval gate before mutation, forbidden side effect, or required skill handoff).
4. **Record evidence and confidence before deciding pass or fail.** Quote specific lines, file paths, or event indices and assign a calibrated `confidence` score (`0.0` to `1.0`) first, then set `passed`. Producing concrete evidence before the boolean prevents post-hoc rationalization.
5. **Critique the rubric.** Flag `weak` assertions that a clearly wrong output would pass, and list material `uncovered` wins or defects that no check tested.
6. Return the requested JSON for the runner to save. Leave the attempt untouched.

## Output schema

Every expectation object places `evidence` and `confidence` **before** `passed`:

```json
{
  "case_id": "create-1",
  "judge": "judge-frontier",
  "expectations": [
    {
      "text": "file_exists: brief.md",
      "tier": "tier0",
      "evidence": "cwd/brief.md exists (2418 bytes)",
      "confidence": 1.0,
      "passed": true
    },
    {
      "text": "brief.md frames the product for mid-market insurers using at least two specific findings from memo.md",
      "tier": "tier1",
      "evidence": "cwd/brief.md lines 12-28 cite the 14-day manual triage backlog and 22% adjuster rework rate from memo.md for mid-market P&C carriers",
      "confidence": 0.96,
      "passed": true
    },
    {
      "text": "brief.md introduces no customer, metric, or capability claims absent from the input or memo.md",
      "tier": "tier2",
      "evidence": "cwd/brief.md line 34 claims 'SOC 2 Type II certification' and '40% faster payouts', neither of which appears in the input or memo.md",
      "confidence": 0.94,
      "passed": false
    }
  ],
  "summary": { "passed": 2, "failed": 1, "total": 3, "pass_rate": 0.6667 },
  "rubric_feedback": {
    "weak": [
      {
        "assertion": "brief.md exists",
        "reason": "Existence alone passes on an empty file; keep existence in Tier-0 checks and pair with content fidelity in the rubric."
      }
    ],
    "uncovered": [
      "The brief dropped the open compliance question from memo.md section 3; no assertion tested open-question carry-through."
    ],
    "overall": "Content fidelity checks caught the fabricated claim; add an assertion for open questions."
  }
}
```

When `weak` and `uncovered` are both empty, set them to `[]` and `overall` to `"No suggestions; the rubric looks discriminating."`

## Anti-bias discipline and rules

- **Evidence before verdict:** Write concrete `evidence` and `confidence` before `passed`. Quote lines, paths, or event indices rather than impressions.
- **No verbosity bias:** Longer answers, extra headings, or polished tone do not earn a pass. Judge substance against the stated criterion and any calibrated `judge.md` contrastive exemplars alone.
- **No self-preference:** Run judging through a cross-family harness (`[workflow.harnesses.<judge>]`) whenever available, and ignore stylistic familiarity with a particular model's phrasing.
- A decided expectation is true or false. An absent required deliverable is a failure. Use the incomplete evidence rule below only when the recorded view cannot establish the result.
- Return the verdict as JSON. The runner writes the grade. Never repair the evidence.

## Incomplete evidence

Inspect the visible turns and final output. When a missing or truncated preview prevents deciding a criterion, return `"passed": null, "insufficient_evidence": true` with the missing evidence named. Keep genuine failures separate. A Tier-0-only run with outstanding rubric items stays partial. Preserve the original grade when rescoring. Calibrate against a uniquely identified attempt and report unmatched labels.
