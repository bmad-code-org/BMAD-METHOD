---
title: "The Fractal Ticket Tree"
when: "Fractal tree (program/init/epic), tickets.toml, trace, spec_lint"
tags: [ticket-tree, tickets-toml, refined-stories, containers, program, initiative, epic, backlog, pre-tickets, ears, asd-ste100, spec-lint, trace]
related: [method/ticketing-setup, method/altitudes, method/artifact-lifetime]
---

# The Fractal Ticket Tree

Sofia (`bmad-agent-po`) tracks work in one fractal tree under `{output_folder}/`. Top-level containers start at `program-*`, `initiative-*`, or standalone `epic-*`, with child containers and story breakdowns nested under `tickets/`.

```text
{output_folder}/
  program-<slug>/                      # optional Altitude 0
    program-<slug>.md
    prd-program-<slug>/, arch-enterprise-<slug>/
    tickets/
      tickets.toml                     # [[initiative]] entries (INIT-01..)
      initiative-<slug>/               # Altitude 1 (or top-level)
        initiative-<slug>.md
        prd-<slug>/, ux-system-<slug>/, arch-spine-<slug>/
        tickets/
          tickets.toml                 # [[epic]] entries (E01..)
          epic-<slug>/                 # Altitude 2 (or top-level)
            epic-<slug>.md
            prd-epic-<slug>/, ux-epic-<slug>/, arch-epic-<slug>/
            epic-<slug>-retrospective.md
            tickets/
              tickets.toml             # 1-2 sentence [[entry]] items
              story-<slug>.md          # Refined Story (inception or pickup)
              story-<slug>-plan.md     # local build plan
  backlog/                             # standalone leaves and plans
```

A pre-`tickets/` layout (`tickets.toml` beside the container file) triggers a `tickets.py` error pointing to `bmad migrate method`.

## Rules

- **Thin epics (`refined: false`):** Slicing creates thin epic stubs; Sofia refines each epic at Epic Inception before slicing stories (epics lacking `refined` count as refined).
- **Entries vs. Refined Stories vs. Plans:** `tickets.toml` entries stay 1–2 outcome sentences (`verify`, `covers`, `okrs`, `invariants`, `context`). Sofia writes `story-<slug>.md` (flat atomic EARS `E0X-REQ-xx` / `REQ-NN` clauses, binding `INV-N`, and compact verification; legacy `R<n>` / Given/When/Then trees remain supported) at inception by default, or leaves `refine = true` for pickup when asked. `story-<slug>-plan.md` stays local (`built` → human/orchestrator `done`).
- **Brownfield single-story flow:** A standalone bounded change goes straight to `bmad-build` or a single `backlog/story-<slug>.md` leaf (omitting `parent`) without an initiative or epic.
- **Traceability and advisory linting:** `tickets.py trace [dir]` checks requirement coverage, `OKR-N` closed-loop mappings, `INV-N` claims, `context:` paths, and plan links deterministically. `spec_lint.py` nudges open technical specs on EARS and pragmatic ASD-STE100 clarity (exit `0` warnings by default; `--fail-on-findings` for CI) while skipping `done`/`dropped` tickets.
