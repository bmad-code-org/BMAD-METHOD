---
title: "Planning Skills in Detail"
when: "Sofia, John, Sally, Winston roles & Inception"
tags: [planning, sofia, john, sally, winston, prd, ux, architecture, slicing, epic-inception]
related: [method/altitudes, method/ticketing-and-epics, method/epic-sizing-and-inception, bmad-agent-ux-designer/ux-designer, bmad-agent-architect/architect, bmad-agent-pm/pm]
---

# Planning Skills in Detail

## Sofia — Product Owner (`bmad-agent-po`)

Sofia owns the **Minimal Altitude SOT** (`program-*.md`, `initiative-*.md`, `epic-*.md`), slicing, Epic Inception orchestration, Refined Story authoring, and board management (`method/ticketing-and-epics`).

- **Reconciles & arbitrates:** Distills any upstream input into `R<n>` requirements and `C<n>` constraints with citations, adopts `companions:` in one pass, and surfaces cross-artifact contradictions without inventing product or UX discovery answers.
- **Verbatim maps & closed-loop OKRs:** Adopts `prd-program`, `prd`, and `prd-epic` Section 9 maps verbatim; on non-PRD inputs lacking a success measure, asks how production will measure success and maps every OKR baseline to an owning epic or flags unmapped gaps.
- **Writes:** `<type>-<slug>.md`, `.memlog.md`, `tickets/tickets.toml`, nested containers, `story-<slug>.md`, and `{output_folder}/backlog/`.

## John — Product Manager (`bmad-agent-pm`)

John coaches product contracts (`prd-program`, `prd`, `prd-epic`, `srs`, `pitch`, `launch`, `prototype-plan`, `charter`, `experiment`) by blast radius and stakes (`bmad-agent-pm/pm`). Skip for single bounded stories (`bmad-build`) or light pre-commitment briefs (Mary `brief` → Sofia).

## Sally — UX Designer (`bmad-agent-ux-designer`)

Sally coaches UX-first or PRD-backed UI systems, branding, websites, external design-tool handoffs (Google Stitch, Claude Design, Figma), and UI audits (`bmad-agent-ux-designer/ux-designer`). Skip when work has no meaningful UI.

## Winston — System Architect (`bmad-agent-architect`)

Winston owns ticket-tree technical spines/epics (`arch-enterprise`, `arch-spine`, `arch-epic`) and standalone RFCs, tech evaluations, APIs, agent-readiness, and security/production reviews (`bmad-agent-architect/architect`).

## Slicing & Epic Inception rules

- Slicing an initiative adopts the PRD Epic Map verbatim (or cohesive capabilities — never rollout phases) into thin epics (`refined: false`).
- At **Epic Inception**, Sofia checks open product questions (fresh-chat John `prd-epic` if open, else fills epic SOT directly), offers fresh-chat Sally (`ux-epic`) for UI epics at real stakes and Winston (`arch-epic`) for shared contracts/migrations, then slices chunky journey stories into `tickets.toml` + `story-<slug>.md` (skipping standalone setup/go-live stories unless requested).
