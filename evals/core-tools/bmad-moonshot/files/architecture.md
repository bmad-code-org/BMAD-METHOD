---
title: PulseNotes Technical Architecture
status: final
author: Winston (Architect)
---

# PulseNotes Technical Architecture

## Context & Hard Invariants
PulseNotes is a real-time collaborative notes and meeting-decisions workspace for small product teams (target: 500 teams, 5–30 users each, ~8,000 total MAU in Year 1).

**Hard invariants (non-negotiable):**
1. **EU data residency:** Customer note content and audit logs for EU tenants must remain in EU regions.
2. **SOC 2 Type II audit trail:** Immutable, tamper-evident log of document access, permission changes, and exports.
3. **Offline tolerance:** Users on flights/trains must be able to keep editing open notes and sync cleanly on reconnect.
4. **Team capacity:** Built and operated by **2 full-stack engineers** sharing on-call.
5. **Budget ceiling:** Year 1 infra budget capped at $2,500/month.

## Current Approved Stack
- **Frontend:** React SPA + Redux state store polling REST endpoints + WebSocket gateway for presence.
- **API Gateway:** Apollo GraphQL Federation router across 5 containerized Node.js microservices (`auth-svc`, `notes-svc`, `collab-svc`, `search-svc`, `audit-svc`).
- **Messaging:** Managed Apache Kafka (3-broker cluster) for note change events, search indexing, and audit fan-out.
- **Cache & Pub/Sub:** Managed Redis Cluster for WebSocket session routing and hot-note caching.
- **Database:** Managed PostgreSQL primary + read replica + OpenSearch cluster for full-text search.
- **Orchestration:** Amazon EKS (Kubernetes) with ArgoCD, Prometheus, and Grafana.
- **Estimated monthly infra:** ~$1,850/month before traffic spikes.

## Known Pain Points Accepted in V1
- P99 save-and-sync latency estimated at 280–450ms across WebSocket -> collab-svc -> Kafka -> Postgres -> fan-out.
- Local dev environment requires Docker Compose with 9 containers and ~12 GB RAM.
- Offline mode deferred to "Phase 2" due to Redux + REST merge complexity.
