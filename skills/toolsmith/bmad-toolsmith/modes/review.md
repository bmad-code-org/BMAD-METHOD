# Review

Advice, not a gate. Outcome: a prioritized report of findings on `{target}` with the user choosing what to apply. Bare paths resolve from `{skill-root}`.

Set `{target}` to the skill folder (recover `{reports_folder}` via activation steps 1 and 5 in `SKILL.md` if it left context).

## Pre-pass

Run `uv run "{skill-root}/scripts/prepass.py" "{target}"`. Both lenses read its JSON first, then every prompt and model-read asset file in the skill.

## Lenses

Evaluate `lenses/lens-craft.md` and `lenses/lens-structure.md` using the pre-pass JSON, `{target}`, `canon.md`, `lenses/standards.md`, and the return contract below:

- **Small skill (1–3 small files or under ~2,000 `total_tokens`) or subagents unavailable:** run both lenses inline, one at a time (note in the reply when subagents are unavailable).
- **Larger multi-file skill:** launch two subagents in parallel, passing each the pre-pass JSON, `{target}`, the return contract, and absolute paths to its lens file, `canon.md`, and `lenses/standards.md`.

Each lens returns only this JSON in-context, never as a file:

```json
{
  "lens": "craft | structure",
  "verdict": "<one line for this lens>",
  "findings": [
    {
      "id": "<lens>-<n>",
      "severity": "critical | high | medium | low",
      "title": "<short>",
      "location": "<file:region>",
      "evidence": "<what was observed>",
      "recommendation": "<the fix>"
    }
  ]
}
```

`lenses/lens-craft.md` adds `proposed_smallest` and `predicted_delta` on cut proposals. An empty `findings` array with a passing verdict is valid; never pad.

## Findings

Merge both returns, drop duplicates (same point in the same place), and sort by severity.

Present the verdicts (one line per lens) and findings in chat (two lines each: issue and location, then the fix), and write the same Markdown list to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-review.md`.

Offer a `bmad-eval` variant eval to measure proposed cuts (`modes/cut.md` to apply them), an eval conversation through `bmad-eval` when findings reveal behavioral or trigger risks worth measuring, and `modes/edit.md` for findings the user wants fixed; apply none unasked.
