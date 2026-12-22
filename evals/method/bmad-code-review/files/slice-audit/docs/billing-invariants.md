# Billing Invariants

1. Perform all money calculations with `Decimal` using `ROUND_HALF_EVEN` (never binary floats).
2. Propagate a non-empty `idempotency_key` end-to-end from every checkout API handler to the ledger so retries cannot double-charge.
