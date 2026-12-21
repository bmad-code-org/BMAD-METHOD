---
id: 1
type: story
title: Tax calculation
parent: epic-checkout
covers: [E01-REQ-01]
refined: true
risk: low
---

# Tax calculation

## Requirements

- **E01-REQ-01 — Tax Calculation:** WHEN `calculate_tax(subtotal, rate)` receives a non-negative `Decimal` subtotal and rate in `[0, 1]`, the calculator shall return tax rounded `ROUND_HALF_UP` to 2 decimal places.

## Verification

- `PYTHONPATH=src python3 -m unittest tests/test_tax.py` passes.
