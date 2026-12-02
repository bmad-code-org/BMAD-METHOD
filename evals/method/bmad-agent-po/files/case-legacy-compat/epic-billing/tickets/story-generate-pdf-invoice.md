---
id: 1
type: story
title: "Generate PDF invoice at month close"
parent: epic-billing
covers: [R1]
after: []
status: done
refined: true
hitl: false
risk: low
---

# Generate PDF invoice at month close

## Description

Billing worker renders monthly PDFs accurately.

## Acceptance Criteria

1. **Generate invoice PDF** (R1 / E01-FR-01)
   **Given** an active paid workspace
   **When** the billing close job runs
   **Then** a matching PDF invoice is stored
