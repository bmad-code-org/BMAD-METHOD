---
title: "Distilling Source Material"
when: "Condense documents, transcripts or collections into cited notes"
tags: [distill, ingest, transcripts, threads, voice-memos, documents, multi-source, combine]
related: [bmad-shard-pro/shard-pro, bmad-deep-recon/research]
---

# Distilling Source Material

Use `bmad-distill` to pull out the main conclusions or see what was decided and who will do what next. Each numbered point links to the original passage or figure so the reader can check it.

If a chart shows when costs break even or a diagram shows which service retries a payment, the note explains that in words. A reader can use the finding without opening the image.

The lead states the conclusions and the headings give the supporting takeaways. Source notes flag questions that could change a conclusion, decision, or next action. When you combine overviews, the new note links to each overview and lists the original sources once.

For example, Distill can summarize a handbook and flag inconsistent rules. To investigate which exceptions apply and why, use `bmad-deep-recon`. Use `bmad-shard-pro` to keep every word while making a long document easier to navigate.

For mixed sources, Distill puts decisions and open actions first in the overview. Ask for one note per file to keep the supporting research separate. Name any files or folders to skip in your request.

## Outputs and customization

- In-project sources stay in place. External copies default to `{output_folder}/distill-sources/` and notes to `{output_folder}/notes/`. Headless runs return JSON.
- Invoke `bmad-customize` to override `workflow.sources_folder`, `workflow.notes_folder`, `workflow.purpose`, `workflow.mode`, `workflow.size_threshold_kb`, `workflow.icon`, or review handoffs.
- Use `workflow.subagents` to limit concurrent writers and reviewers to two (`low`), three (`normal`, the default) or six (`high`). Use `none` to work sequentially with a separate review pass.
