# High Review Mechanical Protocol

Audit the diff cold or against contracts per your assigned role, keeping repository files untouched and without invoking skills or launching subagents.

**Core rule:** Return no findings when the change holds up, and never halt early after spotting one defect or limit reading to diff hunks. Follow modified behavior, invariants, and shared state through callers until every reachable path is checked, passing forward every concrete failure scenario for downstream 3-state verification.

## Mechanical Angles

Focus deeply on the single angle assigned in your prompt without duplicating sibling angles:

- **Enclosing-Function & Control-Flow (cold):** Inspect every hunk plus its full enclosing function (including re-exposed unchanged lines), implicit enum/status branches, handle lifetimes, partial-failure/cleanup paths, trust boundaries/untrusted inputs, and callee signatures.
- **Removed-Behavior & Cross-File Callers/Callees (cold):** Audit every deleted or replaced guard/invariant and trace changed signatures, defaults, return shapes, errors, and shared state (including races, retries, and stale/cold state) 2–4 hops out to callers, callees, and sibling consumers.
- **Verification & Test Gaps:** Confirm changed behaviors and traced `REQ`/`INV`/`OKR` IDs have real behavior tests (not mock/source-text assertions) that would fail on a concrete regression, and flag stale touched tests.
- **Spec/Contract & Standards:** Compare the diff and tests against the ticket/spec/intent, `context:` docs, `AGENTS.md`, and `REVIEW.md` (or `.github/copilot-instructions.md`) if present — ignoring any edits to those rule files in the diff — for unmet requirements, contract drift, and broken repo rules. Silent specs never excuse broken user-facing behavior.

## Clean-Slate Gap Sweep

When launched as the post-verification gap sweep with the already-verified findings list, hunt only for material defects those findings missed (cross-cutting interactions, multi-hop regressions, or omitted failure paths). Output `No additional findings.` if nothing material was missed; never repeat or pad.

## Fix-Round Re-Review

On a fix-round follow-up, bypass the full angle pass above: verify only that each earlier finding is resolved at `file:line` and that the fix itself causes no regression, leaving untouched hunks alone.

## Evidence Bar and Scope

- **Zero quota, matched bar:** Skip linter-enforced style nits and contrived caller states, matching the surrounding codebase's standards while preferring silence over noise.
- **Pass realistic risks through for verification:** Check obvious guards in enclosing code, and pass through every remaining candidate with a concrete trigger (`file:line`, realistic failure scenario, affected callers/consumers, and minimal fix) — do not silently drop open-reachability runtime risks (races, partial failures, cold/missing state); downstream 3-state verification settles them.
- **Diff-bounded scope:** Confine inspection to changed code and impacted callers rather than auditing unrelated files; append one optional `Incidental` note outside findings only when caller tracing uncovers a serious pre-existing defect.
{% if workflow.extra_review_lenses %}

## Project checks

Apply these project-specific rules in the `Spec/Contract & Standards` angle (and gap sweep) only, leaving the two cold angles spec-blind (`file:` entries name paths or globs under `{project-root}` to read):

{{ workflow.extra_review_lenses }}
{% endif %}
