---
title: "Processing Raw Inputs with Ingest"
when: "Transcripts, threads, memos, multiple sources, templates, notes"
tags: [ingest, transcripts, notes, raw, templates, voice-memos, citations, multi-source, combine]
related: [bmad-shard-pro/shard-pro, core-tools/team-adoption]
---

# Processing Raw Inputs with Ingest

`bmad-ingest` turns raw unstructured input (meeting transcripts, threads, voice memos, long reports) into concise, cited notes containing decisions, action items, open questions, and key points.

## When to use ingest vs. shard-pro

- **Use `bmad-ingest`** when extracting what matters from messy/conversational raw sources before running planning skills so downstream sessions read short cited notes instead of raw dumps.
- **Use `bmad-shard-pro`** when keeping and editing a structured >50 KB reference/spec verbatim.

## Multiple sources

- Passing multiple originals ingests and reviews each one into the same folder, then writes a united note by default (ask for separate notes only to skip it).
- The united note puts main takeaways first, merges overlapping points with inline raw citations, tracks later updates, separates open conflicts, and is checked against the per-source notes for anything dropped.

## Outputs and templates

- **Original:** Stored unchanged in `{output_folder}/raw/` (or kept in place if already inside the repo). Set `raw` outside source control via `bmad-customize` for sensitive recordings.
- **Note:** Written into the calling workflow's `sources/` folder or `{output_folder}/notes/`, with every claim cited to timestamp, message, or section and a final completeness check against the raw.
- **Templates:** Core tools ships `meeting`, `thread`, `voice-memo`, `document`, and `one-on-one`; installed modules may add domain templates, and teams/users can add or `extends:` templates in `_bmad/custom/ingest-templates/` (or extra folders in `workflow.template_libraries`). Templates shape per-source notes; united notes use topic headings that fit the material.
- Supports unattended/headless invocation for single- and multi-source watchers.
