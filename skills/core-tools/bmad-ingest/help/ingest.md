---
title: "Processing Raw Inputs with Ingest"
when: "Transcripts, threads, memos, multi-source synthesis, templates, notes"
tags: [ingest, transcripts, notes, raw, templates, voice-memos, citations, multi-source, synthesis]
related: [bmad-shard-pro/shard-pro, core-tools/team-adoption]
---

# Processing Raw Inputs with Ingest

`bmad-ingest` turns raw unstructured input (meeting transcripts, threads, voice memos, long reports) into concise, cited notes containing decisions, action items, open questions, and key points.

## When to use ingest vs. shard-pro

- **Use `bmad-ingest`** when extracting what matters from messy/conversational raw sources before running planning skills so downstream sessions read short cited notes instead of raw dumps.
- **Use `bmad-shard-pro`** when keeping and editing a structured >50 KB reference/spec verbatim.

## Multiple sources

- Passing several separate recordings, threads, or documents ingests and verifies each input individually into one shared folder, then adds a united note by default.
- The united note deduplicates shared takeaways in top-down order with inline raw citations, reflects chronological updates, isolates open conflicts, and undergoes a coverage check against the per-source notes.
- Ask for separate notes only when you want per-source extraction without a united note.
- When the raw pile is a rough idea worth stress-testing, the run can offer `bmad-forge-idea` afterward.

## Outputs and templates

- **Original:** Stored unchanged in `{output_folder}/raw/` (or kept in place if already inside the repo). Set `raw` outside source control via `bmad-customize` for sensitive recordings.
- **Note:** Written into the calling workflow's `sources/` folder or `{output_folder}/notes/`, with every claim cited to timestamp, message, or section and a final completeness check against the raw.
- **Templates:** Core tools ships `meeting`, `thread`, `voice-memo`, `document`, and `one-on-one`; installed modules may add domain templates, and teams/users can add or `extends:` templates in `_bmad/custom/ingest-templates/` (or extra folders in `workflow.template_libraries`). Templates govern per-source notes, while united notes use flexible topic headings.
- Supports unattended/headless invocation for single- and multi-source watchers.
