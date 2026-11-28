---
type: initiative
status: in-progress
---
# Payments Initiative

## Goal & Outcomes
Unify checkout payments across card, Apple Pay, and SEPA under a single PSP integration layer so buyers see consistent payment options and support handles one reconciliation ledger.

- **Target Outcomes:** Cut checkout payment drop-off by 20% and eliminate manual duplicate refund handling across payment providers.

## Scope & Planned Capabilities
1. **PSP Gateway Abstraction (`epic-psp-gateway`)**: Unified payment intent lifecycle, webhook signature verification, and idempotent retry handling.
2. **Checkout Payment UI & Webhooks (`epic-checkout-pay-ui`)**: Unified payment sheet, saved payment methods, and asynchronous settlement status updates.

## Invariants
- Every webhook consumer and charge mutation must enforce an idempotency key.
- Cardholder data remains outside application servers (PCI SAQ-A scope via hosted fields).

## Open Decisions
- Final primary PSP selection (Stripe vs Adyen) pending reconciliation of the completed PSP bake-off research.
