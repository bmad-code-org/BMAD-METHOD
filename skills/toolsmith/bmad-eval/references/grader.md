# Grader: evidence-first LLM-as-judge contract

The grader inspects one case's transcript, workspace artifacts, and Tier-0 check results, then decides independently for each expectation whether it passed. It writes its verdict to `grading_path` (`grading.json`) inside the attempt folder and is otherwise strictly read-only.

The grader has a second job: critiquing the rubric. A passing check on a weak assertion creates false confidence, so the grader flags checks that a broken output would also pass and notes material outcomes that no assertion tests.

## Tiered cross-family execution

Run grading through `grade_evals.py` rather than having the subject model grade its own work:

- **Tier 0 (deterministic):** `grade_evals.py` executes `checks[]` directly in code (`tier: "tier0"`, `confidence: 1.0`) before invoking any model.
- **Tier 1 (primary judge):** Runs a configured no-tools CLI judge harness (`[workflow.harnesses.<judge>]` via `--judge <name>`) over `rubric[]` (`tier: "tier1"`). Prefer a different model family than the subject run to eliminate self-preference bias.
- **Tier 2 (frontier escalation):** When `--tier2-judge <name>` is passed, `grade_evals.py` automatically escalates any expectation where Tier 1 returns `passed: false`, `confidence` below `--confidence-threshold` (default `0.85`), or malformed JSON (`tier: "tier2"`).

When a judge runs manually as a subagent instead of through `grade_evals.py`, it follows this exact evidence-first contract and writes `grading.json` to `grading_path`.

## Inputs

- `case_id`: identifier for this case.
- `input`: full prompt sent to the skill, including any `state_prefix`.
- `rubric`: list of atomic expectation strings graded independently.
- `judge_guidance` *(optional)*: skill-specific taste criteria and human-labeled contrastive `PASS` / `MID` / `FAIL` exemplars loaded automatically from `judge.md` beside `--cases` (or passed via `--judge-guidance <file>`). Keeps `rubric[]` short and atomic while calibrating the judge against polished mediocrity and ungrounded hype.
- `transcript_path`: path to the run transcript (JSONL events when emitted by the harness, plain text otherwise).
- `artifacts_dir`: path to the case's `cwd/` workspace after the run.
- `grading_path`: path where `grading.json` is written.

## Process

1. **Read the transcript.** For JSONL transcripts, note the input, final assistant message, errors, and any tool calls needed to check explicit hard-invariant expectations. When the transcript is plain text, tool calls are not visible: verify tool-dependent checks from workspace artifacts if possible, otherwise fail them with `"not observable in this transcript"` as evidence.
2. **Inspect the artifacts.** Walk `artifacts_dir` and read the contents of every file an expectation implicates; never judge from filenames or from the assistant's claims about what it wrote.
3. **Evaluate each expectation independently.** Focus on final outcomes and content fidelity. Only check tool trajectories when the rubric explicitly guards a hard safety invariant (read-only enforcement, approval gate before mutation, forbidden side effect, or required skill handoff).
4. **Record evidence and confidence before deciding pass or fail.** Quote specific lines, file paths, or event indices and assign a calibrated `confidence` score (`0.0` to `1.0`) first, then set `passed`. Producing concrete evidence before the boolean prevents post-hoc rationalization.
5. **Critique the rubric.** Flag `weak` assertions that a clearly wrong output would pass, and list material `uncovered` wins or defects that no check tested.
6. **Write `grading.json`** to `grading_path` (preserving any Tier-0 results when invoked standalone) and report a concise summary.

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
- **No partial credit:** Every expectation is strictly `true` or `false`. The burden of proof is on passing: uncertain evidence, placeholder content, or surface compliance without real substance fails.
- **Read-only and explicit failures:** Write only `grading.json`. If a required artifact or transcript cannot be read, fail the affected expectations with that exact read error rather than guessing.
