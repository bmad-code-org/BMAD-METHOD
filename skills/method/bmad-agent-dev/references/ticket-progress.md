# Ticket progress

Run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`. Pass the requested folder (including `backlog`) after each subcommand. Omit it only for the active initiative. Use `find [<folder>] <ref>` for a ticket and `status [<folder>]` for an epic. Check `store`, `state` and `problems`. Respect closed tickets.

## Shared work

The parent owns tracker updates in parallel runs. Workers with private proof paths save evidence there, return it to the parent and skip the updates below. Only the parent writes the shared result and runs `mark` on it.

## Local result

Before edits run `mark [<folder>] <ref> in-progress --baseline <sha>`. On tracker stores add `--receipt-only` to every `mark`. Preserve the original baseline and local `ticket` at the returned `plan` path.

Keep the result in progress while saving proof. After integration passes, copy the worker's checked proof into the shared result. Read back and verify the saved result before `mark [<folder>] <ref> built`. On a block use `mark [<folder>] <ref> blocked --blocked "<reason>"`. Confirm the saved status with `find`. For a repo handoff to an unstarted sibling use `note [<folder>] <ref> "<text>"`.

## Tracker

Read the team's operations with `uv run "{project-root}/_bmad/method/scripts/read_store.py" --project-root "{project-root}" -k tickets -k verbs.query -k verbs.write`. Before starting, match the queried item and destination to the saved `remote` in `story_file` or the team's equivalent binding. A number alone cannot identify a repository. If unpublished, unavailable or mismatched, leave tracker updates pending.

For authorized progress use `write` for `in-progress` at start and `review` after the build. Use the team's comment or flag for blockers and handoffs. Keep results local. Leave publication, planning and acceptance to Sofia.

Query the same item again. Pipe only verified status and assignment changes to `mirror [<folder>]`, e.g. `[{"tracker_id":"SHOP-8","tracker_status":"review"}]`. For a shared column, verify it and mirror this build's intent locally. Report the unchanged column separately from local review. Send `reopened` for a confirmed return to active work. Report unconfirmed updates as pending.

Report readiness from a fresh `next [<folder>] --synced` after refreshing tickets and prerequisites. Review satisfies a ticket prerequisite. Epic gates require completion. Hold work with missing or conflicting updates. Leave `after` untouched and send dependency differences to Sofia for approval.
