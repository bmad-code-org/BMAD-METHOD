---
title: "Why BMad, SDD, Specs, and When Initiatives Apply"
when: "bloated vs frameworks, SDD/spec, need active_initiative"
tags: [why-bmad, bloated, heavyweight, framework, sdd, spec-driven-development, spec, ai-sdlc, active-initiative, altitude, story, epic]
related: [method/altitudes, method/planning-skills, method/epic-sizing-and-inception]
---

# Why BMad, SDD, and Active Initiatives

## Why BMad isn't bloated

- BMad gives you specialized tools and decision hats without requiring ceremonies or heavyweight gates.
- A button typo needs a direct edit; one bounded feature runs `bmad-agent-dev` at Story altitude without a PRD, epic, or active initiative.
- Separate agent contexts (discovery, contract, UX, architecture, SOT, build) prevent bloated prompts and competing assumptions when scope grows.

## SDD vs. AI SDLC — and what a "spec" is

- **Spec-Driven Development (SDD)** captures intent before code so AI agents execute against agreed constraints instead of guessing. Naive SDD stalls when teams generate giant upfront specs across every future capability ("AI waterfall").
- BMad implements an iterative **AI SDLC**: clarify just enough at the lowest fitting altitude, verify live assumptions, and defer lower-level detail until Epic Inception or Story time.
- A **spec** in BMad is not one monolithic `spec.md` — it is the smallest structured artifact holding that altitude's blast radius: a quick `spec-<slug>.md` or Story (`backlog/` or epic entry), an Epic (`epic-*` + `prd-epic`/`ux-epic`/`arch-epic`), or an Initiative/Program (`prd`, `srs`, `arch-spine`).

## Do I need an active initiative?

- **No** — most everyday work never uses `active_initiative`:
  - **1 trivial fix:** direct code edit.
  - **1 bounded story:** `bmad-agent-dev` directly (or `backlog/` via Sofia).
  - **Standalone UX/architecture/analysis doc:** run Sally (`website-design`, `ux-quick`, `brand-identity`), Winston (`solution-design`, `api-design`), or Mary (`brief`, `prfaq`) standalone.
  - **1 cohesive capability:** standalone Epic (`epic-*`).
- Reach for an active **Initiative** (`initiative-*`) only when 2+ capabilities share core domain nouns, states, or cross-epic dependencies and need one shared SOT hub (`tickets/tickets.toml`).
