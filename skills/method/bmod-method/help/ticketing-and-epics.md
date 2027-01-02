---
title: "The Fractal Ticket Tree"
when: "Fractal tree (program/init/epic), tickets.toml, trace"
tags: [ticket-tree, tickets-toml, refined-stories, containers, program, initiative, epic, backlog, pre-tickets, ears, asd-ste100, trace]
related: [method/ticketing-setup, method/altitudes, method/artifact-lifetime]
---

# The Fractal Ticket Tree

For work tracked locally, Sofia (`bmad-agent-po`) uses a tree under `{output_folder}/`. Top-level containers start at `program-*`, `initiative-*`, or standalone `epic-*`, with child containers and story breakdowns nested under `tickets/`.

This example shows a fully split program. Start at the level that fits. A single spec can go directly to a builder without this structure.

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
            epic-<slug>-result.md      # optional parent result file when orchestrated
            epic-<slug>-retrospective.md
            tickets/
              tickets.toml             # 1-2 sentence [[entry]] items
              story-<slug>.md          # Refined Story (inception or pickup)
              story-<slug>-result.md   # local build result file (legacy *-plan.md still read)
  backlog/                             # standalone leaves and result files
```

A pre-`tickets/` layout (`tickets.toml` beside the container file) triggers a `tickets.py` error pointing to `bmad migrate method`.

For a readiness check, Sofia uses the board. For planning, she follows the ticket's links and decisions, checks nearby files and uses your configured connection. Point her at your index or source if you organize the work differently.

`sources:` lists the inputs Sofia used. `companions:` lists the documents the team needs to build or verify the work. A document can serve both purposes. In each story's `context:`, Sofia links just the material the builder needs, using project-relative paths inside the repo and absolute paths or stable links outside. This keeps the handoff usable across worktrees.

## Rules

- **Thin epics (`refined: false`):** Slicing creates thin epic stubs; Sofia refines each epic at Epic Inception and slices stories only for an agreed split (epics lacking `refined` count as refined).
- **Entries vs. Refined Stories vs. Result Files:** `tickets.toml` entries stay 1–2 outcome sentences (`verify`, `covers`, `okrs`, `invariants`, `context`). Sofia writes `story-<slug>.md` (atomic EARS requirements, binding `INV-N`, and verification; legacy `R<n>` / Given/When/Then trees stay valid) for immediate or parallel work and leaves later entries at `refine = true` for pickup. `story-<slug>-result.md` (and legacy `*-plan.md`) stays local (`built` → human/orchestrator `done`).
- **Brownfield single-story flow:** A standalone bounded change goes straight to `bmad-agent-dev` or a single `backlog/story-<slug>.md` leaf (omitting `parent`) without an initiative or epic.
- **Requirement IDs** can introduce text with a space or a period and a space, as in `REQ-01 Save the order` or `E01-REQ-01. Save the order`.
- **Traceability** — `tickets.py trace [dir]` checks ID coverage, local context paths and citations. It flags unlinked plans in each folder and empty completed results (`empty_result`). Plans without `ticket` are ignored. Sofia checks custom requirements and external links against the source. Verify actual test outcomes before accepting work.
- **Moving tickets** — `tickets.py move` looks up a short destination name in the source project unless you set `--project-root`. Use an explicit path for another project. A move outside the source initiative is refused before writes if the entry or its leaf file has any prerequisite. Same-initiative moves and moves without such prerequisites remain supported.

## Concurrent ticket commands

Ticket commands serialize reads and writes to the same physical store, including shared worktrees, and publish complete files atomically. A busy store times out after 30 seconds; retry after its active command finishes. This covers cooperating CLI processes under one OS account on one machine, not direct editor writes or atomic work assignment. Keep one active writer per result file and one dispatcher per shared store.

Multi-file moves and mirrors can remain incomplete after process interruption. Stop writers, preserve a copy, reconcile from backups or version control, then check `status`, `find` and `trace` before resuming.

Use regular ticket files or a link to the whole store. Edits require write access to the file and its directory. On POSIX the CLI refuses replacements that cannot retain the owner and group.
