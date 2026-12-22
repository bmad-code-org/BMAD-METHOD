# ADR-001: Decimal Half-Up Money Representation

- **Status:** Accepted
- **Decision:** All billing, tax, discount, and refund calculations must use `decimal.Decimal` with `ROUND_HALF_UP` to 2 decimal places (`Decimal("0.01")`). Binary `float` arithmetic is prohibited in `src/billing/` because IEEE-754 representation drift breaks cent reconciliation.
