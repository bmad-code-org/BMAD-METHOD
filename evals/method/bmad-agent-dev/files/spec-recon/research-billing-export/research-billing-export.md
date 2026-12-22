---
title: Billing Export and Rounding Codebase Recon
status: complete
---

# Billing Export and Rounding Codebase Recon

## Existing Money Normalization

- `src/billing/invoice.py` already implements `_normalize_money_invoice` using `Decimal` and `ROUND_HALF_UP` to `Decimal("0.01")`.
- `src/billing/refund.py` duplicates similar currency normalization; consolidating shared money helpers avoids divergence.

## Existing Export Surface

- `src/billing/legacy_export.py` defines `LegacyExportBridge.join_row(values)` using plain comma joins with no RFC 4180 quote escaping.
- Any new CSV exporter must decide whether to replace `LegacyExportBridge` or coexist alongside it while preserving backward compatibility for callers of `join_row`.
