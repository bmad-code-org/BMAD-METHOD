# Ticket progress

Run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` for the commands below. Use `find <ref>` for a ticket, `status` for an epic. Check `store`, the current `state` and any `problems`. Respect closed tickets even when their last build says `built`.

## Local result

For a tracker store **add `--receipt-only`** to each `mark`. Before edits, run `mark <ref> in-progress --baseline <sha>`. It creates or updates the result at `plan`. Edit that file in place, preserving the original baseline and local `ticket` (entry ID or file stem).

After verification, read back the saved proof before `mark <ref> built`. On a block use `mark <ref> blocked --blocked "<reason>"`. Confirm the status with `find`.

On the repo store that's the update. For a handoff to an unstarted sibling use `note <ref> "<text>"`.

## Tracker

Read the team's operations with `uv run "{project-root}/_bmad/method/scripts/read_store.py" --project-root "{project-root}" -k tickets -k verbs.query -k verbs.write`. Query the bound item before starting. Leave publication, planning changes and acceptance to Sofia. Report an unpublished ticket or unavailable connection explicitly.

For authorized progress on a published ticket, use `write` for the mapped board state (`in-progress` when starting, `review` when built). For blockers and handoffs use the team's comment or flag convention. Keep the result file local. Only the user or orchestrator accepts work as done.

Query back and pipe only changed fields to `mirror`, e.g. `[{"tracker_id":"SHOP-8","tracker_status":"review"}]`. Omit `after` when the same tickets still block the work. If both states share a column, verify it and mirror the intended state without rewriting the board. Report unconfirmed updates as pending.

Before choosing the next story, refresh the relevant tracker states and dependencies, then run `next --synced`. In parallel builds the parent owns tracker updates and reports review only after integration checks. Tell workers to record local results only.
