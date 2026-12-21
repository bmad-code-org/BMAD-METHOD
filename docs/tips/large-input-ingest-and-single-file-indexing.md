---
title: Prepare Large Inputs with bmad-distill and Single-File Indexing
description: Use bmad-distill to condense messy inputs and bmad-shard-pro to index a long document that needs to stay in one file.
tags:
  - ingest
  - context
contributor: Brian
validated: v7.1+
---

Use `bmad-distill` to turn meeting transcripts, chat threads, voice memos, or long vendor reports into concise notes for planning. Read the lead for the main conclusion and scan the headings for the supporting takeaways. Each numbered point links back to the original so you can check it in context.

When you have a long specification or reference manual that must stay in one file, `bmad-shard-pro`'s standout single-file feature is adding a clean top-of-file contents index with line ranges rather than breaking the file into dozens of fragments. Line-capped agent readers scan the index once and jump straight to the exact section without missing split shards.

## Try This in Chat

```text
Run bmad-distill on these meeting notes and produce a condensed note I can hand to Sofia for planning.
```

```text
Run bmad-shard-pro on docs/vendor-spec.md and add a top-of-file contents list while keeping it as one file.
```

See [Prepare Long Documents for Agents](../plan/prepare-long-documents-for-agents.md) and [Skills and Agents](../reference/skills-and-agents.md#bmad-distill).

## Update a Collection

Ask for one note per file and an overview when you expect to add material later.

```text wrap
Distill interviews/ recursively, excluding raw-*.txt. Save a note per file and a combined overview in findings/.
```

Distill reviews the notes and groups related ones into intermediate summaries when needed. Each numbered point covers one claim. Its links include the context needed to check conditions and calculated dates. The reviewer compares each claim with the passages it cites.

Text citations in numbered points require a line or range, such as `#L23` or `#L23-L29`. Distill rejects blank or heading-only passages. Extracted material uses the original page, section or timestamp. A reader that supports line fragments can jump to the cited lines. Other readers may just open the file.

```text wrap
Update the distillation in findings/ with the new interviews.
```

The multi-source workflow saves local paths, file fingerprints, review progress and note dependencies under `.distill/` in the note folder. Keep that folder to resume interrupted work or update a collection. Distill checks the entire selection, reuses unchanged verified notes and rebuilds affected summaries. Edited notes and notes whose sources disappeared stay on disk.

## Configure Distill

Invoke `bmad-customize` for `bmad-distill` to change these `workflow` settings.

| Key | Effect |
| --- | --- |
| `mode` | `auto` chooses by size and requested output. Use `single` for one source, `direct` to combine originals or `multi` to save reviewed source notes and progress. |
| `size_threshold_kb` | Defaults to 200 kB (200,000 bytes). Applies to text after extraction, directory grouping and combining note bodies. |
| `purpose` | `auto` adapts to each note. Use `coordination` for decisions and actions first or `understanding` to focus on the main ideas. |
| `include`, `exclude` | Lists of case-sensitive shell patterns matching filenames or paths relative to each input folder. Exclusions win. |
| `subagents` | Limit concurrent writers and reviewers with `low` (2), `normal` (3, default), or `high` (6). Use `none` for sequential work and a separate self-review. |
| `note_fields` | A list of extra string defaults such as `["type=summary", "owner=research"]`. Existing values and Distill's own metadata take precedence. |
| `notes_folder`, `sources_folder` | Change the default destinations for notes and external copies. |
| `source_review_handoff`, `combined_review_handoff` | Send the review brief to a different session or CLI. |

In unattended runs the final JSON includes the note path and count of material uncertainties. Collections include individual notes and any intermediate paths. If a worker fails after retry, the result identifies the failed inputs and the saved state for resuming.
