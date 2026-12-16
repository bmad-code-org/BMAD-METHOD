---
title: Prepare Large Inputs with bmad-ingest and Single-File Indexing
description: Use bmad-ingest first to distill large messy inputs, and favor single-file top-of-file indexing over splitting when a long doc must stay intact.
tags:
  - ingest
  - context
contributor: Brian
validated: v7.1+
---

Make `bmad-ingest` your first step whenever you bring messy or oversized source material into a project: meeting transcripts, chat threads, voice memos, or long vendor reports. It distills concise cited notes while keeping raw originals intact so downstream planning agents stay sharp and inexpensive.

When you have a long specification or reference manual that must stay in one file, `bmad-shard-pro`'s standout single-file feature is adding a clean top-of-file contents index with line ranges rather than breaking the file into dozens of fragments. Line-capped agent readers scan the index once and jump straight to the exact section without missing split shards.

## Try This in Chat

```text
Run bmad-ingest on these meeting notes and produce a concise cited note I can hand to Sofia for planning.
```

```text
Run bmad-shard-pro on docs/vendor-spec.md and add a top-of-file contents list while keeping it as one file.
```

See [Prepare Long Documents for Agents](../plan/prepare-long-documents-for-agents.md) and [Ingest Templates](../reference/ingest-templates.md).
