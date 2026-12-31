---
title: "Research with Deep Recon"
when: "Plan an investigation, verify findings or prepare a research handoff"
tags: [deep-recon, research, corpus, dataset, codebase, citations, comparisons, prompts]
related: [bmad-distill/distill, bmad-shard-pro/shard-pro]
---

# Research with Deep Recon

Use `bmad-deep-recon` to build a cited reference that would be costly to recreate. Start with a whole repository or book if needed. Deep Recon helps you choose questions, then checks the evidence for each answer. Handle simple code searches, quick explanations and routine data processing directly.

In an interactive session you approve the plan before investigation. Headless runs record assumptions and return a final JSON result. Research produces a `research-<topic>.md` report and a `claims.md` ledger. For a handoff to another research tool, Draft saves a paste-ready prompt in `brief.md` instead of writing the report.

## Choosing an input tool

| Skill | Job |
| --- | --- |
| `bmad-shard-pro` | Losslessly split or TOC-index a huge document so agents navigate it without losing text. |
| `bmad-distill` | Condense what the supplied material says into numbered notes linked to the original passages. |
| `bmad-deep-recon` | Frame questions and verify answers, even when all the evidence comes from one source. |

## Sources and services

- **Codebase:** investigates a repository at a pinned git commit (`path:line (symbol) @ sha`), traces `why` questions through git history (`sha "subject" #pr`), and proposes historical ADRs only with user approval.
- **Local corpus:** investigates books, document folders, reports and datasets with targeted reads and reproducible queries. Citations point to the original sources.
- **Web (or mixed):** searches live web and search MCPs using universal claim-class freshness windows and two-source verification rules, with optional `Draft` prompts for external deep-research tools, factual `Select` comparison matrices, and `Refresh`/`Deepen` lifecycle updates.

All recon reports state verified facts, contradictions, and open questions without recommendations so decisions stay with the reader.

## Scope and effort

Trace internal references, call paths and joins within the plan. Following a cited external source requires explicit permission and stops after one hop. Resume reuses the existing brief, ledger and completed sections.

Use `bmad-customize` to set `workflow.preset` to `quick`, `standard` or `deep`. Quick caps web research at 10 sources and 20 calls, including independent checks. It handles editorial review inline. Override `file_budget` for code or corpus analysis, `history_budget` for Git history, and `report_template` for Markdown output.

During updates, reports stay in draft until citation and ledger checks pass. Refresh uses the current freshness windows and includes undated claims for review. Git refreshes pin a new snapshot.

`corpus-index` lists paths and byte sizes. Check `truncated` for a partial listing and exit 1 for access errors or links outside the named directory. The researcher checks contents and data quality after approval.

For Git, `inventory` pins the revision and normalizes `--exclude` paths. The researcher chooses where to search within that scope. Use `log --stdin` with literal input to preserve currency and quoted text. Use `citations --web` to flag missing Markdown links and temporary redirects in web sources. It also lists homepage-only rows for review. Check the evidence on each linked page.
