---
id: 1
type: story
title: "Export orders to CSV"
parent: epic-legacy-export
covers: [R1, R2]
after: []
refined: true
risk: low
---

# Export orders to CSV

## Description

Add a CSV export function in `src/export.py`.

## Acceptance Criteria

- Given a list of orders, when export_csv runs, then output contains a header row and one row per order (R1).
- Given an order name with a comma, when export_csv runs, then the field is RFC-4180 quoted (R2).
