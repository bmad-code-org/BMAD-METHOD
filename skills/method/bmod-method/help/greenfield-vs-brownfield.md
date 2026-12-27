---
title: "Greenfield vs Brownfield Starting Guide"
when: "Greenfield vs brownfield startup, prototype/PRD"
tags: [greenfield, brownfield, existing-codebase, legacy, onboarding, start, prototype]
related: [method/altitudes, method/prototyping, method/preparing-a-repo-for-agents, bmad-project-context/project-context]
---

# Greenfield vs. Brownfield

BMad uses the same fractal loop for both new apps and legacy repos, but **what already exists** changes where you start and which docs are worth writing.

## Greenfield vs. brownfield at a glance

| Dimension | Greenfield (new product/app) | Brownfield (existing codebase) |
|---|---|---|
| **Source of truth for existing behavior** | Thin spine (`prd`, `ux-system`, `arch-spine`) + prototype findings. | **The live code.** Never write a heavyweight `document-project` prose overview; code is faster and never goes stale. |
| **First step** | Pick entry by altitude & certainty: direct build / throwaway prototype / `ux-system` / Mary (`brief` or `prfaq`) / John (`prd`). | Install BMad + `bmad setup` in the repo, add a lean `AGENTS.md` via `bmad-project-context`, then run a small `bmad-agent-dev` change. |
| **Architecture** | `arch-spine` settles stack, seams, auth, tenancy, and telemetry up front for multi-epic work. | Skip Winston for small pattern-following changes; use `agent-readiness` only if inconsistent/untested, or `arch-epic` when breaking existing seams. |
| **UX** | `ux-system` establishes `DESIGN.md` + `EXPERIENCE.md` early (or lead UX-first before any PRD). | Follow existing UI patterns unless altering flows; use `ux-epic` or `ux-quick` only for new screens or redesigns. |
| **Research** | `bmad-deep-recon` for external market/tech bake-offs before locking choices. | `bmad-deep-recon` on the repo/git history to produce cited factual briefs without prescribing changes. |

## Starting a greenfield project

- **Uncertain idea or high stakes:** Start with Mary (`brief` or `prfaq`), `bmad-forge-idea`, or a fast throwaway prototype (`method/prototyping`).
- **Design-led product:** Start with Sally (`trigger-map`, `ux-system`) to settle screens and `DESIGN.md` before writing a PRD or slicing epics.
- **Clear multi-capability product:** Keep related behavior and checks in one spec. If you choose a split, John can map the epics in `prd` and Sofia can track them on request.
- **One bounded capability or solo tool:** Start at a standalone `epic-*` (`prd-epic` or Sofia directly) or straight into `(Story ->) bmad-agent-dev`.
- **Once repo tooling settles:** Run `bmad-project-context` (`bmad-project-context/project-context`) to write a lean, verified `AGENTS.md` holding repo policies, trigger-gated pointers to repo-native standards, non-obvious run/test commands, and pitfalls so agents stay consistent across sessions without bloating context.

## Working in an existing (brownfield) codebase

1. **`bmad-project-context`** (recommended): creates or adopts a lean, verified `AGENTS.md` linking repo-native standards; skipping it won't break builds, but agents may repeat repo-specific mistakes.
2. **`bmad-walkthrough`** or **`bmad-deep-recon`**: learn unfamiliar code interactively (`bmad-walkthrough`) or generate cited factual research (`bmad-deep-recon` `research-*/` reports, which `bmad-agent-dev` auto-discovers via `<folder>/<folder>.md` under `{initiative_folder}` or an enclosing epic folder when inputs carry no explicit links).
3. **Winston (`agent-readiness` or `arch-epic`)**: run `agent-readiness` only when inconsistent patterns or missing tests slow builds; otherwise have Winston ratify existing conventions once a ticket exists.
4. **`bmad-agent-dev` (brownfield single-story flow):** pick one bounded change first — run `bmad-agent-dev` directly or write one standalone `backlog/story-<slug>.md` leaf (atomic EARS clauses, binding invariants, and `{project-root}`-relative `context:` paths) without creating an initiative or epic; Amelia traces live callers, checks repo guides (`TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `docs/adr/`), reproduces reported defects on `HEAD` before speccing or editing, and adds behavior tests alongside the change.

Size alone never pushes a brownfield change up a tier — escalate to Sofia (`epic-*`) or Winston only when a change introduces new cross-component boundaries, schema migrations, or auth rules.
