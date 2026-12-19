{% include "references/distill.md" %}

1. Read all readable source text in full, including every source file in each directory.
{% include "references/combine.md" %}
   - Write the Markdown body with your editor. Then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<combined note>" --title "<title>" --description "<one line>" --source "<first source>" --source "<second source>"`. Repeat `--source` for each additional original. The script preserves the body and makes local paths relative to the note.
3. Use the following prompt for the combined review.
{% include "references/review-prompt.md" %}

   {{ workflow.combined_review_handoff | trim | indent(3) }}

   Wait for the review. Check each finding against the originals before editing, fix real issues, and record genuine cross-source conflicts inline.

## Finish

- **Interactive:** Report only `Distilled: [<combined note title>](path)`, plus a `Skipped: ...` line if any inputs were skipped. Do not recap the note or review results.
- **Headless:** End with one JSON object: `{"note": "<combined>", "unsettled": <count>}`. Add `"skipped": ["<input>"]` when any inputs were skipped.
