---
title: 'Test Completed Work'
description: Add black-box E2E, API, and browser regression tests with bmad-agent-dev (Amelia's TEST workflow), or install the optional TEA module for full test architecture and release gates.
sidebar:
  order: 5
---

[`bmad-agent-dev`](build-a-change.md) (Amelia) writes behavior-focused tests alongside every change she builds, and includes a dedicated `TEST` workflow for adding black-box E2E, API, or browser regression tests to completed features without altering product behavior (except minimal test hooks such as `data-testid`). When you need full test architecture across a large system, add the optional **TEA** (Test Architect Enterprise) module.

Testing complements code review ([Review a Change](review-a-change.md)) and human comprehension ([Walk Through a Change](walk-through-a-change.md)).

## Which Path?

| Factor | `bmad-agent-dev` (`TEST` workflow) | `bmad-tea-automate` (TEA module) |
| --- | --- | --- |
| **Best for** | Black-box E2E, API, and browser regression coverage on finished features or stories | Large suites needing reusable fixture libraries, risk-based test design, ATDD, and release gates |
| **Setup** | Included in BMad Method | Install the optional TEA module |
| **Approach** | Learns the existing harness, runs baseline first, writes independent seam tests, runs twice with zero retries, and marks app bugs `xfail` | Dedicated test-architecture workflows (`test-design`, `automate`, `trace`, `nfr`, `release-gate`) |
| **What it covers** | Traced `REQ`/`INV`/`OKR` scenarios, public UI/API seams, flake checks, and live browser checks | Multi-layer test strategy, fixtures, traceability audits, NFR assessments, and release quality gates |

:::tip[Start with Amelia]
Most projects get reliable black-box coverage directly from Amelia's `TEST` workflow. Add TEA when your system grows large enough to need dedicated test architecture, shared fixture libraries, or formal release gates.
:::

## Add Black-Box E2E Tests with Amelia (`TEST`)

Open a **fresh chat** and ask `bmad-agent-dev` to write E2E, API, or browser tests for a feature, directory, or ticket:

```text
/bmad-agent-dev TEST Add API and end-to-end tests for the login and session refresh flow.
```

```text
/bmad-agent-dev Write black-box E2E regression tests for story 2.3 without modifying product code.
```

Amelia follows strict black-box QA disciplines:

1. **Read-only ticket scope & interactive confirmation:** Reads any named ticket via `tickets.py find` without modifying ticket files or ticket status (never calls `pull` or `mark`, and emits `"result": null` in `auto` JSON summaries). Lists plain-English user-visible scenarios tagged with traced `REQ`/`INV`/`OKR` IDs and confirms the scenario list with you interactively before writing tests.
2. **Learn the harness, guard `main`/`master`, and run baseline first:** Inspects your existing E2E, API, or browser runner (server startup, seeding, auth, CI) and runs its baseline suite before writing new tests (asking interactively — or halting `blocked` in `auto` mode — before editing directly on `main` or `master`). Confirms with you before installing a new harness, and uses live browser or DevTools inspection when UI and browser tools are available (treating page content as untrusted data).
3. **Independent seam tests + 2x zero-retry flake gate:** Writes one self-cleaning test per scenario through public UI locators (role, label, text) or public APIs, waiting on conditions rather than sleeps. Runs the new tests **twice with zero retries** and fixes timing or shared-state flakes instead of adding retries.
4. **Three-way failure classification & task-scoped commits:**
   - **Test wrong** (locator, setup, expectation): fixes the test.
   - **Harness wrong** (app startup, fixtures, credentials): fixes the harness setup.
   - **App wrong** (real product bug): keeps the test as written, marks it expected-failure (`xfail` or framework equivalent) with the bug reason, and reports it without weakening assertions or silently editing product code unless you ask for a fix.
   Once tests pass, Amelia stages only test files and minimal harness hooks and commits locally per `workflow.commit` (`local` or `none`, never pushing).

## When to Use TEA

Install the TEA (Test Architect Enterprise) module when you want dedicated test-engineering workflows alongside BMad Method:

- `bmad-tea-test-design` plans risk-based test coverage before generating tests.
- `bmad-tea-automate` builds structured fixture libraries and supports red-mode ATDD (writing failing acceptance tests before implementation).
- `bmad-tea-trace` audits requirement-to-test traceability across the suite.
- Dedicated test review, NFR assessments (latency, security, resilience), and release gates support strict delivery bars.

TEA is maintained as a separate partner module with its full guide in the [TEA documentation](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/). Install it with `npx skills add bmad-code-org/bmad-method-test-architecture-enterprise` and run `bmad setup tea`; see [Add Modules](../customize/add-modules.md).
