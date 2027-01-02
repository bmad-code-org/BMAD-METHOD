# Board

Read the ticket before changing it. For published work, match the saved `remote` or equivalent identity to the destination and queried item before updating either side. Pause mismatches for the user. Commit changed files on the current branch when `output_folder` is in a git repo. Never push.

`tickets.py --help` on a command gives its arguments and output keys.

{{ workflow.board_before }}

## Reading the tree

- `find`'s `<ref>` is `<epic id>.<entry id>`, an entry id with its epic folder, a tracker id, a file name, or an unbroken title phrase; for looser words, pick from `status`, asking when several fit. Its `story_file` is null until pulled; `plan` is the result/plan path (`<type>-<slug>-result.md`, or legacy `*-plan.md`), existing or not.
- `tickets.py next [<folder>]` groups open tickets by next step; `tickets.py status [<folder>]` lists every ticket.
- For one board, including `backlog` alone, pass its verified absolute folder path. Without a folder, `next` and `status` require an active folder or a sole top-level container and include `backlog`. On a program or parent initiative they list its child initiatives under `initiatives`.
- Before `next --synced`, refresh the relevant tickets and prerequisites per Tracker sync. Hold work with unverified status or dependencies. Offer independent work whose data is complete.

Act with the user on any non-empty key:

- `unpinned_after`: add the epic's `after` prerequisite to the entry that needs it.
- `undeclared_after`: add the awaited epic, with its `needs`, to its epic's `after` in the breakdown, or drop the prerequisite.
- `order_conflict`: reorder or merge the epics, or record why in a `Decision:` line.
- `drift`: make the leaf file's and the entry's `after` or `hitl` equal.
- `problems`: confirm the intended owner of an orphan result before correcting its `ticket` to the local entry ID or file stem. Repair unknown local statuses in the result. Correct the `type` of a skipped ticket file.
- `waiting_on` on a `blocked` row: say what the ticket waits on.
- `unknown` on a `blocked` row: settle it, remove it, and add a dated `Decision:` line to the file's Notes, or its epic's when it has no file.

## Publish

On the repo store, approval commits (Conventions in `workflow.md`) and `publication` does not apply. On a tracker, publication is `{{ workflow.publication }}`: `at_inception` offers to publish the agreed set after validation; `on_start` publishes each ticket when it starts. An explicit user request overrides it.

Publish to a tracker through `write`:

- Write the leaf first (`tickets.py pull` if needed). Preview the `title` and `body` with `tickets.py body [<folder>] <ref>` or `tickets.py body <file>` for a container. Publish only those two fields as the content.
- The preview quotes recognized parent requirements and uses IDs alone for `unchecked_covers`. Verify those IDs against the parent or configured source before publishing. Keep the team's format and hold any ticket whose claims you cannot verify.
- Create parents and prerequisites first, adding local prerequisites to the scope. An `after` naming a sibling's id or `<epic id>.<entry id>` is that entry's remote item; `epic-<slug>` is the epic's.
- A type mapped to `""` is never sent; its children attach to the nearest published ancestor. Say so once.
- Offer `setup` at first publish, or when the tracker lacks something the maps or `fields` name.
- Save each returned ID and URL immediately (mirror leaves, edit containers). Before retrying an interrupted create, check for an existing item. Query back the full title, body, parent and prerequisites before reporting success.

An unrefined ticket may be published with `refined: false`; refinement updates the same file and remote item.

## Start

Offer the first `ready_to_start` row of `next` in build order, or every unassigned one when work can run in parallel. `find` it with the row's `ref`, refine a `ready_to_refine` one first per `ticket.md`, and confirm it is unassigned; the builder reads the ticket.

With the user's approval, start it: on a tracker, publish it if needed, `write` it to `[tickets.status].in-progress` and mirror; on the repo store, write nothing. Offer to continue here with `bmad-agent-dev`.

`bmad-agent-dev` in `auto` mode (and external orchestrators) honor `plan_checkpoint` and `done_checkpoint`; interactive `bmad-agent-dev` also flags `done_checkpoint = true` at `built` for sign-off.

