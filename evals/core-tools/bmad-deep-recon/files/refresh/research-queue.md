---
title: 'Recon: Queue delivery'
topic: Queue delivery
sources: [codebase]
repository: target-repo
branch: main
commit: c2aa9f649f00f3633652300b00a5e4d4b46294ec
ask: Can a poller finish a job after eviction?
status: complete
depth: deep
validation: normal
claims: {verified: 3}
created: '2025-11-11'
updated: '2025-11-11'
---

# Queue delivery

## 1. Can a poller finish a job after eviction?

Yes, for sequential calls on the same store and ID at `c2aa9f6`. Eviction sets the state to `evicted`. The worker can still transition that record to `running` and then `completed`. See `src/queue/store.py:29-30 (JobStore.evict_job) @ c2aa9f6`, `src/queue/worker.py:10-13 (run_job) @ c2aa9f6` and `src/queue/store.py:24-27 (JobStore.transition) @ c2aa9f6`.

A successful transition returns the updated record at `src/queue/store.py:27 (JobStore.transition) @ c2aa9f6`.

This is inferred from the call path. The worker test covers completion of a freshly enqueued job at `tests/test_queue.py:5-8 (test_run_job_completes) @ c2aa9f6`.
