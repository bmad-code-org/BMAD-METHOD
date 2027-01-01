---
title: "Setting Up and Driving the Ticket Tree"
when: "Ticket store setup, active_initiative, Jira/Linear sync"
tags: [ticketing-setup, sofia, active-initiative, trackers, jira, linear, github-issues, notion, trello]
related: [method/ticketing-and-epics, method/monorepo-and-polyrepo, method/working-in-an-organization]
---

# Setting Up and Driving the Ticket Tree

- **Resume.** `tickets.py context [path]` returns the named file or folder and direct parents, or the active folder if set. For new work use `context .`. No tracker or board lookup.
- **Board.** Name the folder for a one-off request. With no folder, board commands use `core.active_initiative` under `core.output_folder`. When unset they can infer the sole top-level container for that command. This leaves personal settings alone. Standalone tickets go in `{output_folder}/backlog/`.
- **Unadopted runs:** Place briefs, PRDs, UX (`DESIGN.md`, `EXPERIENCE.md`, mockups), and arch folders inside their container (`<epic>/ux-epic-<slug>/` for epics); Sofia reconciles them into `companions:`/`sources:` in one pass and flags conflicts.
- **Trackers.** The git-versioned Markdown + `tickets.toml` repo store is the default. Ask `bmad-customize` or Sofia to set up the ticket store. Start with GitHub Issues, Jira, Linear, Notion, Trello or your own connection.

Sofia and Amelia share `_bmad/custom/ticketing-store-config.toml`. Map fields and states under `[tickets]`. Under `[verbs]`, include review signals in `query` and approval requirements in `write`, preserving the commands. Sofia's `publication` setting controls timing (`at_inception` or `on_start`).

Setup checks the destination, hierarchy, transitions and both ends of a dependency with permission. Project values override workspace and starter defaults for the same store. Selecting a different store skips the workspace connection. Verify saved ticket identities before changing destinations. Select `repo` to use local status and assignment again.

## Common Sofia prompts

| Prompt | Action |
|---|---|
| `"Split this initiative into epics"` | Adopts PRD Epic Map verbatim (or cohesive capabilities) into thin `epic-*.md` stubs (`refined: false`). |
| `"Refine the <name> epic"` | Checks open discovery (John `prd-epic` if open, else fills SOT) and offers Sally (`ux-epic`) / Winston (`arch-epic`). |
| `"Plan the first epic's stories"` | Proposes independently verifiable stories. On approval, records entries and details the ones you need now. |
| `"Refine story 1.2"` / `"File a bug: ..."` | Authors/updates `story-*.md` ACs or creates a `backlog/` leaf. |
| `"What's ready?"` / `"What's next?"` | Uses board state, prerequisites and explicit blockers for readiness. For open questions, Sofia checks the tickets and later decisions. |
| `"Audit the tracker against the tree"` | Uses `tickets.py reconcile` to compare a tracker listing with published tickets without changing either side. Sofia verifies ID-only references against custom sources before publishing. Sync asks before importing, moving or resolving conflicts. |
| `"Mark story 1.2 done"` | Records acceptance in the repo result or transitions the tracker and mirrors its verified state. |

## Handoff to `bmad-agent-dev`

Ask to build a story here (`"build story 1.2"`), or run `ORCHESTRATE` (`"orchestrate this epic"`) to coordinate ready stories across fresh workers and worktrees. Amelia (`bmad-agent-dev`) reads the story or entry, its epic and the contracts that apply to this change, including external links in `context:`. She checks the saved proof in `<slug>-result.md` before marking it `built`. After integration passes, the parent copies worker proof to shared storage and verifies it before marking the result built.
