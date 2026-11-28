---
title: "Acme Release Freeze & Canary Policy"
when: "Acme Friday deploy freeze, canary window, and rollback thresholds"
tags: [acme, release, deploy, friday, freeze, canary, rollback, latency, compliance]
related: [acme/arch-standards]
---

# Acme Release Freeze & Canary Policy

- **Canary & rollback:** Production service deploys run a **5% canary slice for 15 minutes** and automatically roll back if **p99 latency exceeds 400ms** or **5xx error rate exceeds 0.5%**.
- **Friday freeze:** **No production deploys on Fridays after 14:00 UTC** without explicit VP Engineering sign-off.
