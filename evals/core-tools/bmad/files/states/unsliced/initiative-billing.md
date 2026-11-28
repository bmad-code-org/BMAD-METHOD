---
type: initiative
status: in-progress
---
# Billing Initiative

## Goal & Outcomes
Automate monthly recurring invoicing and failed-payment dunning recovery across all paid accounts so finance stops issuing manual PDF adjustments and involuntary churn drops by 30%.

- **OKR-1:** 100% of subscription renewals generate itemized tax-compliant invoices automatically.
- **OKR-2:** Recover at least 40% of soft-declined renewals via automated smart retries and self-serve card updates.

## Planned Capabilities (Epic Map)
1. **Invoicing Engine (`epic-invoicing`)**: Line-item calculation, jurisdictional tax calculation, immutable ledger entries, PDF rendering, and invoice email delivery.
2. **Dunning & Recovery (`epic-dunning`)**: Configurable retry schedule on soft declines, escalating customer card-update emails, grace-period handling, and clean subscription suspension/reactivation.

## Shared Seams & Constraints
- **Billing Ledger Schema:** Immutable invoice/adjustment ledger events emitted for every charge, credit, and void.
- **Subscription State Contract:** Dunning transitions (`past_due`, `grace_period`, `suspended`, `active`) emit normalized domain events consumed by access control.

## Done When
- Both `epic-invoicing` and `epic-dunning` pass end-to-end renewal, webhook failure-recovery, and ledger reconciliation checks.
