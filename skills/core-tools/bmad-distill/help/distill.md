---
title: "Distilling Source Material"
when: "Whole documents, transcripts, threads, research reports, collections and updates"
tags: [distill, ingest, notes, transcripts, reports, combine, resume, refresh]
related: [bmad-shard-pro/shard-pro, bmad-deep-recon/research]
---

# Distilling Source Material

Give `bmad-distill` one or more sources for a concise account of the entire selection. The note opens with the main conclusion. Each heading states the takeaway its points support. Each numbered point covers one claim and links to the original passages needed to check it. Calculated dates cite both the source date and the relative wording.

Distill numbers text originals so each point can cite exact lines. It rejects broken paths, missing or invalid line numbers, and passages containing only blanks or Markdown headings. Extracted material uses the original page, section or timestamp.

Reviewers compare each point with its cited passages, checking qualifications, corrections and conditional offers.

Use `bmad-deep-recon` to investigate specific factual questions. Use `bmad-shard-pro` to preserve every word and make a long document navigable.

## Collections

Ask for one note per file, a combined overview or both. Directories include nested files. Specify which files to include or exclude, especially when a folder contains drafts alongside approved copies. For mixed material, decisions and open actions lead the overview.

Large collections get intermediate notes when the source notes cannot fit together. To resume or update a multi-source run, name the note folder. Distill reuses verified notes, rebuilds affected summaries and preserves manually edited outputs. Keep the hidden `.distill/` state beside the notes. A single or direct run has no saved collection.

## Outputs and customization

In-project sources stay in place. External copies default to `{output_folder}/distill-sources/`. Notes default to `{output_folder}/notes/` unless the caller or current work names another folder. Headless runs return JSON.

Invoke `bmad-customize` with a `workflow` key to change defaults.

- `purpose` selects `auto` per note, `coordination` for actions first or `understanding` for main ideas.
- `mode` selects `auto`, `single`, `direct` from originals or `multi` from reviewed notes. `size_threshold_kb` defaults to 200 decimal kB.
- `include` and `exclude` accept patterns. `subagents` limits concurrent workers to `none` (inline), `low` (2), `normal` (3, default) or `high` (6).
- `notes_folder`, `sources_folder` and `note_fields` control storage and extra metadata defaults such as `owner=team`.
- `source_review_handoff` and `combined_review_handoff` can send reviews to another session.
