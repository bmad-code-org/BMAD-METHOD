---
title: Prepare Large Inputs with bmad-distill and Single-File Indexing
description: Use bmad-distill to condense messy inputs and bmad-shard-pro to index a long document that needs to stay in one file.
tags:
  - ingest
  - context
contributor: Brian
validated: v7.1+
---

Use `bmad-distill` to turn meeting transcripts, chat threads, voice memos, or long vendor reports into concise notes for planning. Each point links back to the original so you can check it in context. If a price chart shows when a different plan becomes cheaper, the note states that threshold in words and cites the chart.

When you have a long specification or reference manual that must stay in one file, `bmad-shard-pro`'s standout single-file feature is adding a clean top-of-file contents index with line ranges rather than breaking the file into dozens of fragments. Line-capped agent readers scan the index once and jump straight to the exact section without missing split shards.

## Try This in Chat

```text
Run bmad-distill on these meeting notes and produce a condensed note I can hand to Sofia for planning.
```

```text
Run bmad-shard-pro on docs/vendor-spec.md and add a top-of-file contents list while keeping it as one file.
```

See [Prepare Long Documents for Agents](../plan/prepare-long-documents-for-agents.md) and [Skills and Agents](../reference/skills-and-agents.md#bmad-distill).

## Combine Multiple Sources

Ask for an overview when you need to compare conclusions across reports. Ask for one note per file as well if you want to examine each source separately. Distill includes nested folders, so name any files or folders to skip in your request.

```text wrap
Distill interviews/ and research/. Skip drafts/ in each folder. Save a note per file and a combined overview in findings/.
```

Read the lead and headings together to see the main conclusions and what supports them. Source notes flag uncertainties that could change a conclusion, decision, or next action. The overview marks unresolved disagreements with `Unsettled:` beside the affected claim. Follow a numbered point's link to check the original passage.

If Distill combines individual notes, the overview lists those notes under `notes` and each original source once under `sources`.

Each run starts from the sources you supply. When adding material, include the earlier sources and choose a new output folder to keep both versions.

## Configure Distill

Invoke `bmad-customize` for `bmad-distill` to change these `workflow` settings.

| Key | Effect |
| --- | --- |
| `mode` | `auto` chooses by size and requested output. Use `single` for one source, `direct` to combine originals or `multi` to review each source note before combining. |
| `size_threshold_kb` | Defaults to 200 kB (200,000 bytes). Controls when to split directories into files, write separate notes and read long sources in chunks. |
| `purpose` | `auto` adapts to each note. Use `coordination` for decisions and actions first or `understanding` to focus on the main ideas. |
| `subagents` | Limit concurrent writers and reviewers with `low` (2), `normal` (3, default), or `high` (6). Use `none` for sequential work and a separate self-review. |
| `icon` | Set a chat prefix or use `""` to hide it. |
| `notes_folder`, `sources_folder` | Change the default destinations for notes and external copies. |
| `source_review_handoff`, `combined_review_handoff` | Send the review brief to a different session or CLI. |

In unattended runs, Distill returns JSON with note paths and counts of unresolved points.
