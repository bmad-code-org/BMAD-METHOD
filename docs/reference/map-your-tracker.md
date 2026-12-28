---
title: 'Map Your Tracker to the Ticket Tree'
description: What each level of Sofia's ticket tree becomes in Jira, Linear, GitHub Issues, Notion, and Trello, which tracker concepts have no counterpart, and how to customize mappings.
sidebar:
  order: 6
---

Sofia keeps the [ticket tree](./ticket-tree.md) as local files and, once you [connect a tracker](../plan/set-up-the-ticket-tree.md#configure-where-tickets-are-tracked), publishes it to your issue tracker. The files remain the local working copy while the tracker gives your team shared visibility.

## Map by What Each Level Does

External trackers use different names for hierarchy levels (Linear has no Epic object, and SAFe places Epics above Features). Map each level by its role rather than its label:

| What the level does | BMad level |
| --- | --- |
| Groups several bounded initiatives under shared portfolio outcomes | Program |
| One product effort with its own requirements | Initiative |
| One cohesive capability that closes when its `Done when` checks hold | Epic |
| One unit of work a person verifies end to end, with a local result file | Story, bug, spike |

## What Each Level Becomes

These are the defaults Sofia's tracker setup starts from:

| BMad | Jira | Linear | GitHub Issues | Notion | Trello |
| --- | --- | --- | --- | --- | --- |
| **Program** | Not published by default (stays local; child initiatives attach to nearest published level) | Not published by default (stays local; children attach to nearest published level) | Not published by default (stays local; children attach to nearest published level) | Not published by default; add `"program"` in `[tickets.types]` and in the Notion `Type` select property to publish it | Not published by default (stays local; children attach to nearest published level) |
| **Initiative** | Not published unless mapped to a level above Epic (Jira Premium or Enterprise) | Not published by default (Linear initiatives allow multiple parents and cannot round-trip cleanly) | Milestone | Row of type `initiative` | Card in the Initiatives list |
| **Epic** | Epic | Parent issue labeled `epic` | Parent issue labeled `epic` | Row of type `epic` | Card in the Epics list |
| **Story, bug, spike** | Story, Bug, or Task labeled `spike` | Sub-issue of the epic labeled with its type | Sub-issue labeled with its type | Row linked to its epic via `Parent` | Card labeled with its type |
| `after` | Blocks link | Blocking relation | Blocked-by relation | `Blocked by` relation | Blocker link in the card description |
| `hitl`, `risk` | Labels | Labels | Labels | Properties | Labels |

Whenever a parent level stays unpublished, its children attach to the nearest published level (for example, Jira's default publishes epics as top-level Epics). The Jira store connects to Jira Cloud through `acli`, Atlassian's command-line tool.

Statuses map by board state:

| BMad state | Jira | Linear | GitHub Issues | Notion | Trello |
| --- | --- | --- | --- | --- | --- |
| `backlog` | To Do | Backlog | `backlog` label | Backlog | Backlog |
| `in-progress` | In Progress | In Progress | `in-progress` label | In Progress | In Progress |
| `review` | In Review | In Review | `review` label | Review | Review |
| `done` | Done | Done | Closed | Done | Done |
| `dropped` | Done (resolution Won't Do) | Canceled | Closed as not planned | Dropped | Archived |

## What Has No Counterpart

| Your tracker has | How the ticket tree handles it |
| --- | --- |
| Sprints or cycles | No time boxes; work moves in dependency build order. Continue running sprints in your tracker while Sofia ignores sprint fields. |
| Fix versions or releases | Not synced; manage releases in your tracker. |
| A backlog of all unstarted work | `backlog/` holds only standalone tickets outside any epic. Unstarted epic stories stay inside their epic as `backlog` and publish as To Do. |
| Epics that stay open indefinitely | Epics receive a retrospective and close once Sofia verifies `Done when`; leftover work moves to another epic so the completed epic can close. |
| Linear projects | Not mapped to a hierarchy level by default (epics are parent issues and initiatives stay local), though the store config can assign issues to a Linear project. |
| GitHub milestones used for releases | BMad maps initiatives to milestones by default; if your team uses milestones for releases, leave initiatives unpublished. |

## How Changes Flow

Sofia and Amelia use the same store settings. Updates happen during the steps you run with them.

- By default, Sofia offers to publish the entire approved breakdown once validated (`publication = "at_inception"`). If you prefer publishing each ticket only when work starts, ask `bmad-customize` to set `bmad-agent-po` publication to `on_start` (which writes `publication = "on_start"` under `[workflow]` in `_bmad/custom/bmad-agent-po.toml`).
- On sync, Sofia compares the requested scope before changing files. She refreshes verified board state and assignment on matched tickets, reports missing or inaccessible items, and asks before importing issues, changing parents or resolving differences in titles, descriptions or dependencies.
- Before writing, Amelia matches the saved ticket identity to the connected destination. If the repository changed, the same issue number could identify a different issue. She leaves uncertain updates pending.
- If work and review share a column, include the signal that confirms review in the connection's `query`, such as a linked pull request for the current change. Report a return to active work as `in-progress`. When the evidence is unclear, dependent work waits.

## Audit a Tracker

Ask Sofia to audit an initiative or epic against the tracker. She compares the observed board state with the saved mirror and leaves both sides untouched. The two can agree on `review` while a new build still blocks dependent work. For a program, she checks the published parent directly and compares each child separately.

For the standalone ticket example below, compare the saved listing with the backlog.

```bash
uv run _bmad/method/scripts/tickets.py reconcile backlog --tracker listing.json
```

For an epic or initiative, replace `backlog` with its folder. Include published containers and closed tickets in that scope. Match by `tracker_id`. Use your connection's `query` to supply the full published text, the nearest published parent, blocking IDs in `after`, and the mapped BMad state. For example, a listing with one standalone ticket looks like this.

```json
{
  "complete": true,
  "items": [
    {
      "tracker_id": "SHOP-12",
      "title": "Show delivery date",
      "body": "Show the promised delivery date on the receipt.",
      "parent": "",
      "after": [],
      "assignee": "",
      "tracker_status": "backlog"
    }
  ]
}
```

Use empty strings or arrays for confirmed empty values. Omit fields you couldn't read. If access to a ticket is uncertain, include just its ID. Set `complete` to true only after checking all pages and looking up absent IDs directly. For a partial listing, absent IDs remain unknown.

If your parent ticket uses a custom format, you can keep it. When the tool recognizes no declarations, the preview cites only the IDs from `covers`. Sofia verifies `unchecked_covers` against the original before publishing. The audit still compares the generated body when coverage is unchecked. A missing ID in a recognized set blocks publication and makes the body unknown.

The report groups changed and unknown fields by ID, lists missing, extra and duplicate IDs, and flags local problems. The comparison ignores line endings, trailing newlines and prerequisite order. Check any formatting changes made by your tracker before treating them as equivalent. Exit code 0 means the comparison ran. Look for `"clean": true` to confirm a complete match.

## Change the Mapping

Ask `bmad-customize` to update the shared ticket store or start with Sofia.

```text
/bmad-agent-po reconfigure the ticket store
```

Choose a starter or supply your own connection. The team settings live in `_bmad/custom/ticketing-store-config.toml`. For the same store, each project key overrides the workspace and starter defaults. If the workspace names one store and the project selects another, the project starts with its own store's defaults. It inherits none of the other connection's settings or commands.

For example, this project publishes initiatives to a custom Jira hierarchy level.

```toml
[tickets]
store = "jira"
key = "ROOM"
site = "your-company.atlassian.net"

[tickets.types]
initiative = "Initiative"
```

Use the exact names from your tracker. Omitted keys keep their inherited values. When switching destinations, check existing bindings first. Selecting `repo` returns status and assignment to local control. To share a column, set both `in-progress` and `review` under `[tickets.status]` to that column's name.

For a different client or workflow, override individual `setup`, `query` or `write` instructions under `[verbs]`. Each override replaces the whole instruction. Keep the commands you need and include any required approvals in `write`. Keep credentials in the client. To inspect the effective mapping and operations from your project root, run

```bash
uv run _bmad/method/scripts/read_store.py --project-root . -k tickets -k verbs
```

## Upgrading an Existing Connection

If your team recorded tracker restrictions only in Sofia's `persistent_facts`, ask `bmad-customize` to carry them into the shared connection. Verify the resolved operations before removing any duplicate rule. The update leaves your custom files in place.

Keep planning, publication timing and ticket templates in `bmad-agent-po.toml`, implementation and review preferences in `bmad-agent-dev.toml`, and [team rules across skills](./configuration.md) in `rules.toml`. All three live under `_bmad/custom/`.
