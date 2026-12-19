---
id: 1
type: epic
title: Checkout Totals
refined: true
---

# Checkout Totals

## Outcome

Calculate tax and shipping deterministically for checkout subtotals.

## Requirements

- **E01-REQ-01 — Tax Calculation:** WHEN `calculate_tax(subtotal, rate)` receives a non-negative `Decimal` subtotal and rate in `[0, 1]`, the calculator shall return tax rounded `ROUND_HALF_UP` to 2 decimal places (`Decimal("0.01")`).
- **E01-REQ-02 — Flat Shipping With Free Threshold:** WHEN `calculate_shipping(subtotal)` receives a non-negative `Decimal` subtotal, the calculator shall return `Decimal("7.50")` when `subtotal < Decimal("50.00")` and `Decimal("0.00")` when `subtotal >= Decimal("50.00")`; IF `subtotal < 0`, THEN it shall raise `ValueError`.

## Done when

- `PYTHONPATH=src python3 -m unittest discover -s tests` passes covering both `E01-REQ-01` and `E01-REQ-02`.
