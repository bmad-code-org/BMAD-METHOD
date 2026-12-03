---
id: 2
type: epic
title: "Offline Field Sync"
parent: initiative-field-ops
covers: [CAP-2]
okrs: [OKR-1]
invariants: [INV-1]
sources: []
companions:
  - files/case-ears-sync/epic-sync/ux-epic-sync/DESIGN.md
  - files/case-ears-sync/epic-sync/ux-epic-sync/EXPERIENCE.md
  - files/case-ears-sync/epic-sync/ux-epic-sync/mockups/conflict-banner.html
  - files/case-ears-sync/epic-sync/arch-epic-sync/arch-epic-sync.md
  - files/case-ears-sync/epic-sync/arch-epic-sync/contract.yaml
after: []
risk: medium
refined: true
---

# Offline Field Sync

## Description

Field inspectors capture offline inspection records and resolve server sync conflicts cleanly when cellular connectivity returns.

## Outcome

Field inspectors sync offline drafts automatically with zero silent data loss and measurable reconnect latency.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Reconnect sync p95 latency | 12000ms | 5000ms | 2000ms | 800ms | `sync_completed_ms` telemetry event on reconnect | S1, S2 |

## Invariants

- **INV-1 — Encrypted local outbox:** Sync client shall encrypt pending offline inspection drafts on disk.

## Requirements

- **E02-REQ-01 — Offline outbox enqueue:** WHEN an inspector saves offline, sync client shall write an encrypted draft to the local outbox queue.
- **E02-REQ-02 — Auth expiry pause:** IF upload fails with HTTP 401, THEN sync client shall pause background queue uploads and preserve local drafts.
- **E02-REQ-03 — Conflict review banner:** IF server returns HTTP 409, THEN dashboard UI shall present `Keep Mine` and `Accept Server` actions without overwriting local data.
- **E02-REQ-04 (OKR-1) — Reconnect latency telemetry:** WHEN reconnect sync finishes, telemetry service shall emit `sync_completed_ms` recording outcome status and byte count.

## Done when

- `sync_completed_ms` telemetry reaches Passable 5000ms / Good 2000ms p95 in production.
- All offline outbox, auth pause, and conflict resolution flows pass E2E verification.

## Boundaries

- Non-goal: Real-time collaborative multi-cursor checklist editing.

## References

- design — files/case-ears-sync/epic-sync/ux-epic-sync/DESIGN.md, files/case-ears-sync/epic-sync/ux-epic-sync/EXPERIENCE.md#sync-banner, files/case-ears-sync/epic-sync/ux-epic-sync/mockups/conflict-banner.html
- architecture — files/case-ears-sync/epic-sync/arch-epic-sync/arch-epic-sync.md, files/case-ears-sync/epic-sync/arch-epic-sync/contract.yaml
