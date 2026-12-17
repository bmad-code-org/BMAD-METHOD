---
title: "Distilling Source Material"
when: "Transcripts, threads, memos, long documents, brainstorms, multiple sources"
tags: [distill, ingest, transcripts, threads, voice-memos, documents, multi-source, combine]
related: [bmad-shard-pro/shard-pro, core-tools/team-adoption]
---

# Distilling Source Material

`bmad-distill` distills sprawling sources (transcripts, threads, voice memos, long documents) into concise notes structured top-down by the pyramid principle so a person or agent can read and act on them point by point without re-reading the sources.

## When to use distill vs. shard-pro

- **Use `bmad-distill`** to distill messy or oversized sources into short notes for the next session.
- **Use `bmad-shard-pro`** when keeping and editing a structured >50 kB reference/spec verbatim.

## Single vs. multiple sources

- **Single source:** Preserves the source untouched and writes one top-down note (main conclusion first, takeaway-headed groups, numbered points, inline unsettled points, and clickable relative links back to the source).
- **Multiple sources:** Distills each source into its own note first, then combines them into one top-down note that reconciles reversals chronologically, flags cross-source conflicts inline, and keeps supporting detail in the per-source notes.

## Storage and customization

- **Sources:** Stored unchanged in `{output_folder}/distill-sources/` (or kept in place if already inside the project). Override `workflow.sources_folder` via `bmad-customize` to keep sensitive recordings outside source control.
- **Notes:** Written into the caller's folder, an active document folder, or `{output_folder}/notes/` (overridable via `workflow.notes_folder`).
- To have a different model or tool review source notes or the combined note, invoke `bmad-customize` and set `workflow.source_review_handoff` or `workflow.combined_review_handoff` independently.
- Supports unattended/headless invocation for single- and multi-source runs.
