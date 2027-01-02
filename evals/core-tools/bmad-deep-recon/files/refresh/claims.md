---
topic: Queue delivery
sources: codebase
created: '2025-11-11'
---

- (decision) Check sequential delivery in one store at c2aa9f6.
- (claim) ref=[1] status=verified kind=code — An evicted ID can still complete via run_job. src/queue/worker.py:10-13 (run_job) @ c2aa9f6 and src/queue/store.py:24-27 (JobStore.transition) @ c2aa9f6 and src/queue/store.py:29-30 (JobStore.evict_job) @ c2aa9f6
- (claim) ref=[2] status=verified kind=code — A successful transition returns the record. src/queue/store.py:27 (JobStore.transition) @ c2aa9f6
- (claim) ref=[3] status=verified kind=code — The worker test covers a freshly queued ID. tests/test_queue.py:5-8 (test_run_job_completes) @ c2aa9f6
- (event) Checked the worker, store and test at c2aa9f6.
