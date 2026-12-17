## Multi-source workflow

1. When subagents are available, distill the sources in parallel by spawning one subagent per source with fresh context (no inherited conversation history). Pass `{{ rendered("references/distill.md") }}` directly (without reading it first) and:
   - `source`: `<source path or URL>`
   - `target_source_path`: `<pre-assigned unique path in sources folder from filename/URL slug, if external>`
   - `output_note_path`: `<pre-assigned unique note path from filename/URL slug>`
   - return `note`, `source`, `unsettled`, and `reviewed` (`true`/`false`)

   For each source returning `reviewed: false`, spawn a review subagent with fresh context. Pass `{{ rendered("references/review.md") }}` directly (without reading it first) plus `note` and `sources`. Verify findings against the source, apply real fixes, and update that note's `unsettled` count before step 2.

   Only if there are no subagents at all, read `{{ rendered("references/distill.md") }}` and follow it directly for each source.

   If any source is unreadable, report it and stop. If the user asked for per-source notes only, skip straight to Finish.
2. Combine into one note named `YYYY-MM-DD-<topic-slug>.md` in the note folder (dated by the latest `source_date`, undated if none; `-2`, `-3` on collision).
   - Read `{{ rendered("references/distill.md") }}` if not already in context and apply its Structure and Fidelity and voice rules to the combined note.
   - Merge overlapping points into one numbered point citing every supporting source. Read dated sources oldest to newest to resolve reversals.
   - Mark unresolved cross-source disagreements inline (`Unsettled: ...`); leave single-source ambiguities and supporting detail in the per-source notes.
   - After writing the combined Markdown body with your editor, run `uv run "{skill-root}/scripts/set_frontmatter.py" "<combined note>" --title "<title>" --description "<one line>" --source-note "<first note>" --source-note "<second note>"`. Repeat `--source-note` for each additional note. The script preserves the body and makes local paths relative to the combined note.
3. Spawn a review subagent (or parallel subagents for large sets) with fresh context to check the combined note, passing `{{ rendered("references/review.md") }}` directly (without reading it first) and:
   - `note`: `<combined note path>`
   - `source_notes`: `<per-source note paths>`
   - `sources`: `<underlying source paths for spot-checking>`

   Only if there are no subagents at all, read `{{ rendered("references/review.md") }}` and run a separate review pass yourself. Check each finding against the per-source note (and source if needed) before editing, fix real issues, and record genuine cross-source conflicts inline rather than picking a side.

## Finish

- **Interactive:** Report one line per source: `Distilled: [source](path) — <source description in ≤30 tokens> — into [note](path)`. Link the combined note on its own line if written. Do not recap the notes or review results.
- **Headless:** End with one JSON object: `{"note": "<combined>", "unsettled": <count>, "notes": [{"note": "<path>", "source": "<path>", "unsettled": <count>}]}`. Omit `note` and top-level `unsettled` when only per-source notes were requested.
