---
title: "Research with Deep Recon"
when: "Draft vs Process vs Run, bake-offs, repo research"
tags: [deep-recon, research, bake-off, codebase-research, adr, citations, git-history]
related: [bmad-distill/distill]
---

# Research with Deep Recon

`bmad-deep-recon` runs cited research serving a concrete decision or factual codebase inquiry, reporting only what retrieved sources or git history show.

## External research services

| Service | Use when |
|---|---|
| **Draft** | Generating an optimized prompt for the user's own deep-research tool (ChatGPT, Gemini, Perplexity). |
| **Process** | Distilling an existing research report into a cited `research-<topic>.md` summary. |
| **Run** | Running parallel web searches directly in this session when web access is available. |

- Supports quick or deep passes, `"help me choose between A and B"` bake-offs (with weighted criteria, runner-up, and strongest counter-argument), and refreshing/deepening prior runs.
- Keep loose ideas in `bmad-forge-idea` first before spending research turns.

## Codebase & git-history research

- When the target is a repository, researchers receive only factual questions (never the feature goal) so they report how code actually works at the current commit, cited to files, lines, and commits without prescribing changes.
- Surprising, hard-to-reverse decisions uncovered in history are offered as ADRs (`adr-<slug>.md`) written only on user approval.
