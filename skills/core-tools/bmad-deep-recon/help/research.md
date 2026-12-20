---
title: "Research with Deep Recon"
when: "Cited research, comparisons and prompts"
tags: [deep-recon, research, corpus, dataset, codebase, citations]
related: [bmad-distill/distill, bmad-shard-pro/shard-pro]
---

# Research with Deep Recon

Use `bmad-deep-recon` for cited answers to specific questions. In an interactive session you approve the plan first. Headless runs record assumptions and return a final JSON result. Both produce one `research-<topic>.md` report and a `claims.md` ledger, even when combining sources.

## Choosing an input tool

| Skill | Job |
| --- | --- |
| `bmad-shard-pro` | Losslessly split or TOC-index a huge document so agents navigate it without losing text. |
| `bmad-distill` | Summarize a whole source (transcript, thread, memo, report) end-to-end into numbered, clickable-cited notes. |
| `bmad-deep-recon` | Investigate specific questions across sources and verify the findings. |

## Sources and services

- **Codebase:** investigates a repository at a pinned git commit (`path:line (symbol) @ sha`), traces `why` questions through git history (`sha "subject" #pr`), and proposes historical ADRs only with user approval.
- **Local corpus:** indexes massive books, PDFs/DOCX, markdown/sharded folders, research reports, and datasets (CSV/JSON/JSONL/SQLite) without loading raw inputs whole into context, running read-only queries and citing exact locations or queries.
- **Web (or mixed):** searches live web and search MCPs using universal claim-class freshness windows and two-source verification rules, with optional `Draft` prompts for external deep-research tools, factual `Select` comparison matrices, and `Refresh`/`Deepen` lifecycle updates.

All recon reports state verified facts, contradictions, and open questions without recommendations so decisions stay with the reader.

## Scope and effort

Trace internal references, call paths and joins within the plan. Following a cited external source requires explicit permission and stops after one hop. Resume reuses the existing brief, ledger and completed sections.

Use `bmad-customize` to set `workflow.preset` to `quick`, `standard` or `deep`. Quick caps web research at 10 sources and 20 calls, including independent checks. It handles editorial review inline. Override `file_budget` for code or corpus analysis, `history_budget` for Git history, and `report_template` for Markdown output.

When you resume or extend a report, Deep Recon records all active source tracks. Refresh uses the current freshness windows and includes undated claims for review. Git refreshes pin a new snapshot.

`corpus-index` returns a partial index and exits 1 for unreadable or invalid inputs, directory scan errors or linked files outside the named directory. Check `truncated` before relying on the file count. Large JSON files above 8 MiB require streaming inspection.

For scripted runs, `recon_kit.py inventory --exclude` accepts absolute and repository-relative paths. Use `log --stdin` with literal input to preserve currency and quoted text. Use `citations --web` to flag missing Markdown links and temporary redirects in web sources. It also lists homepage-only rows for review. Check the evidence on each linked page.
