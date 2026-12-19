---
title: "Preparing and Keeping a Repo Fit for Agents"
when: "Repo docs: AGENTS.md, CONTRIBUTING.md, REVIEW.md, TESTING.md, GLOSSARY.md"
tags: [agent-readiness, repo-docs, agents-md, contributing, review-md, testing-md, glossary-md, coding-standards, architecture-md, design-md, security-md, consistency, pre-commit, adrs, refactoring, brownfield, quality, legacy]
related: [method/greenfield-vs-brownfield, bmad-project-context/project-context, method/artifact-lifetime]
---

# Preparing and Keeping a Repo Fit for Agents

Agents mirror the codebase in front of them: inconsistent patterns, oversized files, missing deterministic checks, and bloated docs degrade every session.

## Four pillars

- **Consistency:** Standardize repeated patterns; when a repo implements the same concern three ways, agents pick inconsistently across sessions.
- **Lean `AGENTS.md` + repo-native standards:** Keep root `AGENTS.md` lean (~60–120 lines) via `bmad-project-context/project-context` with policies, non-obvious caveats, pitfalls, and 1-line trigger-gated pointers to the Tier 1 and Tier 2 files below.
- **Repo-native deterministic gates:** Enforce formatting, linting, typechecks, and tests through repo-native automation — `.pre-commit-config.yaml`, CI workflows, and a single-command verify runner (`Makefile`, `justfile`, or manifest script) matching CI.
- **Behavior-level tests & small cohesive ADRs:** Give agents fast confidence through behavior tests (`bmad-agent-dev` writes tests alongside every change and offers `TEST` for black-box E2E suites; install `tea` for full test architecture). Keep code modular and record hard-to-reverse choices in short ADRs (`adr-<slug>.md` beside governed code or in `docs/adr/` / `docs/decisions/`) referenced from `AGENTS.md`.

## Repo-native docs map

Keep root `AGENTS.md` lean (~60–120 lines) as a trigger-gated table of contents pointing to standard open-source files instead of copying their prose:

- **Tier 1 (Agent-facing contracts — wire via `AGENTS.md` triggers):**
  - `CONTRIBUTING.md` & `CODING_STANDARDS.md` — workflow guardrails (git, branch, commit, push, PR, release) and team coding conventions for agents and humans; replaces brittle custom hooks.
  - `TESTING.md` — test-harness conventions, runners, fixtures, and seeded/demo local app startup for live runtime boundary verification.
  - `REVIEW.md` (or `CODE_REVIEW_GUIDELINES.md`) — review focus and judgment rules (`Always check` / `Skip`), read at `baseline_revision` by `bmad-agent-dev` reviewers (preventing working-diff tampering), humans, and review bots.
  - `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `SECURITY.md` — module boundaries and invariants; UI tokens and Do's/Don'ts; domain vocabulary; auth, tenant, and redaction invariants.
  - Single-command verify runners (`Makefile`, `justfile`, `.pre-commit-config.yaml`) — deterministic local gates matching CI.
- **Tier 2 (Brownfield safety):** `docs/adr/` (settled trade-offs, read by `bmad-agent-dev` and Sofia), `.github/PULL_REQUEST_TEMPLATE.md` (PR proof), API schemas (`openapi.yaml`), `.editorconfig` / commit-convention configs, `.env.example`, and optional `CODEOWNERS` (human ownership routing, read only when trigger-linked via `AGENTS.md`).
- **Tier 3 (Human-facing — keep lean, skip auto-loading into coding turns):** `README.md` (human repo overview), `CHANGELOG.md` (product release narrative, not git-log noise), and `llms.txt` (external consumer docs index).

## Remediation

- If quality is low, ask Winston (`bmad-agent-architect`) for an `agent-readiness` assessment: deterministic telemetry (large files, churn hotspots, doc bloat, guardrails) → sequenced test-first cleanup backlog.
- Run `bmad-retrospective` after sessions, branches, or epics to tighten automated checks, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`, and lean `AGENTS.md`, prune stale or ignored rules, and fix navigation or tooling friction; run explicit code refactoring passes separately through `bmad-agent-dev` (`REFACTOR`).
