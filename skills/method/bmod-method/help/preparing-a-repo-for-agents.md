---
title: "Preparing and Keeping a Repo Fit for Agents"
when: "Agent-ready repos: consistency, small docs, ADRs"
tags: [agent-readiness, consistency, adrs, refactoring, brownfield, quality, legacy]
related: [method/greenfield-vs-brownfield, bmad-project-context/project-context, method/artifact-lifetime]
---

# Preparing and Keeping a Repo Fit for Agents

Agents mirror the codebase in front of them: inconsistent patterns, oversized files, missing tests, and bloated docs degrade every session.

## Four pillars

- **Consistency:** Standardize repeated patterns; when a repo implements the same concern three ways, agents pick inconsistently across sessions.
- **Lean `AGENTS.md`:** Hold only policies, non-obvious commands, and pitfalls (`bmad-project-context/project-context`).
- **E2E & API tests:** Give agents fast confidence that changes preserve behavior (`bmad-qa-generate-e2e-tests` adds coverage for existing features).
- **Small cohesive files & ADRs:** Keep code modular and documentation limited to what code cannot explain — namely short ADRs (`adr-<slug>.md` beside governed code or in `docs/decisions/`) referenced from `AGENTS.md`.

## Remediation

- If quality is low, ask Winston (`bmad-agent-architect`) for an `agent-readiness` assessment: deterministic telemetry (large files, churn hotspots, doc bloat, guardrails) → sequenced test-first cleanup backlog.
- Run explicit refactoring passes at epic boundaries from `bmad-retrospective` findings as dedicated `bmad-build` changes.
