Stop and report any unreadable source.

{% include "references/distill.md" %}

1. Read all originals in full, including all files in each directory.
{% include "references/combine.md" %}
   - Write the Markdown body with your editor. Then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<combined note>" --title "<title>" --description "<one line>" --source "<first source>" --source "<second source>"`. Repeat `--source` for each additional original. The script preserves the body and makes local paths relative to the note.
3. Fill in absolute paths in the reviewer prompt (`{prompt}`). Pass the instruction file by path without reading it first.

   > Follow `{{ rendered("references/review.md") }}` with `note` = `<combined note path>` and `sources` = `<original source paths>`. Read all originals in full.

   {{ workflow.combined_review_handoff | trim | indent(3) }}

   Wait for the review. Check each finding against the originals before editing, fix real issues, and record genuine cross-source conflicts inline.

## Finish

- **Interactive:** Report one line per source: `Distilled: [source](path) — <source description in ≤30 tokens> — into [note](path)`. Do not recap the note or review results.
- **Headless:** End with one JSON object: `{"note": "<combined>", "unsettled": <count>}`.
