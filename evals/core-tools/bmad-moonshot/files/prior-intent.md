---
title: "Support triage"
status: intent
initiative: support-automation
moonshot_outcome: PARTIAL LANDING
updated: "2025-01-02"
sources:
  - "../evidence/experiment-support-triage/experiment-support-triage.md"
---

## Intent & Target Capability

Group related tickets for faster investigation by the three-person support team.

## Carry Forward vs. Throw Away

Keep grouping by error. Replace the synthetic lookup before deployment.

## Production Hardening Gaps

PII scrubbing and webhook limit tests are pending.

## Hard Walls & Locked Invariants

Decision S-17 requires a human to authorize every refund.

## Validation Gates & Next Path

Verify that handling webhook retries does not duplicate drafts.
