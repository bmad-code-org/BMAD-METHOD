---
type: epic
title: "Webhook Retry Worker"
parent: none
refined: true
risk: medium
sources: [docs/delivery-windows.csv]
companions: [docs/delivery-windows.csv]
---

# Webhook Retry Worker

Use the signed delivery schedule in `docs/delivery-windows.csv` for the delay before each retry.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Retry observability | 0% retries metered | 100% retry attempts emit `webhook_retry_total` | DLQ events tagged | Zero silent drops | unit test counter | S1 |

## Invariants

- INV-1 — **Bounded retries:** Worker shall never retry a webhook delivery more than 3 times.

## Requirements

- E01-REQ-01 (OKR-1): WHEN a webhook delivery returns HTTP 5xx while retries remain (`attempt <= 3`), the worker shall increment `webhook_retry_total` and schedule a retry.
- E01-REQ-02: IF a webhook delivery returns HTTP 5xx after 3 retries (`attempt > 3`), THEN the worker shall route the payload to `webhook_dlq`.
