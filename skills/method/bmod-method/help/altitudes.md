---
title: "Altitudes and the Fractal Model"
when: "Four altitudes, fractal tree, Capabilities Matrix, EARS"
tags: [altitudes, fractal, coupling-test, program, initiative, epic, story, okr, invariants, mary, capabilities-matrix, ears]
related: [method/planning-skills, method/ticketing-and-epics, method/epic-sizing-and-inception]
---

# Altitudes and the Fractal Model

BMad organizes work as one mirrored **Intent-Spec Tree** across three everyday altitudes (`Story -> Epic -> Initiative`), with an optional `Program` umbrella above them when work spans multiple initiatives. Product, UX, and Architecture refine just in time at the lowest altitude whose blast radius contains the work.

## Four altitudes

Every altitude above Story manages only the seams between its direct children. An Initiative maps capabilities (`CAP-N`) to epics with zero granular requirements; an Epic defines atomic EARS `E0X-REQ-xx` requirements and delivers them through chunky Stories.

| Altitude | Horizon | Product Spec | UX Spec | Architecture Spec |
|---|---|---|---|---|
| **3. Story** (verification unit) | Epic inception or pickup | End-to-end EARS clauses citing `E0X-REQ-xx`, `INV-N`, `OKR-N` (legacy GWT still supported) | Specific `EXPERIENCE.md#<section>` and mockup files in `context:` per UI story | Per-story `story-<slug>-result.md` (`bmad-agent-dev`): `status`, `baseline_revision`, `Verification & AC Proof`, `Review` |
| **2. Epic** (inception) | Just in time | Atomic EARS `E0X-REQ-xx`, `INV-N`, target `OKR-N` band, Chunky Story Map (`prd-epic`) | Epic UX (`ux-epic`): inherits `DESIGN.md`; flows, states, microcopy, mockups (or `ux-quick`) | Epic tech design (`arch-epic`): migrations, payloads, state flows vs live code (+ `contract.yaml`) |
| **1. Initiative** (thin spine) | Upfront | Problem, non-goals, tiered `OKR-N`, `INV-N`, shared nouns, `CAP-N` Capabilities Matrix (`prd`) | System UX (`ux-system`): `DESIGN.md` tokens, `EXPERIENCE.md` IA, accessibility | System spine (`arch-spine`): stack, seams, auth/tenancy, telemetry, Contract Index |
| **0. Program** (optional multi-initiative) | Across initiatives | Outcome, tiered `OKR-N`, shared guardrails, `INIT-01`.. map (`narrative`/`charter` if loose; `prd-program` if coupled) | Optional shared brand/system standards (`ux-system`) | Skip if initiatives are independent; add `arch-enterprise` if cross-domain seams exist |

The optional `Program` layer scales by **coupling** rather than company size: independent initiatives sharing a strategic goal need only a light `narrative` or `charter` plus Sofia's `program-*` rollup, while technically coupled initiatives add `prd-program` and `arch-enterprise`.

## The coupling test

Sorting requirements by blast radius replaces "what vs. how": keep cross-child seams in the parent spine and park single-child detail in the child's Seed Lot or Story.

| Dimension | Stays in parent spine | Defers to child inception or story |
|---|---|---|
| **Product rule** | Cross-epic `CAP-N` capability stub, `INV-N`, tiered `OKR-N` and measurement rule | Detailed EARS `E0X-REQ-xx` rules, filters, toasts, retries, empty/error paths |
| **UX contract** | `DESIGN.md` visual tokens, navigation, shared primitives, accessibility floor | Per-screen flows, field microcopy, HTML mockups (`ux-epic`) |
| **Architecture** | Service boundaries, entity ownership, auth/tenancy/audit, Contract Index | Table columns, exact API payloads, component state trees (`arch-epic`) |

Facilitation adapts via one Spine Preamble: child runs inherit the parent and ask only for deltas, standalone epics run an automatic Mini-Spine header, and standalone `bmad-agent-dev` builds directly from supplied specs or tickets (drafting a quick `spec-<slug>.md` first in interactive mode when no spec is supplied; clear unattended prompts proceed directly).

## Upward promotion & ripples

- **Promote without rework:** Start at the lighter altitude when unsure; hidden coupling promotes cleanly by nesting (`epic-*` into `initiative-*/tickets/`, or `initiative-*` into `program-*/tickets/`).
- **Inline parent updates:** When `prd-epic` agrees `Changes to the parent`, John updates the parent PRD inline before closing so Sofia reconciles parent and child in one pass.
- **Mid-flight replan:** Always start with Sofia (`REPLAN`) to map cross-epic and PRD/UX/arch companion blast radius, coordinate any needed John/Sally/Winston updates, re-slice or drop affected entries, and record a dated `Decision:`.

## Artifacts & tiered OKRs

- **Specs** (`program-*.md`, `initiative-*.md`, `epic-*.md` Minimal Altitude SOT + companions) hold agreed decisions and provenance.
- **Tickets** (`tickets.toml`) hold 1–2 outcome sentences + `verify`, `covers`, `okrs`, `invariants`, and `context`; **Refined Stories** (`story-*.md`) hold flat atomic EARS `E0X-REQ-xx` clauses and compact verification; **Result Files** (`story-*-result.md`, legacy `*-plan.md`) hold `status`, `baseline_revision`, `Verification & AC Proof`, and `Review`.
- **Binary invariants (`INV-N` / `BR-N` / `RULE-N`):** Pass/fail non-negotiables (isolation, RBAC, audit).
- **Tiered OKRs (`OKR-N`):** `Passable` (ship floor/rollback line), `Good` (target), `Excellent` (long-horizon moat). Every key result must name production measurement mapped by Sofia to an owning epic; Winston verifies `AD-n` decisions against those bounds.
- **Mary's upstream role:** Mary (`bmad-agent-analyst`) owns pre-commitment discovery (`brief`, `prfaq`, `opportunity`, `business-case`, `narrative`, `brd`, plus shared `charter`/`experiment`), feeding John or Sofia's SOT directly.
