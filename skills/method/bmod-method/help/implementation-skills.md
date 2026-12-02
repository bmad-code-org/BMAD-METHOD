---
title: "Implementation Skills in Detail"
when: "bmad-build: 60s preamble, contracts, ACs, REPLAN"
tags: [implementation, bmad-build, amelia, micro-preamble, contracts, replan, refined-story]
related: [method/review-choices, method/ticketing-and-epics]
---

# Implementation Skills in Detail

`bmad-build` delivers one bounded story/change per session: clarifies intent, plans, implements, reviews, and commits locally (never pushes).

## Inputs & contract loading

- **Accepted inputs:** Free text, ticket ref (`1.2`, file, or title), nothing (next ready ticket), an existing plan to resume, an intent file, or conversation context.
- **Parent-chain `context:`:** Reads the story file (or entry) and epic file in full, copies story `context:` paths plus linked `companions:` (`DESIGN.md`, `EXPERIENCE.md`, mockups, architecture contracts) as `{project-root}`-relative entries into plan `context:`, walks `parent:` upward only when the epic defers something, and skips re-reading already-distilled `sources:`.
- **Standalone `(Story ->) bmad-build`:** From free text with no ticket, Amelia runs a quick repo scan + 60-second micro-preamble confirming scope and a one-line success signal before planning, escalating only if multi-story coupling surfaces.
- **Traced story contracts:** Every story `REQ`/`CAP`/`FR`/`R<n>`, `INV-N`, and `OKR-N` ID is copied verbatim into the plan's frozen intent block (`**Traces:**`, and on `full` routes `**Always:**` and the I/O Matrix `ID` column). Outside the frozen block, `## Tasks & Acceptance` (on `full` routes) holds flat atomic EARS acceptance criteria while reading legacy Given/When/Then stories cleanly without editing ticket files.

## Sizing, review & midstream changes

- Target ~500 changed lines (excluding tests) per fresh session; split independent goals rather than shipping half-wired placeholders.
- Built-in review defaults to `quick` (one lens); `thorough` runs four independent lenses (`method/review-choices`). Advances plan `status` to `built` so the user or orchestrator marks `done`.
- **Midstream pivots/blockers:** Start a fresh chat with Sofia (`bmad-agent-po`) to `REPLAN` ("this changed, what now") rather than patching future stories ad hoc.
