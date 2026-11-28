---
type: epic
status: in-progress
refined: true
---
# Checkout Epic

## Goal
Redesign the guest checkout flow into a cohesive single-page experience to reduce guest abandonment from 42% to under 25%.

## User Journeys
1. **Standard Guest Checkout:** Guest opens cart, enters email + shipping address, selects shipping tier (with live total recalculation), enters payment details, and lands on the order confirmation page.
2. **Inline Payment Recovery:** If payment declines or 3DS fails, the page preserves all entered address/shipping selections and surfaces an inline actionable error so the guest can retry or switch payment methods without restarting.
3. **Post-Purchase Confirmation & Lookup:** Confirmation view displays order number, estimated delivery window, and triggers an email receipt containing a tokenized order-lookup link.

## Functional Requirements & Edge Cases
- **FR-1:** Single-page form validation runs inline per section without clearing valid fields on submit error.
- **FR-2:** Submitting checkout attaches a cart-scoped idempotency key to prevent duplicate charges on double-click or network retry.
- **FR-3:** Inventory is soft-reserved for 10 minutes upon payment confirmation step entry and released cleanly on timeout or cancellation.
- **FR-4:** Promo code application updates tax and shipping totals atomically before charging.

## Done When
- All 3 guest journeys pass end-to-end integration tests, idempotency prevents duplicate orders under retry, and mobile (<640px) layout passes accessibility checks.
