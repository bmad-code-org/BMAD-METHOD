---
title: The Ticket Tree
description: "Reference for Sofia's ticket tree: folder layout, altitudes, ticket and Refined Story files, tickets.toml entries, status rules, container metadata, and tickets.py commands."
sidebar:
  order: 2
---

These are the exact rules for the ticket tree maintained by Sofia, the Product Owner (`bmad-agent-po`). For step-by-step usage, see [Write and Slice the Initiative](../plan/write-and-slice-the-initiative.md), [Plan an Epic's Stories](../plan/plan-an-epics-stories.md), and [Build and Verify](../build/build-and-verify.md).

## Layout and Altitudes

The ticket tree lives at `{output_folder}/{active_initiative}` (`_bmad-output` by default). Work starts at the lowest altitude (planning level) that holds it and moves up only when scope requires it:

| Altitude | Folder | Scope |
| --- | --- | --- |
| Altitude 0 | `program-<slug>/` | A portfolio container grouping multiple bounded initiatives under shared outcomes. |
| Altitude 1 | `initiative-<slug>/` | A product effort that can group related epics. |
| Altitude 2 | `epic-<slug>/` | A cohesive deliverable. One epic can hold several capabilities in one spec or include stories, spikes, or bugs. It can stand alone at the top level. |

Each container stores its own spec file (`<type>-<slug>.md`), `.memlog.md`, companion run folders (such as `prd-*`, `ux-*`, or `arch-*`), and its retrospective at the top of its folder, while its breakdown lives inside a `tickets/` subfolder:

```text
_bmad-output/
  program-<slug>/                     # optional Altitude 0
    program-<slug>.md
    prd-program-<slug>/  arch-enterprise-<slug>/
    tickets/
      tickets.toml                    # [[initiative]] entries, in build order
      initiative-<slug>/              # Altitude 1 (nested or top-level)
        initiative-<slug>.md
        prd-<slug>/  ux-system-<slug>/  arch-spine-<slug>/
        tickets/
          tickets.toml                # [[epic]] entries, in build order
          epic-<slug>/                # Altitude 2 (nested or top-level)
            epic-<slug>.md
            epic-<slug>-result.md     # optional parent result file when orchestrated
            epic-<slug>-retrospective.md
            tickets/
              tickets.toml            # [[entry]] items, in build order
              story-<slug>.md         # Refined Story (leaf file; written for selected work)
              story-<slug>-result.md  # local result file written by bmad-agent-dev (legacy *-plan.md still read)
  backlog/                            # standalone tickets with no epic, and their result files
```

**Leaf files** are individual story, bug, or spike markdown files (`story-<slug>.md`, `bug-<slug>.md`, `spike-<slug>.md`) stored inside an epic's `tickets/` folder (or inside `backlog/` when unattached to an epic). An unsupported `type` on a leaf-named file stops the folder load with an error naming the file and the allowed values. A file with a `ticket:` field is a plan when its `type` is not a leaf type; a file with `ticket:` and a leaf `type` loads as a leaf. A leaf-named file with no `type` is still skipped — unless it carries `ticket:`, which makes it a plan. A leaf-named file whose frontmatter is empty or unclosed is refused instead of skipped. A **Refined Story** is a leaf file containing flat atomic EARS requirements, verification checks, boundaries, and verified references (legacy Given/When/Then criteria remain supported via a custom `ticket_template` override), marked `refined: true` once approved by the user.

### Program Container Rules

A `program-<slug>/` (`type: program`) nests child `initiative-*` folders under `tickets/` (listed via `[[initiative]]` in `tickets.toml` or discovered as unlisted `tickets/initiative-*` folders). Programs reject `[[epic]]` and `[[entry]]` in their `tickets.toml`. Legacy parent initiatives (`type: initiative` with `[[initiative]]`) check `tickets/initiative-*` first and retain read compatibility for sibling `../initiative-*` folders.

On a program or parent initiative container:

- `tickets.py find`, `pull`, `mark`, `mirror`, `note`, `add`, and `move` exit with an error stating that the container holds initiatives. Pass the absolute path to the child board you want, such as the folder ending in `program-shop/tickets/initiative-checkout`. Your default stays the same unless you ask to switch.
- `tickets.py next` reports `initiatives`, `order_conflict`, and `ready`.
- `tickets.py status` reports `initiatives[]` and recursively rolls up open child initiatives into aggregate `counts`, `unrefined_epics` (`<child>/<epic>`), and `ready_entries` (`<child>/<ref>`) (`done` and `dropped` children contribute only to `counts`, and `waiting_on`-blocked children are omitted from `ready_entries`).
- `tickets.py trace` rolls up child initiative traces and verifies parent declared IDs and governing invariants across children.

`tickets.py` refuses older layouts where `tickets.toml` or child containers sit beside `<folder>.md` instead of inside `tickets/`; run `bmad migrate method` to upgrade.

## Ticket Files

Each container file (`program-*.md`, `initiative-*.md`, `epic-*.md`) is the specification at its altitude:

| Section | Holds | Written by |
| --- | --- | --- |
| Description, Outcome, OKRs | What the work is, what changes, and measurable key results (`OKR-N`) | Sofia |
| Capabilities / Requirements | `CAP-N` capabilities on initiatives or atomic EARS requirements (`E0X-REQ-xx`, `REQ-NN`, or legacy `R<n>`) citing their source and `(OKR-N)` measurements | Sofia only |
| Invariants / Constraints | Non-negotiable pass/fail rules (`INV-N`, `RULE-N`, or legacy `C<n>`) that all child work must obey | Sofia only |
| Done when | Three to six observable completion checks evaluated at closure and retrospective | Sofia |
| Boundaries | Explicit non-goals and adjacent units the work only touches | Sofia |
| References | Companion documents downstream skills read beside the ticket (such as UX docs and `arch-spine` / `arch-epic`) | Sofia |
| Notes | `Assumption:`, `Open question:`, dated `Decision:`, and `Dropped:` lines | Sofia |

The container's frontmatter lists the inputs Sofia used in `sources:`. It lists the documents the team needs to build or verify the work in `companions:`. An approved customer flow that serves both purposes belongs in both lists, whatever its format. Both resolve from the project root. External files can use absolute paths or URLs. In other planning documents, companions resolve beside the document unless prefixed with `{project-root}/`.

Sofia puts the material a builder needs for one story in its `context:` and cites the relevant sections in References. For example, a checkout story could link to a design in the repo and a signed price schedule in a shared folder. Use a project-relative path for the design. Give the schedule an absolute path or a stable link because `../` can point somewhere else in another worktree.

An unrefined epic carries `refined: false` until Sofia refines its requirements. An epic without a `refined` key counts as refined.

A **Refined Story** file (`tickets/story-<slug>.md`) uses `story-template.md` by default: Description, flat atomic EARS `Requirements`, `Invariants & Boundaries`, `Verification` I/O matrix, References, Notes, `okrs`/`invariants`/`context` frontmatter, and `refined: true` once approved (or `refined: false` while unapproved). By default, `bmad-agent-po` uses `initiative_ticket_template`, `epic_ticket_template`, and `story_ticket_template`; setting a non-empty `ticket_template` in `_bmad/custom/bmad-agent-po.toml` overrides all altitudes (`program`, `initiative`, `epic`, `story`) to that single legacy Given/When/Then template. A bug leaf file adds Reproduction, Cause Hypothesis, and EARS Acceptance Criteria (`severity`: `P0` to `P3`). A spike leaf file adds Approach and `Verify:` acceptance criteria and defaults to `hitl: true`.

Under `## Requirements`, start each requirement with its ID. The ticket reader recognizes `REQ-01` and `E01-REQ-01` followed by a space, a period and a space, a colon (`:` or `：`), a dash or a parenthetical label.

Write EARS requirements and invariants in the document language, including conditions and obligations. Keep IDs and headings such as `## Requirements` and `## Invariants` literal so the scripts can read them.

:::note[Example: Refined Epic]
```markdown wrap
---
type: epic
title: "Door check-in: people check in at the door"
parent: initiative-check-in
covers: [CAP-01]
okrs: [OKR-1]
risk: medium
---

# Door check-in: people check in at the door

## Invariants

- INV-1 — Tablet pairing: The kiosk service shall bind each tablet to one room before check-in.

## Requirements

- E01-REQ-01 (OKR-1) — Door check-in: WHEN a visitor taps check-in, the kiosk service shall record attendance for the room's active booking.
- E01-REQ-02 — Daily schedule: WHILE a tablet stays paired, the kiosk display shall list today's room bookings.

## Done when

- Every room's tablet is paired and shows its bookings.
- A person can check in at every paired tablet.
- Each check-in is recorded against its booking.

## Boundaries

- Freeing rooms belongs to epic-free-no-show-rooms.
```
:::

## Entries (`tickets.toml`)

Each `[[entry]]` table in an epic's `tickets/tickets.toml` represents one story, spike, or bug in build order:

| Key | Meaning |
| --- | --- |
| `id` | Permanent integer id in that folder (`move` assigns the target folder's next id). Referenced externally as `<epic id>.<entry id>`, such as `2.1` |
| `type` | `story`, `spike`, or `bug` |
| `title`, `description` | Short title and 1 to 2 outcome sentences (full criteria live in the Refined Story file) |
| `verify` | How completion is verified |
| `covers` | Verbatim epic requirement/capability IDs (`E0X-REQ-xx`, `REQ-NN`, `CAP-N`, or legacy `E0X-FR-xx` / `R<n>`) delivered by this entry |
| `after` | Real prerequisites: a sibling id, `"<epic id>.<entry id>"` in another epic, or `"epic-<slug>"` for a whole epic |
| `hitl` | `true` when a human performs part of the work |
| `risk` | `low`, `medium`, or `high` business impact if the change is wrong |
| `unknown` | An unresolved question that blocks the entry until answered and removed |
| `refine` | Set `true` to require refinement before pickup. Omit for a deliberate build from a bare entry |
| `plan_checkpoint` | Honored natively by `bmad-agent-dev` in `auto` mode (halts at `ready-for-dev` on unrefined tickets with `refined: false` that have no existing `ready-for-dev` result file yet; resumes directly on the next run) and by orchestrators (ignored by legacy `bmad-build-auto`) |
| `done_checkpoint` | Honored by `bmad-agent-dev` (flags for human sign-off at `built`) and by orchestrators (ignored by legacy `bmad-build-auto`) |

Optional keys include `okrs`, `invariants`, `context` (project-relative paths, absolute paths to external files or links to governing material), `estimate`, `references`, and `notes`. Sofia details immediate and parallel work by default, or all stories on request. She records approval in the story file (`refined: true`). Later entries keep `refine = true` for pickup. Check `tickets.py next` for readiness. Unmet prerequisites keep an entry blocked even if its detail is deferred.

Once a leaf file exists, it is the source of truth for builds, and Sofia keeps the entry's `id`, `type`, `title`, `covers`, `after`, and `hitl` aligned with it (`tickets.py status` flags `drift` when `after` or `hitl` diverge). A build may append a one-line handoff note to a later unstarted entry in the same epic with `tickets.py note` (repo store only).

## Epic and Initiative Tables

An initiative's `tickets/tickets.toml` holds `[[epic]]` tables in build order (or `[[entry]]` tables if the initiative has no epics). A program's `tickets/tickets.toml` holds `[[initiative]]` tables. A single `tickets.toml` never mixes table kinds.

| Key | Meaning |
| --- | --- |
| `id` | Permanent integer id counter; never reused |
| `slug` | Child folder name inside `tickets/` |
| `title` | Display title of the epic or initiative |
| `description` | Observable outcome when finished |
| `covers` | Verbatim parent capability/requirement IDs (`CAP-N`, `INIT-NN`, or legacy `R<n>`) delivered by this child |
| `after` | Dependencies as `[{ epic = 1, needs = "..." }]` (or `initiative = 1` inside a program). Child entries pin specific prerequisites with their own `after`, or the epic file's `after` gates all stories until that epic is done |

`next_id` at the top of `tickets.toml` tracks the next unused integer id (maintained by `tickets.py add` and `tickets.py move`).

```toml
[[epic]]
id = 2
slug = "epic-free-no-show-rooms"
title = "Free no-show rooms"
description = "A booked room nobody checks in to is freed, and anyone can book it."
covers = ["CAP-02"]
after = [{ epic = 1, needs = "check-ins recorded by the door tablet" }]
```

### Dependency Validation Flags

`tickets.py status` reports three dependency integrity flags so broken cross-epic ordering is caught before implementation:

| Flag | Meaning |
| --- | --- |
| `unpinned_after` | A container declares `after = [{ epic = N, needs = "..." }]` in its parent `tickets.toml`, but no story entry (nor the epic file itself) pins an `after` dependency on that upstream epic. |
| `undeclared_after` | A story entry declares an `after` dependency on another epic that its own epic did not declare in the parent `tickets.toml`. |
| `order_conflict` | An entry or container depends (`after`) on an item that appears later in `tickets.toml` build order, or forms a cycle. |

## Status and Result Files

On the repository store, a ticket's live `status` lives in its local result file (`<type>-<slug>-result.md` beside `tickets.toml`, or `<type>-<slug>-<id>-result.md` when another ticket's file, result file, or legacy plan already holds the name; orchestrated epics also write a parent `epic-<slug>-result.md` beside `epic-<slug>.md` outside `tickets/`). Existing legacy `<type>-<slug>-plan.md` files remain read and joined seamlessly. Result files and plans always remain local and are never published to external trackers.

| Status | Written by | Board state |
| --- | --- | --- |
| No result/plan and no leaf file (bare entry) | Nobody yet | `planned` |
| Leaf file with no result/plan yet; then `draft`, `ready-for-dev` | Sofia creates the leaf. Amelia saves a draft and checks its coverage before marking it ready. | `backlog` |
| `in-progress` | Build (`tickets.py mark <ref> in-progress --baseline <sha>`) | `in-progress` |
| `blocked` | `bmad-agent-dev` when it halts on an unresolved blocker or check failure, with `blocked_reason` | `in-progress` |
| `in-review`, `built` | `bmad-agent-dev` writes `built` as its final status (`in-review` is written by legacy `bmad-build` / `bmad-build-auto`) | `review` |
| `done` | Sofia when you tell her (any store), or an orchestrator through the configured store | `done` |
| `dropped` | Sofia on user confirmation, with a `Dropped:` note | `dropped` |

Key frontmatter fields on `<type>-<slug>-result.md` (and legacy `*-plan.md`):

| Key | Holds |
| --- | --- |
| `title` | Concise work item title |
| `ticket` | The entry's exact id, or the file stem for a standalone `backlog/` ticket |
| `source` | Input spec/intent path or URL when unticketed (omitted for ticketed runs) |
| `status` | One of the statuses above |
| `baseline_revision` | Commit SHA recorded before implementation begins (used by code review and retrospective) |
| `interactive`, `review`, `review_model` | Whether the run was interactive (`true`/`false`), executed review level (`none`, `low`, `medium`, `high`, or custom), and optional reviewer target when used (`bmad-agent-dev`; legacy result files may carry `mode`) |
| `assignee`, `blocked_at`, `blocked_reason` | Block details and repository-store assignment. Tracker assignment stays in the leaf file. |

On completed builds, `bmad-agent-dev` writes `## Verification & AC Proof` and (unless `review=none`) `## Review` into `<type>-<slug>-result.md` (and parent `epic-<slug>-result.md` when orchestrated; `ready-for-dev` checkpoints record specification sections instead), while standalone `bmad-code-review` appends dated findings under `## Code Review` and never alters `status`.

Build different tickets in parallel with one active owner per ticket. In an orchestrated build, the parent records the shared result and tracker updates. Stop the previous build before handing the same ticket to a new owner.

On tracker stores, `tickets.py mark --receipt-only` records the build under the local entry ID or file stem. It sends nothing to the tracker. Amelia updates the published issue through the configured connection, verifies the change and runs `tickets.py mirror`. A `built` result remains local after acceptance.

On a tracker, mirrored status and assignment take precedence over an older result. A replacement build in progress holds dependents even if the tracker still shows review. A local blocker also holds epic gates. `next` shows the reason even when the tracker says `done`. Switching to `repo` restores local status and assignment without erasing the binding.

For a local build, `mark --receipt-only <folder> <ref> built` records completion. After checking that the tracker confirms review of the current work, send `tracker_status: review` to `mirror`. The CLI copies the result’s `build_id` to `reviewed_build` on the local ticket. A replacement build waits for a fresh confirmation. Neither field needs a tracker mapping.

`mirror` reads the folder and, when a backlog is given, the backlog too. A leaf with an invalid type is named in `backlog_error` without stopping the rest of the backlog from matching, while every dependency resolves: an `after` naming the invalid leaf's id resolves only when the breakdown holds that id, and fails otherwise. A backlog that cannot be read at all still leaves the folder updated and is named in `backlog_error` too. `unmatched` lists input items that matched nothing in the folder, the backlog, or a container — including one that named an entry whose leaf is invalid.

If active work and review share a column, use the team's evidence to tell them apart. Mirror resumed work as `in-progress`. If the distinction is unclear, hold dependent work until you can verify it.

## What Is Ready

Ask Sofia “what’s next?” or run `tickets.py next`. On a tracker, `--synced` tells the command to trust local data. Refresh the tickets and prerequisites first. If any are inaccessible, hold the affected work even if it appears ready.

| List | Included when |
| --- | --- |
| **Blocked** | The build is blocked, a prerequisite is unmet or dropped, or an `unknown` remains after refinement |
| **In progress** | The board state is `in-progress` or `review` |
| **Ready to refine** | A bug, an unattached ticket, or an entry with `refine = true` that lacks an approved Refined Story file (`tickets/story-<slug>.md` missing or carrying `refined: false`) |
| **Ready to start** | Any other open ticket whose prerequisites and refinement requirements are met |

A ticket prerequisite is met at `review` or `done`. On the repo store, `built` counts as review. A tracker needs a confirmed board state. A local blocker holds dependent work even when the last update said `review`. An epic prerequisite always waits for `done`.

## Container Status Metadata

`tickets.py status` reports board state for each container and `backlog/`. It checks that `sources:` and `companions:` are lists of strings without opening the linked documents.

| Field | Meaning |
| --- | --- |
| `container_type` | `"program"`, `"initiative"`, `"epic"`, or `null` (`backlog/`) |
| `unrefined_epics` | Open epic slugs with `refined: false` (`<child>/<epic>` on program rollups) |
| `ready_entries` | Ready-to-start entry refs (`<child>/<ref>` on program rollups, or file names under `backlog/`) |

Ask Sofia to check the tickets for the scope and remaining decisions. She reads the team's own wording and considers later answers. A ticket's `unknown` field or its `Unknown:` line after pull still blocks pickup until resolved.

For document links, read `sources:` and `companions:` from the container ticket. Ask Sofia to check the planning material to find related work that the ticket doesn't mention. She follows relevant links, checks nearby files and uses your configured tracker connection when needed. She flags conflicts, drafts and sources she couldn't verify.

## `tickets.py` Subcommands

`tickets.py` is installed at `_bmad/method/scripts/tickets.py` and prints one JSON object per call. Sofia and the build skills invoke it automatically. When called without a folder argument, `next`, `status`, `trace`, `find`, `body`, `mark`, `reconcile`, `mirror`, and `note` resolve `core.active_initiative` — or fall back to the sole top-level container under `{output_folder}` when unset, reporting `"active_initiative_source": "only-container"` (`next`, `status`, and `trace` also report `backlog/`). With no folder argument, a backlog containing an invalid-type leaf no longer blocks `find`, `body`, `mark`, and `note` from resolving a valid backlog ticket. Recovery needs that separate backlog fallback: an explicit folder is still loaded strictly, and so is the backlog when it is the active initiative.

For a focused lookup, use `context`. It locates one target and its direct parents, the working agreement and saved Journeys. It leaves the active selection unchanged and skips the tracker.

```bash
uv run _bmad/method/scripts/tickets.py --project-root . context
uv run _bmad/method/scripts/tickets.py --project-root . context backlog/bug-total.md
```

Without a path, `context` uses the selected folder or reports `unselected` even when the store contains just one board. Pass `.` for the output root. Missing or invalid selections return `stale`. Check `problems` before relying on a reference. A result file alone does not prove completion.

:::note[Upgrading scripts from 7.3]
If your linked worktree relied on the main checkout's personal selection, [select the folder locally](./configuration.md#active-work) or pass a folder to the command.

`tickets.py status` no longer returns `has_spec`, `unadopted_runs`, `companions` or `open_questions_count`. Read declared `companions:` from the ticket and ask Sofia to check planning documents and open decisions. If your scripts called Sofia's private `scripts/read_store.py`, use [`_bmad/method/scripts/read_store.py`](./map-your-tracker.md#change-the-mapping).
:::

| Subcommand | Purpose |
| --- | --- |
| `context [path]` | Returns the selected or named work, direct records, guidance locations and problems. The request path is relative to the output folder. For an epic or a named `spec-*.md`, the lookup includes the adjacent result path when present. Check that evidence before relying on it. |
| `next [dir] [--synced]` | Lists tickets grouped into `ready_to_refine`, `ready_to_start`, `in_progress`, and `blocked` (or `initiatives` on a program) |
| `status [dir]` | Resolves every ticket, container metadata field, drift warning, and dependency flag (`unpinned_after`, `undeclared_after`, `order_conflict`) |
| `trace [dir]` | Checks declared IDs, invariant and OKR mappings, local context files and citations in plans or results. Result bodies must cite the story’s `covers`, `invariants` and `okrs` IDs. |
| `find [dir] <ref>` | Resolves the ticket, store, prerequisites, local files and result path (`plan`). Check `problems` for unlinked results. |
| `body [dir] <ref>` | Previews the title and Markdown body for a tracker. Verify any `unchecked_covers` against the parent before publishing. |
| `pull <dir> <id>` | Writes an entry's leaf file (`tickets/<type>-<slug>.md`) in the given folder |
| `mark [dir] <ref> <status> [--receipt-only] [--assignee <who>] [--baseline <sha>] [--blocked <reason>]` | Records local progress in the result or legacy plan. Tracker stores require `--receipt-only` and reserve assignment, `done` and `dropped` for the tracker. |
| `reconcile [dir] [--tracker FILE]` | Compares published tickets with a [tracker listing](./map-your-tracker.md#audit-a-tracker) from a file or standard input. Leaves both sides unchanged. |
| `mirror [dir]` | Saves verified tracker IDs, links, board states, assignees and prerequisites to leaf files on tracker stores. |
| `note [dir] <ref> <text>` | Appends a one-line handoff note to an unstarted ticket's entry `notes` or leaf `## Notes` (repo store only; refuses tickets with a plan or status) |
| `add <dir>` | Appends a new entry to a folder's `tickets/tickets.toml` using `next_id` |
| `move <from> <ref> <to>` | Moves the entry, leaf and plan under the destination’s `next_id` and rewrites references in `after`. A short destination name uses the source project or `--project-root`. Use an explicit path for another project. |

A clean trace confirms that the recognized links and citations line up. Before closing a container, Sofia checks its requirements and capabilities against the implementation and test outcomes. A result can cite an ID even when its test failed.

A `draft` or `ready-for-dev` plan with a body must carry the story’s `context`, even when it occupies the eventual result path. A `built` or `done` result with an empty or comment-only body fails the check, including at a legacy `-plan.md` path. Look for `empty_result` in `plan_coverage`. An unlinked result or invalid plan status appears in its folder’s `problems` and prevents a clean trace, including when the result sits directly under an initiative. Starting or blocking work can leave a status stub.

If `trace` finds no declarations in a container that needs them, it flags `unchecked_spec`. Check the team's actual requirements against the children, including promises with no story. The command checks local paths and lists external links under `unchecked_context` for you or your configured tools to verify. Either condition prevents a clean trace.

Run from the project to use its connection for a shared `output_folder` inside a surrounding workspace. An explicit ticket path inside another project uses that project’s connection. Pass `--project-root <project>` before the subcommand to choose the project directly.

Commands that rewrite a file keep its line endings (CRLF when most of its lines use CRLF) and its UTF-8 byte-order mark; files they create use LF on every platform.

Ticket commands serialize reads and writes against the resolved physical store, including linked worktrees sharing that store. Cross-store moves lock both stores in a fixed order. Locks wait up to 30 seconds, then fail with a retry message. Input is read before locking. All cooperating processes must run the updated script under the same OS account on the same machine.

On macOS and Linux, the CLI locks the store directory itself. On Windows it uses a named mutex keyed to the physical store, shared across sessions. The OS releases locks when a process exits. No lock file is added to Git.

Writes require permission to edit the file and create a temporary sibling. Each replacement preserves the file's mode, line endings and BOM, and on POSIX its owner and group. If ownership cannot be preserved, publication fails. Use regular ticket files or a link to the whole store. The CLI refuses to replace individual symlinks.

Creating a file without overwriting an occupied name requires a filesystem that supports hard links. Filesystem ACLs and hardlink relationships are not preserved by replacement. Keep container directories inside the physical store. Cross-store subtree links, network filesystems, and cross-user or cross-machine concurrent writers are outside this guarantee.

A multi-file move or mirror is consistent for cooperating CLI readers during normal operation, but is not a crash-atomic transaction. After an interrupted command or incomplete rollback, stop writers, copy the affected store, restore or reconcile affected files from version control or backups, and check `status`, `find` and `trace` before resuming. Validation cannot recover missing text. Keep backups of uncommitted tickets.

Direct editor writes do not acquire these locks. Give each result file one active writer, and coordinate parent/worker handoffs before editing it. A `next` followed by `mark` is not an atomic assignment: one dispatcher must own assignment within a shared store.

Exit codes: `0` on success, `2` when the configured store forbids the operation (such as `mark` without `--receipt-only` on a tracker store), and `1` on any other error (such as a malformed tree, program-level build command, or missing active initiative).
