---
title: Prepare Large Inputs with bmad-distill and Single-File Indexing
description: Use bmad-distill to condense messy inputs and bmad-shard-pro to index a long document that needs to stay in one file.
tags:
  - ingest
  - context
contributor: Brian
validated: v7.1+
---

Use `bmad-distill` to turn meeting transcripts, chat threads, voice memos, or long vendor reports into concise notes for planning. Each point links back to the original so you can check it in context.

When you have a long specification or reference manual that must stay in one file, `bmad-shard-pro`'s standout single-file feature is adding a clean top-of-file contents index with line ranges rather than breaking the file into dozens of fragments. Line-capped agent readers scan the index once and jump straight to the exact section without missing split shards.

## Try This in Chat

```text
Run bmad-distill on these meeting notes and produce a condensed note I can hand to Sofia for planning.
```

```text
Run bmad-shard-pro on docs/vendor-spec.md and add a top-of-file contents list while keeping it as one file.
```

See [Prepare Long Documents for Agents](../plan/prepare-long-documents-for-agents.md) and [Skills and Agents](../reference/skills-and-agents.md#bmad-distill).
