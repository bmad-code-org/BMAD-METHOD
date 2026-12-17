Stop and report any unreadable source.

1. Count a supplied directory as one source if its files total less than {{ workflow.size_threshold_kb }} kB. Otherwise count each file separately.

   Distill one note per source in parallel. Give each subagent fresh context (no inherited conversation history), `{{ rendered("references/source-note.md") }}`, one source path or URL and a unique `output_note_path`. If subagents are unavailable, follow those instructions yourself. If a subagent returns `reviewed: false`, run the source-note review for that note yourself.

   If only one note results or the user requested only per-source notes, skip to Finish. Otherwise read and follow `{{ rendered("references/distill.md") }}` to combine the reviewed notes.
{% include "references/combine.md" %}
   - Write the Markdown body with your editor. Then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<combined note>" --title "<title>" --description "<one line>" --source-note "<first note>" --source-note "<second note>"`. Repeat `--source-note` for each additional note. The script preserves the body and makes local paths relative to the note.
3. Fill in absolute paths in the reviewer prompt (`{prompt}`). Pass the instruction file by path without reading it first.

   > Follow `{{ rendered("references/review.md") }}` with `note` = `<combined note path>`, `source_notes` = `<per-source note paths>` and `sources` = `<original source paths for spot-checking>`.

   {{ workflow.combined_review_handoff | trim | indent(3) }}

   Wait for the review. Check each finding against the originals before editing, fix real issues, and record genuine cross-source conflicts inline.

## Finish

- **Interactive:** Report one line per source: `Distilled: [source](path) — <source description in ≤30 tokens> — into [note](path)`. Link the combined note on its own line if written. Do not recap the notes or review results.
- **Headless:** After saving all edits, count `Unsettled:` markers in each note. End with one JSON object: `{"note": "<combined>", "unsettled": <count>, "notes": [{"note": "<path>", "source": "<path>", "unsettled": <count>}]}`. Omit the top-level `note` and `unsettled` if there is no combined note.
