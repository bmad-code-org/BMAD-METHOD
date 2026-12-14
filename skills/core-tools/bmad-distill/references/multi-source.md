## Multi-source workflow

1. **Distill each source first** so granular proof is preserved before combining them.
   - For several or long sources, spawn parallel subagents when available, passing `{{ rendered("references/distill.md") }}` directly (without reading it first) and:
     - `source`: `<input path or URL>`
     - `target_source_path`: `<pre-assigned path in sources folder, if external>`
     - `output_note_path`: `<pre-assigned note path>`
     - `persistent_facts`: `<if any>`
     - return `note`, `source`, `unsettled`, and `reviewed` (`true`/`false`)
   - For any source returning `reviewed: false` (hosts that disallow nested subagents), spawn an independent review subagent passing `{{ rendered("references/review.md") }}` directly (without reading it first) plus `note` and `sources`, then verify findings against the source and apply real fixes before step 2.
   - Only if your host has no subagents, read `{{ rendered("references/distill.md") }}` and follow it directly for each readable source.
   - Skip unreadable inputs and list them at Finish rather than stopping the rest. If the user asked for separate notes only, skip straight to Finish.
2. **Unite into one note** named `YYYY-MM-DD-<topic-slug>.md` in the note folder (dated by the latest input, undated if none has a date; `-2`, `-3` on collision).
   - Read `{{ rendered("references/distill.md") }}` if not already in context and apply its Structure and Fidelity and voice rules to the united note.
   - **Frontmatter:** `title`, `description` (one line), `distilled` (today), `sources` (relative source paths, or URLs when no local copy exists), and `notes` (relative per-source note paths).
   - **Synthesize across sources:** Merge overlapping points into one numbered item citing every supporting source. Read dated sources oldest to newest so reversals show the final state and note what changed.
   - **Cross-source conflicts:** Put unresolved disagreements directly on the point they affect (`Unsettled: ...`), naming sources in prose when they conflict; leave single-source ambiguities in their per-source notes. Keep granular proof, examples, and deep tables in the per-source notes.
3. **Independent review of the united note.** Spawn an independent subagent (or parallel subagents for large sets) passing `{{ rendered("references/review.md") }}` directly (without reading it first) and:
   - `note`: `<united note path>`
   - `source_notes`: `<per-source note paths>`
   - `sources`: `<underlying source paths for spot-checking>`

   Only if your host has no subagents, read `{{ rendered("references/review.md") }}` and run a separate review pass yourself. Check each finding against the per-source note (and source if needed) before editing, fix real issues, and record genuine cross-source conflicts inline rather than picking a side.

## Finish

- **Interactive:** Report the united note path (if written), each per-source note and source path, and any skipped inputs.
- **Headless:** End with one JSON object: `{"note": "<united>", "notes": [{"note": "<path>", "source": "<path>", "unsettled": <count>}]}`. Omit `note` for separate-only runs, and add `"skipped": ["<input>"]` when any inputs were skipped.
