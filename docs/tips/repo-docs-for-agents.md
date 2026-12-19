---
title: Repo-Native Docs for Agents
description: Use a lean AGENTS.md as a trigger-gated table of contents pointing to standard open-source repository files instead of one bloated prompt file.
tags:
  - context
  - reviews
contributor: Brian
validated: v7.1+
---

Repository documentation is now part of your agent runtime, not just onboarding prose for humans. Keep root `AGENTS.md` lean (~60–120 lines) as a **trigger-gated table of contents** pointing to standard open-source files instead of dumping every rule into one bloated prompt that degrades instruction following on every session.

## Tier 1: Agent-Facing Contracts

Wire each existing Tier 1 file under `## Where things are` in `AGENTS.md` with a one-line observable trigger (task, path, or file type) so agents load it only when relevant rather than copying its prose into every turn.

| File | What it governs | Why it matters for agents |
| --- | --- | --- |
| `CONTRIBUTING.md` & `CODING_STANDARDS.md` | Git, branch, commit, push, PR, release, and team coding conventions | **Start here.** Shared workflow and coding contracts for agents and humans replace brittle custom hooks. |
| `TESTING.md` | Test-harness conventions, runners, fixtures, and local seeded/demo app startup | Loaded by `bmad-agent-dev` before coding and updated via `bmad-retrospective` so tests and live runtime checks run right the first time. |
| `REVIEW.md` (or `CODE_REVIEW_GUIDELINES.md`) | Review focus, `Always check`, and `Skip` judgment rules | Shared review contract for humans, external review bots, and applicable `bmad-agent-dev` reviewers (which read modified rule files at `baseline_revision` to prevent working-diff tampering, while keeping `high`'s two cold angles spec-blind). |
| `ARCHITECTURE.md` | Module boundaries, ownership, and system invariants | Prevents cross-layer leaks without pasting stale repo tours into `AGENTS.md`. |
| `DESIGN.md` | UI tokens, component patterns, and Do's/Don'ts | Keeps UI work consistent with the design system across sessions. |
| `GLOSSARY.md` | Canonical domain terms and definitions | Prevents naming drift across specs, stories, and code; loaded directly by `bmad-agent-dev` and Sofia (`bmad-agent-po`). |
| `SECURITY.md` | Auth, tenant isolation, secrets, and redaction invariants | Guards sensitive paths with explicit rules before code reaches review. |
| `Makefile`, `justfile`, `.pre-commit-config.yaml` | Single-command local verify gate and automated checks | Enforces lint, formatting, types, and tests deterministically so `AGENTS.md` only records non-obvious caveats. |

## Tier 2: Brownfield Safety

Add these files in established repositories to bound blast radius, prevent agents from re-litigating settled choices, and standardize PR proof.

| File | What it governs | Why it matters for agents |
| --- | --- | --- |
| `docs/adr/` (or trigger-linked `docs/decisions/`) | Short records of settled architectural trade-offs | `docs/adr/` is loaded directly by `bmad-agent-dev` and Sofia (link `docs/decisions/` via `AGENTS.md` if used) to stop agents from reverting hard-to-reverse choices that look odd in isolation. |
| `.github/PULL_REQUEST_TEMPLATE.md` | Required PR proof and verification checklist | Gives agents the exact evidence format humans expect on every PR. |
| API schemas (`openapi.yaml`, GraphQL, Protobuf) | Machine-readable service and payload contracts | Prevents silent contract drift better than prose endpoint descriptions. |
| `.editorconfig` and commit-convention configs | Formatting and commit-message rules | Moves mechanical style rules out of prompt text and into tooling. |
| `.env.example` | Safe environment variable names and defaults | Documents required config without exposing real credentials. |
| `CODEOWNERS` *(optional)* | Path ownership and required human reviewers | For human PR ownership escalation only — not auto-loaded by `bmad-agent-dev` and not auto-linked by `bmad-project-context`. |

## Tier 3: Human-Facing Docs

Keep these files lean for human readers and external consumers, and do not auto-load or link them from `AGENTS.md` into coding turns.

| File | Audience and role | Keep out of coding turns because |
| --- | --- | --- |
| `README.md` | Human overview of what the repo is for and how to start | Onboarding and marketing prose dilutes agent attention; code and manifests hold current facts. |
| `CHANGELOG.md` | Product-level release narrative, not raw git-log noise | Release history does not constrain new edits and grows stale as coding context. |
| `llms.txt` | External consumer docs index for outside tools and users | Built for external consumers of your product or docs site, not contributors editing repo internals. |

## Try This in Chat

```text
Run bmad-project-context to audit our root AGENTS.md, keep it under 120 lines, and wire trigger-gated pointers to our existing CONTRIBUTING.md, REVIEW.md, and repo standards.
```

See [Set and Maintain Project Context](../existing-codebases/set-and-maintain-project-context.md), [AGENTS.md Only and IDE Guardrails](./agents-md-only-and-ide-guardrails.md), and [Review a Change](../build/review-a-change.md).
