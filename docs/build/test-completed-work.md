---
title: 'Test Completed Work'
description: Add behavior-focused unit, API, and end-to-end tests with bmad-agent-dev (Amelia), or install the optional TEA module for full test architecture and release gates.
sidebar:
  order: 5
---

[`bmad-agent-dev`](build-a-change.md) (Amelia) writes behavior-focused tests alongside every change she builds — covering acceptance criteria, failure paths, edge cases, and regressions while keeping prior-story tests green. When you want dedicated API or end-to-end tests added to existing features, or deeper test architecture across a large system, choose between Amelia directly and the optional **TEA** (Test Architect Enterprise) module.

Testing complements code review ([Review a Change](review-a-change.md)) and human comprehension ([Walk Through a Change](walk-through-a-change.md)).

## Which Path?

| Factor | `bmad-agent-dev` (Amelia) | `bmad-tea-automate` (TEA module) |
| --- | --- | --- |
| **Best for** | Unit, integration, API, and E2E coverage added during delivery or on finished features | Large suites needing reusable fixture libraries, risk-based test design, ATDD, and release gates |
| **Setup** | Included in BMad Method | Install the optional TEA module |
| **Approach** | Traces live callers and ACs, tests behavior at public seams, and rejects tautological assertions or mock drift | Dedicated test-architecture workflows (`test-design`, `automate`, `trace`, `nfr`, `release-gate`) |
| **What it covers** | Feature ACs, edge cases, regressions, API and E2E flows in your existing framework | Multi-layer test strategy, fixtures, traceability audits, NFR assessments, and release quality gates |

:::tip[Start with Amelia]
Most projects get strong coverage straight from `bmad-agent-dev` plus repository hooks (`_bmad/custom/hooks.toml`). Add TEA when your system grows large enough to need dedicated test architecture, structured fixture libraries, or formal release quality gates.
:::

## Add Tests for Existing Features with Amelia

Open a **fresh chat** and ask `bmad-agent-dev` to add API or end-to-end coverage for a feature, directory, or ticket:

```text
/bmad-agent-dev Add API and end-to-end tests for the login and session refresh flow.
```

```text
/bmad-agent-dev Add regression tests covering edge cases in story 2.3 without modifying production behavior unless a real bug surfaces.
```

Amelia inspects your existing test setup, writes deterministic behavior tests at public seams (avoiding tautological checks, mocked-away integration logic, or skipped assertions), runs the suite, and reports exact pass/fail evidence.

## Pair with Lifecycle Hooks

Configure `_bmad/custom/hooks.toml` through `bmad-customize` so every ticketed coding session enforces:

- `Stop` verification of terminal ticket status, plan invariants, and verbatim non-placeholder AC proof across Claude Code, Antigravity, Codex, and Cursor
- Compaction context survival (`PreCompact` and `SessionStart`) so active ticket IDs and baselines survive long sessions

## When to Use TEA

Install the TEA (Test Architect Enterprise) module when you want dedicated test-engineering workflows alongside BMad Method:

- `bmad-tea-test-design` plans risk-based test coverage before generating tests.
- `bmad-tea-automate` builds structured fixture libraries and supports red-mode ATDD (writing failing acceptance tests before implementation).
- `bmad-tea-trace` audits requirement-to-test traceability across the suite.
- Dedicated test review, NFR assessments (latency, security, resilience), and release gates support strict delivery bars.

TEA is maintained as a separate partner module with its full guide in the [TEA documentation](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/). Install it with `npx skills add bmad-code-org/bmad-method-test-architecture-enterprise` and run `bmad setup tea`; see [Add Modules](../customize/add-modules.md).
