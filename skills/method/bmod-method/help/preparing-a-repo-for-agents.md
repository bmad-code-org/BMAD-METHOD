---
title: "Preparing and Keeping a Repo Fit for Agents"
when: "Repo docs for agents: CONTRIBUTING.md, REVIEW.md, lean AGENTS.md, gates, hooks"
tags: [agent-readiness, repo-docs, agents-md, contributing, review-md, architecture-md, design-md, security-md, codeowners, consistency, hooks, pre-commit, adrs, refactoring, brownfield, quality, legacy]
related: [method/greenfield-vs-brownfield, bmad-project-context/project-context, method/artifact-lifetime]
---

# Preparing and Keeping a Repo Fit for Agents

Agents mirror the codebase in front of them: inconsistent patterns, oversized files, missing deterministic checks, and bloated docs degrade every session.

## Four pillars

- **Consistency:** Standardize repeated patterns; when a repo implements the same concern three ways, agents pick inconsistently across sessions.
- **Lean `AGENTS.md` + repo-native standards:** Keep root `AGENTS.md` lean (~60–120 lines) via `bmad-project-context/project-context` with policies, non-obvious caveats, pitfalls, and 1-line trigger-gated pointers to the Tier 1 and Tier 2 files below.
- **Repo-native deterministic gates + lean lifecycle hooks:** Enforce formatting, linting, typechecks, and tests through repo-native automation — `.pre-commit-config.yaml`, CI workflows, and a single-command verify runner (`Makefile`, `justfile`, or manifest script) matching CI — paired with lean BMad lifecycle hooks in `_bmad/custom/hooks.toml` (`bmad-customize`) for ticket-state, plan-invariant, and AC-proof checks.
- **Behavior-level tests & small cohesive ADRs:** Give agents fast confidence through behavior tests (`bmad-agent-dev` writes tests alongside every change and offers `TEST` for black-box E2E suites; install `tea` for full test architecture). Keep code modular and record hard-to-reverse choices in short ADRs (`adr-<slug>.md` beside governed code or in `docs/adr/` / `docs/decisions/`) referenced from `AGENTS.md`.

## Repo-native docs map

Keep root `AGENTS.md` lean (~60–120 lines) as a trigger-gated table of contents pointing to standard open-source files instead of copying their prose:

- **Tier 1 (Agent-facing contracts — wire via `AGENTS.md` triggers):**
  - `CONTRIBUTING.md` — primary workflow contract (git, branch, commit, push, PR, release, tests) for agents and humans; replaces brittle custom hooks.
  - `REVIEW.md` — testing and review focus (`Always check` / `Skip`), read from the default/base branch by `bmad-code-review`, humans, and review bots.
  - `ARCHITECTURE.md`, `DESIGN.md`, `SECURITY.md` — module boundaries and invariants; UI tokens and Do's/Don'ts; auth, tenant, and redaction invariants.
  - Single-command verify runners (`Makefile`, `justfile`, `.pre-commit-config.yaml`) — deterministic local gates matching CI.
- **Tier 2 (Brownfield safety):** `CODEOWNERS` (blast-radius escalation), `docs/adr/` (settled trade-offs), `.github/PULL_REQUEST_TEMPLATE.md` (PR proof), API schemas (`openapi.yaml`), `.editorconfig` / commit-convention configs, and `.env.example`.
- **Tier 3 (Human-facing — keep lean, skip auto-loading into coding turns):** `README.md` (human repo overview), `CHANGELOG.md` (product release narrative, not git-log noise), and `llms.txt` (external consumer docs index).

## Remediation

- If quality is low, ask Winston (`bmad-agent-architect`) for an `agent-readiness` assessment: deterministic telemetry (large files, churn hotspots, doc bloat, guardrails) → sequenced test-first cleanup backlog.
- Run `bmad-retrospective` after sessions, branches, or epics to tighten automated checks, `REVIEW.md`, `CONTRIBUTING.md`, and lean `AGENTS.md`, prune stale or ignored rules, and fix navigation or tooling friction; run explicit code refactoring passes separately through `bmad-agent-dev` (`REFACTOR`).
