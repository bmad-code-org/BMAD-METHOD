## Multi-source workflow

1. **Distill each source first.**
   - For several or long sources, spawn parallel subagents when available, passing `{{ rendered("references/distill.md") }}` directly (without reading it first) and:
     - `source`: `<source path or URL>`
     - `target_source_path`: `<pre-assigned unique path in sources folder from filename/URL slug, if external>`
     - `output_note_path`: `<pre-assigned unique note path from filename/URL slug>`
     - return `note`, `source`, `unsettled`, and `reviewed` (`true`/`false`)
   - For any source returning `reviewed: false` (because nested subagents are not available), spawn an independent review subagent passing `{{ rendered("references/review.md") }}` directly (without reading it first) plus `note` and `sources`, then verify findings against the source and apply real fixes before step 2.
   - Only if there are no subagents at all, read `{{ rendered("references/distill.md") }}` and follow it directly for each readable source.
   - Skip unreadable sources and list them at Finish rather than stopping the rest. If the user asked for per-source notes only, skip straight to Finish.
2. **Combine into one note** named `YYYY-MM-DD-<topic-slug>.md` in the note folder (dated by the latest `source_date`, undated if none; `-2`, `-3` on collision).
   - Read `{{ rendered("references/distill.md") }}` if not already in context and apply its Structure and Fidelity and voice rules to the combined note.
   - **Frontmatter:** `title`, `description` (one line), `distilled` (today), `sources` (relative source paths, or URLs when no local copy exists), and `notes` (relative per-source note paths).
   - **Combine across sources:** Merge overlapping points into one numbered point citing every supporting source. Read dated sources oldest to newest to resolve reversals.
   - **Cross-source conflicts:** Mark unresolved cross-source disagreements inline (`Unsettled: ...`); leave single-source ambiguities and supporting detail in the per-source notes.
3. **Independent review of the combined note.** Spawn an independent subagent (or parallel subagents for large sets) passing `{{ rendered("references/review.md") }}` directly (without reading it first) and:
   - `note`: `<combined note path>`
   - `source_notes`: `<per-source note paths>`
   - `sources`: `<underlying source paths for spot-checking>`

   Only if there are no subagents at all, read `{{ rendered("references/review.md") }}` and run a separate review pass yourself. Check each finding against the per-source note (and source if needed) before editing, fix real issues, and record genuine cross-source conflicts inline rather than picking a side.

## Finish

- **Interactive:** Report the combined note path (if written), each per-source note and source path, and any skipped sources.
- **Headless:** End with one JSON object: `{"note": "<combined>", "notes": [{"note": "<path>", "source": "<path>", "unsettled": <count>}]}`. Omit `note` when only per-source notes were requested, and add `"skipped": ["<source>"]` when any sources were skipped.
