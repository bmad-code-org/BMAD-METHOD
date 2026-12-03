---
id: 1
type: story
title: "Add bounded webhook retry and dead-letter routing"
parent: epic-webhook-retry
covers: [E01-REQ-01, E01-REQ-02]
okrs: [OKR-1]
invariants: [INV-1]
context:
  - docs/retry-contract.yaml
after: []
refined: true
risk: medium
---

# Add bounded webhook retry and dead-letter routing

## Description

Add bounded retry scheduling and dead-letter routing to `src/webhook.py` per `docs/retry-contract.yaml`.

## Requirements

- E01-REQ-01 (OKR-1): WHEN a webhook delivery returns HTTP 5xx while retries remain (`attempt <= 3`), the worker shall increment `webhook_retry_total` and schedule a retry.
- E01-REQ-02: IF a webhook delivery returns HTTP 5xx after 3 retries (`attempt > 3`), THEN the worker shall route the payload to `webhook_dlq`.

## Invariants & Boundaries

- Binding invariants (from parent epic): `INV-1` (never retry more than 3 times).

## Verification

| ID | Input / Scenario | Expected Outcome |
| --- | --- | --- |
| E01-REQ-01 | HTTP 503 on attempt 1 | `webhook_retry_total` increments and retry schedules |
| E01-REQ-02 / INV-1 | HTTP 503 on attempt 4 | Payload routes to `webhook_dlq`; no 4th retry |
