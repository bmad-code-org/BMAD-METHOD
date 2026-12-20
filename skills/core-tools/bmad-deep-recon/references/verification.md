# Verification

Verify claims per question as digests land using fresh-context verifier subagents (never a forked parent conversation, and never an end-of-run rewrite pass over accumulated context).

## Validation levels

Apply the resolved `{workflow.validation}` level (user request > config > default `normal`):

- **`normal`:** verify **key claims** only (claims an answer directly depends on) — one independent check each at landing. Other claims ship with their single source cited and confidence marked.
- **`high`:** on codebase and corpus runs, verify every claim in the section; on web runs, cross-check every claim in the two-source classes of `./web.md` and run the red-team pass on major conclusions regardless of `{workflow.red_team}`.
- **`max`:** verify every ledger claim, require primary sources whenever one exists (secondary reporting alone does not verify), run the red-team pass at full breadth on web/mixed runs, and follow one extra call edge on codebase runs.

## Independence and verdicts

On web runs, **independent** means a different publisher with distinct underlying data or reporting — not a syndication, republication, or two marketing pages from one vendor. One imported report counts as a single publisher regardless of its internal links.

Check the persisted ledger against the evidence, including literal amounts. Record every verification result in `claims.md` by appending a fresh `claim` line with the same `ref=[n]` and `--by verifier` (last status wins in `recon_kit.py tally` and `staleness`):

- **`verified`:** independent source, raw file, or re-run query confirms the claim (for figures, match the value, units, denominator and scope).
- **`disputed`:** credible sources materially disagree; report both values cited and never average.
- **`unverified`:** no independent check settled the claim within budget; keep the claim flagged inline.
- **`overturned`:** evidence contradicts the claim. Correct the report, retain the old verdict history and log the new finding under its own ref for future refreshes.

Verification adjusts status, flags, and contradicted facts — never rewrite unrelated prose.

Mark confidence per claim (never per section) on web claims: **high** (verified, fresh, primary/credible publisher), **medium** (single credible fresh source), or **low** (stale, weak publisher, or disputed), plus an explicit `unverified` tag when unchecked.

## Red-team skeptic pass (web and mixed runs)

Run when `{workflow.red_team}` is `"on"`, accepted at the plan gate under `"offer"`, or enabled by `high`/`max` validation:

1. For each major factual conclusion, spawn a fresh-context skeptic subagent given only the stated conclusion and a search budget — no supporting evidence and no run context.
2. The skeptic hunts for disconfirming evidence: counter-examples, failed deployments, conflicting primary data, or stronger alternative explanations.
3. Weigh what returns: revise any conclusion contradicted by stronger primary evidence, and place surviving cited counter-evidence in `## Disconfirming evidence`. If a real search finds no disconfirming evidence, state what was searched for and not found.
