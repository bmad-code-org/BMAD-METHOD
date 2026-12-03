---
id: 1
type: epic
title: "Legacy Invoice Billing"
parent: none
sources: []
companions: []
after: []
risk: low
refined: true
---

# Legacy Invoice Billing

## Description

Generate monthly PDF invoices and email billing contacts cleanly.

## Outcome

Account owners receive accurate monthly invoices.

## Requirements

- R1 (E01-FR-01): Billing worker generates a PDF invoice at month close.
- R2 (E01-FR-02): Mailer dispatches PDF invoices to verified billing contacts with retry on SMTP failure.

## Constraints

- C1 (INV-1): Only paid accounts receive active invoice PDFs.

## Done when

- Monthly invoice emails send with retry tracking.

## Boundaries

- Out of scope: tax remittance filings.

## References

- none
