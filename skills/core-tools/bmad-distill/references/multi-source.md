1. Count each readable source file separately if the user requests one note per file or the total size of the directory's source text is {{ workflow.size_threshold_kb }} kB or more. Otherwise count the directory as one source.

   Spawn one subagent per readable source in parallel with fresh context (no inherited conversation history). Send exactly the prompt below. Fill in the chosen purpose and absolute paths, using a unique output path per note. Omit the URL and extracted text fields when they don't apply.

   > Read and follow `{{ rendered("references/source-note.md") }}`.
   >
   > - `source` = `<local source path>`
   > - `output_note_path` = `<note path>`
   > - `purpose` = `<understanding or coordination>`
   > - `original_url` = `<original URL>`
   > - `extracted_text` = `<extracted text path>`

   If subagents are unavailable, follow the same prompt yourself.

   If a subagent returns `reviewed: false`, follow the review instructions in `{{ rendered("references/source-note.md") }}` for that note yourself.

   If only one note results or the user requested only per-source notes, skip to Finish. Otherwise use the reviewed notes as inputs and follow `{{ rendered("references/distill.md") }}`.
{% include "references/combine.md" %}
   - Write the Markdown body with your editor. Then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<combined note>" --title "<title>" --description "<one line>" --source-note "<first note>" --source-note "<second note>"`. Repeat `--source-note` for each additional note. The script preserves the body and makes local paths relative to the note.
3. Use the following prompt for the combined review.
{% include "references/review-prompt.md" %}

   {{ workflow.combined_review_handoff | trim | indent(3) }}

   Wait for the review. Check each finding against the originals before editing, fix real issues, and record genuine cross-source conflicts inline.

## Finish

- **Interactive:** If you wrote a combined note, report only `Distilled: [<combined note title>](path)`. Otherwise, report one line per source: `Distilled: [source](path) — <source description in ≤30 tokens> — into [note](path)`. Add a `Skipped: ...` line if any inputs were skipped. Do not recap the notes or review results.
- **Headless:** After saving all edits, count `Unsettled:` markers in each note. End with one JSON object: `{"note": "<combined>", "unsettled": <count>, "notes": [{"note": "<path>", "source": "<path>", "unsettled": <count>}]}`. Omit the top-level `note` and `unsettled` if there is no combined note, and add `"skipped": ["<input>"]` when any inputs were skipped.
