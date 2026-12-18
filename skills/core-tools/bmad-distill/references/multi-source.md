Stop and report any unreadable source.

1. Count each source file separately if the user requests one note per file or the total size of the directory's source text is {{ workflow.size_threshold_kb }} kB or more. Otherwise count the directory as one source.

   Distill one note per source in parallel. Give each subagent fresh context (no inherited conversation history), `{{ rendered("references/source-note.md") }}`, the local source path, the original URL if fetched, and a unique `output_note_path`. If subagents are unavailable, follow those instructions yourself.

   If a subagent returns `reviewed: false`, follow the review instructions in `{{ rendered("references/source-note.md") }}` for that note yourself.

   If only one note results or the user requested only per-source notes, skip to Finish. Otherwise use the reviewed notes as inputs and follow `{{ rendered("references/distill.md") }}`.
{% include "references/combine.md" %}
   - Write the Markdown body with your editor. Then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<combined note>" --title "<title>" --description "<one line>" --source-note "<first note>" --source-note "<second note>"`. Repeat `--source-note` for each additional note. The script preserves the body and makes local paths relative to the note.
3. Replace `{prompt}` with the quoted text below, filling in absolute paths. Open the review instructions only if you do the review yourself.

   > Follow `{{ rendered("references/review.md") }}` with `note` = `<combined note path>`, `source_notes` = `<per-source note paths>` and `sources` = `<local source paths for spot-checking>`.

   {{ workflow.combined_review_handoff | trim | indent(3) }}

   Wait for the review. Check each finding against the originals before editing, fix real issues, and record genuine cross-source conflicts inline.

## Finish

- **Interactive:** If you wrote a combined note, report only `Distilled: [<combined note title>](path)`. Otherwise, report one line per source: `Distilled: [source](path) — <source description in ≤30 tokens> — into [note](path)`. Do not recap the notes or review results.
- **Headless:** After saving all edits, count `Unsettled:` markers in each note. End with one JSON object: `{"note": "<combined>", "unsettled": <count>, "notes": [{"note": "<path>", "source": "<path>", "unsettled": <count>}]}`. Omit the top-level `note` and `unsettled` if there is no combined note.
