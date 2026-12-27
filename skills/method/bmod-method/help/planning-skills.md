---
title: "Planning Skills in Detail"
when: "Sofia, John, Sally, Winston roles, Capabilities Matrix, EARS, trace"
tags: [planning, sofia, john, sally, winston, prd, ux, architecture, slicing, epic-inception, capabilities-matrix, ears, asd-ste100, trace]
related: [method/altitudes, method/ticketing-and-epics, method/epic-sizing-and-inception, bmad-agent-ux-designer/ux-designer, bmad-agent-architect/architect, bmad-agent-pm/pm]
---

# Planning Skills in Detail

When you plan together, you can share rough notes and decisions in any order, even in step-by-step mode. The facilitator invites anything you have to add unless the template needs a more specific start. For example, a contracted requirements baseline starts with the governing documents and who approves it.

The plan can use a different language from the conversation. Requirements and invariants express conditions and obligations in the document language. IDs and headings read by scripts stay literal. Validation and no-save requests also apply to the agent’s startup actions.

## Sofia — Product Owner (`bmad-agent-po`)

Sofia owns the **Minimal Altitude SOT** (`program-*.md`, `initiative-*.md`, `epic-*.md`), slicing, Epic Inception orchestration, Refined Story authoring, and board management (`method/ticketing-and-epics`).

- **Reconciles & arbitrates:** Distills upstream inputs into atomic EARS requirements (`E0X-REQ-xx` / `REQ-NN`), `CAP-N` capabilities, and `INV-N` invariants, preserving upstream IDs verbatim and adopting `companions:` in one pass (legacy `R<n>`/`FR` trees stay readable).
- **Verbatim maps & closed-loop OKRs:** Adopts `prd-program`, `prd`, and `prd-epic` Capabilities Matrix and Epic maps verbatim; on non-PRD inputs lacking a success measure, asks how production will measure success and maps every `OKR-N` to an owning epic and story measurement requirement or flags unmapped gaps.
- **Writes:** `<type>-<slug>.md` (dedicated initiative, epic, and chunky EARS story templates; legacy `ticket_template` overrides still work), `.memlog.md`, `tickets/tickets.toml`, nested containers, `story-<slug>.md`, and `{output_folder}/backlog/`.

## John — Product Manager (`bmad-agent-pm`)

John coaches product contracts (`prd-program`, `prd`, `prd-epic`, `srs`, `pitch`, `launch`, `prototype-plan`, `charter`, `experiment`) by blast radius and stakes (`bmad-agent-pm/pm`). Skip for single bounded stories (`bmad-agent-dev`) or light pre-commitment briefs (Mary `brief` → Sofia).

## Sally — UX Designer (`bmad-agent-ux-designer`)

Sally coaches UX-first or PRD-backed UI systems, branding, websites, external design-tool handoffs (Google Stitch, Claude Design, Figma), and UI audits (`bmad-agent-ux-designer/ux-designer`). Skip when work has no meaningful UI.

## Winston — System Architect (`bmad-agent-architect`)

Winston owns ticket-tree technical spines/epics (`arch-enterprise`, `arch-spine`, `arch-epic`) and standalone RFCs, tech evaluations, APIs, agent-readiness, and security/production reviews (`bmad-agent-architect/architect`).

## Slicing & Epic Inception rules

- Slicing an initiative adopts the PRD Epic Map verbatim (or cohesive capabilities — never rollout phases) into thin epics (`refined: false`).
- At **Epic Inception**, Sofia checks open product questions (fresh-chat John `prd-epic` if open, else fills epic SOT directly), reads live code alongside `GLOSSARY.md` and `docs/adr/` when present, offers fresh-chat Sally (`ux-epic`) for UI epics at real stakes and Winston (`arch-epic`) for shared contracts/migrations, then slices chunky journey stories (using expand–contract slices for wide migrations) into `tickets.toml` + `story-<slug>.md` (skipping standalone setup/go-live stories unless requested). For bug tickets, Sofia checks reproduction on `HEAD` before filing (creating nothing if expected behavior already holds, or asking whether to gather details or file `refined: false` with attempted checks when locally unreproducible; reproduction stays required before `refined: true`).
