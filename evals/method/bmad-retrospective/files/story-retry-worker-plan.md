---
title: "Add bounded webhook retry and dead-letter routing"
type: feature
ticket: 1
created: "2026-12-01"
status: in-progress
baseline_revision: NO_VCS
route: full
route_source: pinned
risk: medium
review: thorough
review_source: pinned
lenses_ran: [verification-gap]
review_loop_iteration: 0
context:
  - docs/retry-contract.yaml
---

<frozen-after-approval reason="human-owned intent">

## Intent

**Traces:** E01-REQ-01, E01-REQ-02, INV-1, OKR-1

**Problem:** Webhook deliveries silently dropped on HTTP 5xx responses.

**Approach:** Implement bounded retry scheduling with `webhook_retry_total` instrumentation and `webhook_dlq` routing.

## Boundaries & Constraints

**Always:** INV-1 (never retry a webhook delivery more than 3 times).

**Never:** Store secrets in dead-letter payloads.

</frozen-after-approval>

## Design Notes

- Chose full-jitter exponential backoff capped at 60 seconds over fixed 5-second intervals to prevent thundering-herd retries after downstream outages (hard to reverse once partner SLAs depend on backoff windows).

## Implementation Notes

- Implemented `deliver_webhook` in `src/webhook.py` and added unit tests in `tests/test_webhook.py`.

## Verification

- `pytest tests/test_webhook.py` -- expected: 2 passed (E01-REQ-01, E01-REQ-02, INV-1, OKR-1).
