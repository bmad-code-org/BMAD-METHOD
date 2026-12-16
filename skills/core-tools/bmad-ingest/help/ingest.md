---
title: "Processing Raw Inputs with Ingest"
when: "Transcripts, threads, memos, research reports, brainstorms, multiple sources"
tags: [ingest, transcripts, threads, voice-memos, research, brainstorming, multi-source, combine, synthesis]
related: [bmad-shard-pro/shard-pro, core-tools/team-adoption]
---

# Processing Raw Inputs with Ingest

`bmad-ingest` condenses sprawling sources (transcripts, threads, voice memos, long reports) into concise notes you can pass to the next session without blowing up its context window.

## When to use ingest vs. shard-pro

- **Use `bmad-ingest`** to condense messy or oversized inputs into short notes for the next session.
- **Use `bmad-shard-pro`** when keeping and editing a structured >50 kB reference/spec verbatim.

## Multiple sources

- Passing multiple sources creates a condensed note for each and then writes a united note.
- The united note is structured top-down as a pyramid (governing thoughts, claim-headed themes, and numbered points with inline conflicts and clickable raw citations), tracks later updates, and keeps granular detail in the per-source notes.

## Outputs and templates

- **Source:** Stored unchanged in `{output_folder}/raw/` (or kept in place if already inside the repo). Set `raw` outside source control via `bmad-customize` for sensitive recordings.
- **Note:** Written into the calling workflow's `sources/` folder or `{output_folder}/notes/`, with every claim linked to its timestamp, message, or section.
- **Templates:** Core tools ships `meeting`, `thread`, `voice-memo`, `document`, and `one-on-one`; installed modules may add domain templates, and teams/users can add or `extends:` templates in `_bmad/custom/ingest-templates/` (or extra folders in `workflow.template_libraries`). Templates shape per-source notes; united notes organize top-down as a pyramid.
- Supports unattended/headless invocation for single- and multi-source watchers.
