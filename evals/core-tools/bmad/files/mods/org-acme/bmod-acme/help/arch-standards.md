---
title: "Acme Backend Architecture Standards"
when: "Acme backend standards: Postgres 16 RLS, Kafka outbox, EU residency"
tags: [acme, architecture, postgres, mongodb, kafka, outbox, eu, residency, pii, tenancy]
related: [acme/ux-guidelines, acme/release-and-compliance]
---

# Acme Backend Architecture Standards

- **Primary datastore:** Standardize on **PostgreSQL 16** with row-level tenant isolation (`tenant_id` RLS). **MongoDB is prohibited** for new production services.
- **Async events:** Use the **transactional outbox pattern** publishing to Kafka (`acme.events.v2` envelope); never dual-write directly to Kafka from HTTP handlers.
- **EU data residency:** Customer PII for EU tenants must stay pinned in **`eu-central-1` (Frankfurt)** with zero cross-region replication to `us-east-1`.
