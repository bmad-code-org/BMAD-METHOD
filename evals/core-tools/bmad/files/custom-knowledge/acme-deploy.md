---
title: "Acme Canary Deploy & Rollback Policy"
when: "Canary rollout percentage, bake window, and p99 rollback trigger"
tags: [canary, deploy, rollback, latency, p99, release, acme]
---

# Acme Canary Deploy & Rollback Policy

Every production service change deploys to a **5% canary slice for 15 minutes** and rolls back automatically if **p99 latency exceeds 400ms** or 5xx error rate exceeds 0.5%.
