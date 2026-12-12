---
title: "Preparing and Keeping a Repo Fit for Agents"
when: "Agent-ready repos: consistency, hooks, small docs, ADRs"
tags: [agent-readiness, consistency, hooks, adrs, refactoring, brownfield, quality, legacy]
related: [method/greenfield-vs-brownfield, bmad-project-context/project-context, method/artifact-lifetime]
---

# Preparing and Keeping a Repo Fit for Agents

Agents mirror the codebase in front of them: inconsistent patterns, oversized files, missing tests, and bloated docs degrade every session.

## Four pillars

- **Consistency:** Standardize repeated patterns; when a repo implements the same concern three ways, agents pick inconsistently across sessions.
- **Lean `AGENTS.md` + deterministic hooks:** Hold only policies, non-obvious scoped commands, and pitfalls in `AGENTS.md` (`bmad-project-context/project-context`), and enforce fast lint, suppression, and test checks via `_bmad/custom/hooks.toml` (`bmad-customize`).
- **Behavior-level tests:** Give agents fast confidence that changes preserve behavior (`bmad-agent-dev` adds tests alongside every change; install the Test Architect module `tea` when you need a full test strategy).
- **Small cohesive files & ADRs:** Keep code modular and documentation limited to what code cannot explain — namely short ADRs (`adr-<slug>.md` beside governed code or in `docs/decisions/`) referenced from `AGENTS.md`.

## Remediation

- If quality is low, ask Winston (`bmad-agent-architect`) for an `agent-readiness` assessment: deterministic telemetry (large files, churn hotspots, doc bloat, guardrails) → sequenced test-first cleanup backlog.
- Run explicit refactoring passes at epic boundaries from `bmad-retrospective` findings as dedicated `bmad-agent-dev` changes.
