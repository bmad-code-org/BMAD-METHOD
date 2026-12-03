---
template: arch-epic
status: final
---
# Offline Sync Technical Design

## AD-1 — Outbox idempotency key

- **Binds:** `E02-REQ-01`, `E02-REQ-02`, `E02-REQ-03`, `INV-1`
- **Rule:** Client assigns UUIDv4 keys per draft and sends server row version header `If-Match`.
