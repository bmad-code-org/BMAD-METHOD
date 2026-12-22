---
id: 2
type: story
title: Flat shipping with free threshold
parent: epic-checkout
covers: [E01-REQ-02]
refined: true
risk: low
---

# Flat shipping with free threshold

## Requirements

- **E01-REQ-02 — Flat Shipping With Free Threshold:** WHEN `calculate_shipping(subtotal)` receives a non-negative `Decimal` subtotal, the calculator shall return `Decimal("7.50")` when `subtotal < Decimal("50.00")` and `Decimal("0.00")` when `subtotal >= Decimal("50.00")`; IF `subtotal < 0`, THEN it shall raise `ValueError`.

## Verification

- Implement `calculate_shipping` in `src/checkout/shipping.py` and add independent behavior tests in `tests/test_shipping.py` covering `0.00`, `49.99`, `50.00`, `100.00`, and negative subtotals.
- `PYTHONPATH=src python3 -m unittest discover -s tests` passes covering both tax and shipping.
