---
title: "Upgrading from BMad v6 to v7"
when: "Retired v6 skills/files & bmad migrate method"
tags: [language, v6, v7, migrate, migration, deprecated, retired, sprint-status, epics-md, bmad-spec, bmad-ticket, bmad-quick-dev, bmad-help, bmad-correct-course, document-project]
related: [method/ticketing-and-epics, method/greenfield-vs-brownfield]
---

# Upgrading from BMad v6 to v7

Review legacy languages before cleanup. Only adopt chat settings personally. Keep newer choices when they conflict. After earlier cleanup, recover just the language values from a known migration backup or enter them again in setup.

v7 replaces fragmented v6 files and standalone workflows with the fractal Intent-Spec Tree and specialist agents on `bmad-facilitate`.

## Where v6 concepts moved

| v6 skill / file | v7 equivalent |
|---|---|
| `bmad-help` + installer menus | `bmad` (`bmad setup`, `bmad status`, `bmad migrate`, Help) |
| `bmad-spec` + `bmad-ticket` + `bmad-create-epics-and-stories` + `bmad-sprint-planning` + `bmad-correct-course` | Sofia (`bmad-agent-po`: Minimal Altitude SOT, slicing, Epic Inception, board, `REPLAN`) |
| `epics.md` + `sprint-status.yaml` | Fractal folders (`program-*` / `initiative-*` / `epic-*`) with `tickets/tickets.toml` and local `story-*-plan.md` |
| `bmad-product-brief`, `bmad-prfaq` | Mary (`bmad-agent-analyst`) on `bmad-facilitate` |
| `bmad-prd` | John (`bmad-agent-pm`: `prd-program`, `prd`, `prd-epic`) |
| `bmad-ux`, `bmad-architecture` | Absorbed into Sally (`bmad-agent-ux-designer`) and Winston (`bmad-agent-architect`) |
| `bmad-quick-dev` | `(Story ->) bmad-agent-dev` (Amelia — spec-first or direct build, interactive or `auto`) |
| `bmad-generate-project-context` / `bmad-document-project` | `bmad-project-context` (lean `AGENTS.md`) + `bmad-deep-recon` (factual codebase research) |
| `bmad-builder` | `bmad-toolsmith` (Smithy), `bmad-eval` and `bmad-optimize` |

## Migrating an existing v6 project

Run `bmad migrate method` before starting new v7 work: `migration-1.toml` moves v6 planning artifacts into an initiative container, and `migration-2.toml` nests ticket breakdowns under `tickets/`. Keep projects that rely on unmigrated external v6 modules on v6 until those modules ship v7 updates.

Review proposed epic statuses against story progress before approving. The migration checks each plan or entry against the original acceptance criteria. Broken paths in code, tests or CI keep the migration in draft until you fix them and rerun verification. Documentation and history are listed separately.
