---
title: Tiered Volume Discount Calculator
source: "Add tiered invoice discount calculation with promo stacking cap."
---

# Tiered Volume Discount Calculator

## Intent & Invariants

Add a standalone `apply_tiered_discount` function in `src/billing/` that computes a customer's `NetPayable` from a `GrossSubtotal` and an optional promo code.

- **INV-1 — Decimal Money Math:** The discount calculator shall perform all currency arithmetic with `decimal.Decimal` and `ROUND_HALF_UP` quantization to 2 decimal places (`Decimal("0.01")`), never binary `float`.
- **Out of scope:** Tax calculation, currency conversion, and modifying `build_invoice_summary`.
- **Must not change:** Existing functions and tests in `src/billing/invoice.py`, `src/billing/refund.py`, `src/billing/legacy_export.py`, and `tests/test_billing.py`.

## Requirements

- **REQ-01 — Volume Tiers:** WHEN `apply_tiered_discount(subtotal, promo_code=None)` receives a positive `GrossSubtotal`, the calculator shall apply a base discount of `0%` below `100.00`, `5%` for `100.00` through `499.99` inclusive, and `10%` for `500.00` or above.
- **REQ-02 — Promo Stacking Cap:** WHEN `promo_code` is `"SAVE5"` (case-insensitive, surrounding whitespace ignored), the calculator shall add `5%` to the base discount rate and cap the combined discount rate at `12%`.
- **REQ-03 — Invalid Input Rejection:** IF `subtotal <= 0` or `promo_code` is a non-empty unrecognized string, THEN the calculator shall raise `ValueError`.

## Verification

- Automated unit tests at the public seam `apply_tiered_discount` (following `tests/test_billing.py` conventions) covering all three tier boundaries (`99.99`, `100.00`, `499.99`, `500.00`), `"SAVE5"` stacking and `12%` cap (`10% + 5% -> 12%`), half-up cent rounding, and invalid subtotal/promo rejection.
- Full test suite pass via `PYTHONPATH=src python3 -m unittest discover -s tests`.
