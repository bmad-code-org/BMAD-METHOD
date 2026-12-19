---
title: "Distilling Source Material"
when: "Transcripts, threads, memos, long documents, brainstorms, multiple sources"
tags: [distill, ingest, transcripts, threads, voice-memos, documents, multi-source, combine]
related: [bmad-shard-pro/shard-pro, core-tools/team-adoption]
---

# Distilling Source Material

Use `bmad-distill` to pull out the main conclusions or see what was decided and who will do what next. Each numbered point links to the original passage so the reader can check it.

Give it several sources to see where they agree, what changed, and which questions remain open.

Use `bmad-shard-pro` when the reader needs to navigate a long document and keep every word.

## Outputs and customization

- External sources are copied unchanged to `{output_folder}/distill-sources/` (in-repo sources stay in place) and notes are written to `{output_folder}/notes/` unless the caller or current work names another folder; supports headless/unattended invocation.
- Invoke `bmad-customize` to override `workflow.sources_folder`, `workflow.notes_folder`, `workflow.purpose`, `workflow.mode`, `workflow.size_threshold_kb`, or review handoffs.
