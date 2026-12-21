# Research Dossier: Local-First AI Agent Architectures (Q3–Q4 2026)

Raw collected notes and conflicting sources for synthesis. Keep every factual claim grounded in these sources; do not invent external benchmarks.

## Source A — Internal Engineering Benchmark (Oct 2026, 12-laptop M3/M4 testbed)
- Running 8B Q4 quantized models locally yielded 48 tok/s median throughput and 92ms TTFT, vs. 640ms median TTFT on hosted frontier APIs over corporate VPN.
- However, on multi-step tool-calling tasks (15+ tools), 8B Q4 models dropped from 89% accuracy (frontier cloud) to 41% accuracy — primarily from malformed JSON arguments and missed stop conditions.
- Hybrid routing (local 8B for classification/extraction/autocomplete + frontier API for multi-step planning) cut API token spend by 63% while holding overall task success at 86%.

## Source B — Enterprise CISO Survey (Sept 2026, n=140 Fortune 1000 buyers)
- 74% cited "data never leaves device" as their #1 stated preference for local AI tools.
- Paradox: in actual procurement over the prior 12 months, 81% of those same buyers approved Zero-Data-Retention (ZDR) cloud enterprise endpoints rather than local weights — citing endpoint patching burden, inability to audit local prompt logs for compliance, and GPU/RAM hardware refresh costs ($1,400–$2,200/seat).

## Source C — SQLite WAL & Local Sync Post-Mortem (Aug 2026, SyncMesh Engineering Blog)
- Moving agent state into local SQLite WAL files gave sub-2ms reads and zero-network startup.
- Under 4+ concurrent local subagents writing simultaneously, SQLite `SQLITE_BUSY` lock contention caused 11% task retries unless writes were serialized through a single-writer daemon or sharded per-agent.
- Cross-device CRDT sync of full agent transcripts inflated sync payloads 9x; syncing only structured decisions/memory summaries kept monthly sync under 12 MB/user.

## Source D — Indie Developer Field Notes (Nov 2026, 38 solo/small-team interviews)
- Users loved instant offline responsiveness and zero per-token anxiety during messy exploratory work.
- Top abandonment reason (58% of churned local-first tools): silent model-quality decay — users blamed the app when a quantized local model gave worse answers than their cloud tab, even though the UI was faster.
- Winning pattern among the 6 highest-retained tools: transparent "local draft / cloud escalate" handoff with visible confidence triggers, rather than ideological "100% local-only" positioning.

## Source E — Battery & Thermal Reality Check (Oct 2026, LaptopLab)
- Sustained local 14B inference drained MacBook Air M3 batteries 3.4x faster than API calls (2.5 hours vs. 8.5 hours) and triggered thermal throttling after 11 minutes of continuous agent loops.
