---
name: FieldOps
status: final
updated: 2026-11-20
---

# FieldOps — Experience Spine

## Foundation

Responsive desktop-first web workbench (1280px+ primary, usable down to 768px tablet) built on Next.js + Tailwind + shadcn/ui. `DESIGN.md` owns visual tokens; this spine owns navigation, global state rules, and voice.

## Information Architecture

| Surface | Reached from | Purpose |
|---|---|---|
| Dispatch | Left rail / default | Live daily job queue and technician assignments |
| Jobs | Left rail | Searchable backlog and completed job history |
| Technicians | Left rail | Roster, shift hours, and active truck status |
| Settings | Left rail bottom | Team roles, SLA thresholds, and billing |

## State Patterns

All data surfaces handle cold load (skeleton matching card height), empty state (clear action, no dead ends), inline validation/API errors (preserving user input), and role-restricted actions (visible read-only indicator or explicit permission message).

## Voice and Tone

Direct, calm, and operational: state what happened and the next step in under 10 words; never use exclamation marks or playful filler in status/error messages.
