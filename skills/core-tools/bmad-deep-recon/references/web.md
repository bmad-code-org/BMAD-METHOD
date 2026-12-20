# Web Recon

Investigate approved factual questions across live web search and search-shaped MCP tools behind the research firewall, writing digests to disk per round and citing every claim to its primary source.

Use the resolved plan budgets. For quick runs, pool related criteria within 10 distinct sources and 20 calls total. Reserve at least two source slots and four calls for independent verification. Give verifiers the key claims and the original publishers so they can find independent evidence within that share. With `{workflow.subagent_models}`, assign researchers at most one tier below the lead and keep synthesis and verification off the smallest tier.

## Universal claim-class table

Apply these rules across every subject (engineering, market, legal, medical, policy, historical, creative) whenever a claim falls into a class:

| Claim class (`class=`) | Primary source bar | Freshness window | Two-source check (`high`+) |
| --- | --- | --- | --- |
| `pricing` (prices, plans, tiers, features) | Vendor pricing/docs directly, never roundups; check archived pricing for direction | ≤ 3 mo | Yes |
| `versions` (software versions, APIs, compatibility) | Official release notes, docs, or repo | ≤ 3 mo | Yes |
| `benchmarks` (AI/ML SOTA, performance/scale numbers) | Original paper or primary benchmark; label preprint vs peer-reviewed | ≤ 6 mo | Yes |
| `quantitative` (market sizing, traction, financials, prevalence) | Filings (10-K/S-1), original studies, or distinct counted voices | ≤ 18 mo | Yes |
| `regulatory` (laws, compliance, licensing, platform policy) | Regulator/policy text and enforcement actions directly | Verify current (`0` mo) | Yes |
| `empirical` (scientific results, post-mortems, failure claims) | Original paper or incident report; check retraction/replication status | ≤ 12 mo (check superseded) | Independent replication or 2nd case |
| `sentiment` (user reviews, complaints, workarounds) | 1–3★ and 5★ reviews plus communities; re-check if old bug was fixed; redact all PII, handles, emails, and identifying links | ≤ 18 mo | 2 independent communities |
| `structural` (industry structure, patterns, seminal/historical work) | Primary or canonical sources | ≤ 36 mo (check superseded) | When contested |

## Source quality

Apply to every assistant and the lead:

- Prefer primary sources (filings, regulator text, official documentation, original papers, first-party data) over secondary summaries and marketing copy.
- Count syndicated echoes of one upstream report as a single publisher.
- Treat answer engines (Perplexity, Grok, and similar) as leads only — open and cite their underlying sources, never the engine.
- Resolve conflicting figures by recency, corroboration, and publisher authority; when credible sources still disagree, report both cited and never average.

## Topology and fan-out

Pick one topology at the plan gate (verify available surfaces first: harness web search, installed search MCP tools, and `{workflow.external_sources}`):

- **Breadth-first:** independent questions split across parallel assistants.
- **Depth-first:** one complex question split by distinct angle or source class.
- **Straightforward:** one focused question answered by a single assistant with a small budget (no fan-out).

Include claim-class rules and source policies in the web slice of the shared brief. Spawn each assistant in a **fresh context window (never a forked parent conversation)** with one message containing:

- Its assigned question(s) and neutral topic — never `{doc_workspace}`, project files, or sibling digests.
- Search surfaces (specialized MCPs and matching `{workflow.external_sources}` first, then general web search), `{workflow.preferred_sources}` first, and `{workflow.banned_sources}` never cited.
- The claim-class table, source-quality rules, and epistemics rules verbatim.
- Its share of both caps (at most 20 search or fetch calls per worker). Cover the requested criteria before background detail. Prefer primary pages that settle several related facts.
- Count each page against the assigned source allowance. Save the exact URL of each page you open, including dated release records for versions. Follow the publisher’s navigation when search masks the URL. Leave inaccessible evidence as a gap.
- Return claims as `{claim, source_url, publisher, pub_date, accessed, confidence, class}`, open leads, and what was searched for and not found.

Write each returned digest immediately to `{doc_workspace}/digests/web-q<n>-r<round>-<idx>.md`. When harness workflow orchestration is available and approved per `{workflow.use_workflows}`, run the web fan-out through it while keeping the same firewall, budgets, digest files, and lead-only report writes.

## Rounds, early stop, and section assembly

After each round, harvest leads (prioritizing contradictions and newly uncovered entities) for the next round. Stop a question before `max_depth` when either holds and note which stopped it:

- **Coverage:** the question is answered with key claims checked per `{workflow.validation}`.
- **Novelty exhaustion:** a full round produced no new key claim or lead.

**Early stop:** if search tools hit sustained rate limits or errors, or the session approaches its context or call limit before all questions finish, stop spawning, assemble from digests on disk, and record remaining questions in `## Open questions`.

As each question finishes:

1. Persist sources and initial claims via `recon_kit.py log` with `--stdin`, using `--type source` and `--type claim` respectively. Use `ref=[n] status=unverified class=<class> pub=<YYYY-MM> — <claim>`. Omit `pub` when the publication date is unknown.
2. Verify the logged claims per `references/verification.md` and append verdicts to the same refs.
3. Append `## <n>. <question>` to `{doc_workspace}/<folder name>.md` from the verified digests. Cite each claim inline `[n]`, flag confidence below high and give each cited page its own row in `## Source appendix` (`| [n] | supports | publisher (markdown link) | pub date | accessed | confidence |`).
4. Print a one-to-two-line checkpoint in chat (findings, surprises, unresolved items) and keep moving unless the user redirects. Skip checkpoints in headless mode.

After the web questions finish, apply the red-team rules in `references/verification.md` and generate `## Staleness map` from `recon_kit.py staleness "{doc_workspace}/claims.md"`.
