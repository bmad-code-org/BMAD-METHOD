---
title: Prepare Large Inputs with bmad-distill and Single-File Indexing
description: Use bmad-distill first to distill large messy inputs, and favor single-file top-of-file indexing over splitting when a long doc must stay intact.
tags:
  - ingest
  - context
contributor: Brian
validated: v7.1+
---

Make `bmad-distill` your first step whenever you bring messy or oversized source material into a project: meeting transcripts, chat threads, voice memos, or long vendor reports. It distills concise notes while keeping the originals intact so downstream planning agents stay sharp and inexpensive.

When you have a long specification or reference manual that must stay in one file, `bmad-shard-pro`'s standout single-file feature is adding a clean top-of-file contents index with line ranges rather than breaking the file into dozens of fragments. Line-capped agent readers scan the index once and jump straight to the exact section without missing split shards.

## Try This in Chat

```text
Run bmad-distill on these meeting notes and produce a condensed note I can hand to Sofia for planning.
```

```text
Run bmad-shard-pro on docs/vendor-spec.md and add a top-of-file contents list while keeping it as one file.
```

See [Prepare Long Documents for Agents](../plan/prepare-long-documents-for-agents.md) and [Skills and Agents](../reference/skills-and-agents.md#bmad-distill).
