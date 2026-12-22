# Product Brief: DockWatch

## Problem

Support engineers investigating dropped customer webhooks currently run ad-hoc database queries to inspect dead-letter payloads and manually curl staging endpoints to reproduce delivery failures.

## Target Audience

- Tier-2 support engineers and on-call responders triaging failed webhook deliveries.

## Proposed Solution

DockWatch provides a read-only inspector over dead-letter queues with payload diffing and an audited single-event manual replay action.

## Open Questions

- Should replay permissions require secondary approval when replaying batches larger than 50 events?

## Initial Pilot Milestones

- Week 1: Ship read-only dead-letter search for internal support engineers.
- Week 2: Enable audited single-event replay on non-billing webhook topics.