## Status

The local result or legacy plan records build progress. On a tracker, mirrored `tracker_status` drives board state. A ticket can be done with a `built` result.

`bmad-agent-dev` writes `draft`, `ready-for-dev`, `in-progress`, `built`, and `blocked`. Legacy builds may also write `in-review`. An orchestrator may accept work as `done`. Sofia sets `done`, `dropped`, or an assignee only when the user says so (a ticket done or dropped, or a person working it by hand).

- **Repo store.** `tickets.py mark [<folder>] <ref> <status> [--assignee <who>] [--blocked <reason>]`, then commit. `mark` writes only the plan; the checks here are yours.
- **Tracker.** Use `write` for the requested board state via `[tickets.status]` or assignment, then query and mirror. Keep build results local.
- **Waiting on a person or an answer** on the repo store: `mark` with the current status (`draft` when none) and `--blocked <reason>`; a `mark` without it clears the block.
- **A container's** `status` is Sofia's to edit in its file: absent until its first ticket starts, then `in-progress`, then `done` or `dropped` on the user's confirmation; a published one transitions through `write`.

## Close, drop, move

- {{ workflow.board_closure }}
- Drop only after a `Dropped:` line in the ticket's Notes, or its epic's when it has no file, says why; then set `dropped` per Status, or on a tracker an unpublished entry takes `tracker_status: dropped` through `mirror`. Never delete an entry from an approved `tickets.toml`. With the user, remove or repoint the dropped ticket in each dependent's `after` (`status` lists them under `blocks`). Cancelling a container cancels its descendants once the user confirms.
- Move an entry with `tickets.py move`; it renumbers the entry, moves its file and plan, rewrites every `after` naming it, and reports what it rewrote. A move outside the source initiative is refused before writes if the entry or its leaf file has any prerequisite. It lands last in the destination's `tickets.toml`; put it in build order by hand. Move its `covers` ids between the two epics with the user if the requirement moves. An epic moves as its whole folder with its `[[epic]]` table. Then run `tickets.py status` on the initiative and clear what it reports.
- A done standalone ticket stays in `backlog/` beside its result/plan file.

## Tracker sync

For an audit or folder sync, `query` the agreed scope, including published containers, closed items and all pages. Check absent IDs directly. Compare each initiative, epic or backlog with its own listing via `tickets.py reconcile <folder>` (see `--help`).

Supply `reconcile` with `tracker_status` from `query` alone. Omit it when the tracker signal is ambiguous. Never substitute the local `state` or build status. If the tracker and saved mirror both say `review` while a rebuild is underway, the status matches and dependents still wait.

For a program or parent initiative, compare the published parent directly, then reconcile its children separately. Verify `unchecked_covers` as in Publish. Distinguish differences from inaccessible or unchecked fields.

- **Audit.** Report differences and unknowns without changing either side.
- **Readiness.** Check separately that review applies to the current build using the team's evidence, such as a linked revision or activity. Hold dependents on resumed or uncertain work.

For sync:

- Show title, body, parent and prerequisite differences. Ignore only verified formatting changes. Group decisions and ask before resolving conflicts, moving tickets or importing unmatched items. Settle identity before proposing dependent changes. Leave unresolved items untouched, including in headless runs.
- On approval, move per Close, drop, move. To adopt, use `tickets.py add <parent folder>` with type, title, a short description and prerequisites, then mirror its new `ref` and put the full body in the pulled file. Adopt prerequisites first.
- Requery after writes or interruptions. Pipe verified changes to `tickets.py mirror [<folder>]` as a JSON array keyed by `ref` or `tracker_id`. Send changed fields (`tracker_id`, `remote`, `tracker_status`, `assignee`, `after` as tracker IDs).
- Mirror resumed work as `in-progress` and a confirmed current handoff as `review`, even when the column stayed the same. Report container differences separately and respect the closure check.
- If a call fails, report what remains unsynced and offer to check access or adjust the configured verb per `store-setup.md`.

{{ workflow.board_after }}
