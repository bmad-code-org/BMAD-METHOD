# Ticket progress

Run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`. Pass the verified absolute folder path (including for `backlog`) after each subcommand. For a named ticket, use its own board. Use `find [<folder>] <ref>` for a ticket and `status [<folder>]` for an epic. Check `store`, `state` and `problems`. Respect closed tickets.

## Shared work

Build different tickets in parallel. Each ticket has one active owner. If another build owns it, agree on a handoff before resuming. Once replaced, stop writing results and tracker updates.

In a coordinated build the parent owns the shared result and tracker updates. Workers return proof on their private paths and skip the updates below.

## Local result

Before editing or dispatching workers to edit a ticket, run `mark [<folder>] <ref> in-progress --baseline <sha>` for that ticket. On tracker stores add `--receipt-only` to every `mark`. Preserve the original baseline and local `ticket` at the returned `plan` path.

Keep the result in progress while saving proof. After integration passes, copy the worker's checked proof into the shared result. Read back and verify the saved result before `mark [<folder>] <ref> built`. On a block use `mark [<folder>] <ref> blocked --blocked "<reason>"`. Confirm the saved status with `find`. For a repo handoff to an unstarted sibling use `note [<folder>] <ref> "<text>"`.

## Tracker

Read the team's operations with `uv run "{project-root}/_bmad/method/scripts/read_store.py" --project-root "{project-root}" -k tickets -k verbs.query -k verbs.write`. Before starting, match the queried item and destination to the saved `remote` in `story_file` or the team's equivalent binding. A number alone cannot identify a repository. If unpublished, unavailable or mismatched, leave tracker updates pending.

Before writing, check the project's and workspace's team overrides in `_bmad/custom/bmad-agent-po.toml`, if present, for existing tracker restrictions. These can limit a write, never authorize one. Leave updates pending when required approval is missing or unclear.

For authorized progress, use `write` at start (`in-progress`) and after the build (`review`). Query the same item and mirror each confirmed change, including the start before edits. Use the team’s comment or flag for blockers. Leave publication and acceptance to Sofia.

Pipe confirmed changes to `mirror [<folder>]` as a JSON array keyed by `tracker_id`. Leave `after` to Sofia. Use `tracker_status: review` only for the current build. If a column is ambiguous, check the team's review signal. Resumed or uncertain work stays `in-progress`.

Before `next [<folder>] --synced`, refresh tickets and prerequisites. Hold work with missing evidence. Review satisfies ticket prerequisites. Epic gates require completion.
