# Comparator: blind position-swapped pairwise A/B

Use pairwise comparison for `baseline` (skill vs bare), `variant` (full vs stripped or prior version), and subjective craft quality (facilitation, coaching, prose, design judgment) where direct side-by-side preference captures quality differences that binary checks miss.

## Running blind comparison

Execute pairwise judging through a cross-family judge harness recorded under `[workflow.harnesses.<judge>]`:

```text
uv run "{skill-root}/scripts/grade_evals.py" \
  --compare <config-a-dir> <config-b-dir> --cases <cases-file> \
  --judge <harness-name> [--judge-guidance <file>] [--workers N] [--output <path>]
```

`grade_evals.py` compares every case shared by `<config-a-dir>` and `<config-b-dir>`, auto-loading any `judge.md` beside `<cases-file>` (or `--judge-guidance`) so preference reflects calibrated domain taste rather than surface polish, writes `comparison.json`, and prints aggregate win, tie, and consistency counts on stdout.

## Blind dual-permutation protocol

LLM judges exhibit position bias, often preferring whichever candidate appears first. Every case runs twice in swapped order to cancel that bias:

1. **Anonymize both arms.** Strip config names, identifying paths and run metadata. Compare the two outputs on the same input and rubric. Check claims against approved `source_files` and give neither output credit for the supplied notes.
2. **Swap positions:** Run Pass 1 presenting `(A, B)` and Pass 2 presenting `(B, A)` with identical instructions and zero shared state between passes.
3. **Cite evidence before picking a winner:** On each pass, write concrete comparative `evidence` referencing both outputs before setting `winner` (`"A"`, `"B"`, or `"tie"`). Accept unexpected solutions. Prefer a better result for the consumer. Ignore polish and length when substance ties.
4. **Reconcile both passes:**
   - Both passes select the same underlying deliverable → `a` or `b`
   - Both passes select `tie` → `tie`
   - Passes disagree (for example, both pick whichever output came first) → `inconsistent`

High `inconsistent` rates signal either a genuine near-tie or a judge sensitive to presentation order. Inspect inconsistent cases directly or re-run `--compare` with a stronger cross-family judge harness rather than forcing a tiebreak.

## Post-hoc unblinded analyzer

Run this diagnostic step only **after** blind verdicts are locked in `comparison.json`. Never adjust blind scores retroactively.

Reveal which arm was `baseline`/`bare` versus `skill`/`variant`, then inspect transcripts, workspace artifacts, and `timing.json` for wins, losses, and `inconsistent` cases across four lenses:

- **Obligations:** Which artifacts or steps protect evidence, approvals or a downstream consumer? Separate their value from the answer itself.
- **Clarity and usability:** Can the downstream consumer act on the winning output directly without follow-up clarification or decoding filler?
- **Failure awareness:** Which arm handled messy inputs, missing prerequisites, or conflicting fixture details more honestly?
- **Cost:** Which approach preserves outcomes with less user intervention, maintenance or execution cost? Account for useful adaptations and unnecessary constraints.

Distill patterns that repeat across multiple cases into generalizable skill improvements (load and read `references/self-improvement.md` in full to iterate on the skill). Ignore one-off stylistic differences so edits do not overfit to single prompts.

Compare only completed attempts on the same input, fixtures, criteria and repetition. Supply evidence about both A and B. Check for identifying text in deliverables before calling a comparison blind. Leave disagreement unresolved. Exclude incomplete pairs and report the count.
