---
title: "Epic Sizing, Chunky Stories, and Epic Inception"
when: "Large-boulder epics, chunky stories, Epic Inception"
tags: [epic-sizing, large-boulder, chunky-stories, epic-inception, ai-waterfall, pm-handoff, refined-stories]
related: [method/altitudes, method/team-rollout, method/multi-engineer-teams, method/planning-skills]
---

# Epic Sizing, Chunky Stories, and Epic Inception

When AI accelerates code generation, the bottleneck shifts to requirements clarity, design alignment, and code review.

## Epic as the large-boulder unit of work

In AI-native teams, the **epic** is the unit of delivery owned by **one engineer or a two-person pod** with non-overlapping code boundaries — never five engineers colliding on tiny stories inside one shared epic.

- **Epic sizing:** Size each epic as one cohesive, production-shippable capability (roughly a week for one engineer/pod, bounded by blast radius rather than org chart).
- **Chunky journey stories:** Slice epics into end-to-end user journeys carrying clear acceptance criteria (one to a few substantial stories a human verifies in one sitting — never ten horizontal layer tickets for schema, API, and button).
- **Refined Stories:** Sofia writes full `story-<slug>.md` verification contracts at Epic Inception by default (or leaves later stories thin until pickup when asked).

## Epic Inception: the PM-to-engineering handoff

| Altitude | Who decides | Deliverable |
|---|---|---|
| **Above Epic Inception** | PM (John) + Design (Sally) + Stakeholders | Thin `prd` / `ux-system` / `arch-spine` settling `OKR-N`, `INV-N`, `CAP-N` Capabilities Matrix, nouns, and thin epic stubs (`refined: false`). |
| **At Epic Inception** | PM, Designer (when UI-bearing), and owning engineer/pod with Sofia | Fresh-chat `prd-epic`, `ux-epic`, `arch-epic` (when open), agreed EARS `E0X-REQ-xx`, `INV-N`, `Done when`, and approved chunky story list. |
| **Below Epic Inception** | Owning engineer / pod | Story-by-story `bmad-agent-dev` (or `ORCHESTRATE` across the epic), review, `bmad-retrospective`, and production delivery. |

- **Avoiding AI waterfall:** Generating a 200-page PRD and 60 story files upfront creates mass stale rework. Keep initiatives thin, leave future epics `refined: false`, and refine each epic just in time at its own Epic Inception.
