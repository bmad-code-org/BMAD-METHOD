---
title: "Implementation Skills in Detail"
when: "bmad-agent-dev (Amelia): build, auto mode, hooks, AC proof"
tags: [implementation, bmad-agent-dev, amelia, auto, hooks, contracts, replan, refined-story, bmad-build, bmad-build-auto]
related: [method/review-choices, method/ticketing-and-epics, method/preparing-a-repo-for-agents]
---

# Implementation Skills in Detail

Amelia (`bmad-agent-dev`) is the single builder for stories, features, diff simplification (`SIMPLIFY`), refactors (`REFACTOR`), debugging (`DEBUG`), black-box E2E tests (`TEST`), bug fixes, and unattended runs: she clarifies ambiguities, plans when needed, implements, tests, simplifies, reviews, and commits locally (never pushes). `bmad-build` and `bmad-build-auto` remain installed as deprecated compatibility aliases usable by name from users, wrapper skills, or orchestrators (`bmad-build-auto` preserves legacy `bmad-loop` output contracts, and interactive runs emit a one-line notice pointing to `bmad-agent-dev`).

## Modes, sizing & contract loading

- **Accepted inputs:** Free text, ticket ref (`1.2`, file, or title), nothing (next ready ticket), an existing plan to resume, an intent file, or conversation context. Pass `auto` (or `mode=auto`) for unattended single-ticket or factory runs (`Halt after planning.` supported).
- **Proportional `LIGHT` vs. `HEAVY`:** Localized low-risk fixes with no ticket, no explicit ACs, and no planning checkpoint take `LIGHT` (direct fix, regression test, scoped checks, commit — no plan file). Any ticket (`tickets.toml` entry, fleshed or unfleshed), explicit ACs, `CODEOWNERS`-protected path, planning checkpoint, or risky/ambiguous work takes `HEAVY` with a persistent `<type>-<slug>-plan.md` (or `plan-<slug>.md` when unticketed), pausing for plan approval in `interactive` mode.
- **Straight to Amelia vs. Sofia standalone `backlog/` ticket → Amelia:** Go straight to Amelia for clear, self-contained changes needing no ticket (local `*-plan.md` files are never pushed to external trackers). Start with Sofia (`bmad-agent-po`) for a standalone `backlog/story-<slug>.md` first when you want to refine requirements and edge cases before coding, hand off to a fresh/headless `auto` session, or track and sync the change in your Obeya board and external tracker.
- **Ticket `context:` & repo-native standards:** Reads the story (or entry), its own `context:` paths (populated by Sofia with relevant `DESIGN.md`, `EXPERIENCE.md`, and architecture contracts), `AGENTS.md`, trigger-gated repo standards (`CONTRIBUTING.md`, `ARCHITECTURE.md`, `DESIGN.md` on UI edits, `SECURITY.md`, `CODEOWNERS`, base-branch `REVIEW.md`), and prior sibling plans' `## Intent & Invariants` and `## Design & Files`. Copies story `REQ`/`CAP`/`FR`/`R<n>`, `INV-N`, and `OKR-N` IDs verbatim without editing ticket files.
- **Truthful AC proof & ticket status:** Appends `## Verification & AC Proof` mapping every traced ID to post-edit file:line and executed test results, advances plan `status` to `built` via `tickets.py mark` (or `blocked` with `blocked_reason`), and reports genuine out-of-scope pre-existing bugs as 1-line `Follow-ups:` bullets in the closing summary.

## Verification hooks, review & midstream changes

- **Opt-in lifecycle hooks:** Configure `_bmad/custom/hooks.toml` (and personal `hooks.user.toml`; `off` | `advisory` | `block`) through `bmad-customize` (`Hooks`) for bounded `Stop` verification of ticket status, plan invariants, verbatim AC proof, review record presence, added-diff hygiene (skipped tests, stubs, unexplained `src/` suppressions), and fast touched-file lint checks across Claude Code, Antigravity, Codex, and Cursor (capped by `max_loops` and unchanged-tree bypass), plus compaction context survival on Claude Code (`PreCompact` and `SessionStart`) and Codex (`SessionStart`).
- **Bounded review, process knobs & loops:** Built-in review defaults to `thorough` (one pointer-only blind reviewer subagent), with `quick` (inline diff review), `cross-model` (second model family when supported), and `none` options (`method/review-choices`), capped by `max_loops`. Customize `plan` (`always` | `interactive-only` | `none`) and `commit` (`local` | `none`) per project or run, and invoke `SIMPLIFY` on demand for post-build cleanup.
- **Midstream pivots/blockers:** Start a fresh chat with Sofia (`bmad-agent-po`) to `REPLAN` ("this changed, what now") rather than patching future stories ad hoc.
