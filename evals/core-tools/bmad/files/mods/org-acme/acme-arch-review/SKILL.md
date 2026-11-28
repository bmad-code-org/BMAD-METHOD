---
name: acme-arch-review
description: 'Reviews Acme service designs against PostgreSQL 16 RLS, Kafka transactional outbox, and EU data residency rules. Use when running Acme architecture sign-off.'
---
# Acme Architecture Review

Verify datastore choice (PostgreSQL 16 with `tenant_id` RLS, no MongoDB), Kafka transactional outbox (`acme.events.v2`), and `eu-central-1` EU PII pinning, writing findings to `acme-arch-review.md`.
