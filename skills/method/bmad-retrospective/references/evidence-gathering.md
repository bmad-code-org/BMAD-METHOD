# Evidence Gathering

Phase 1 of the retrospective. Enumerate what the completed epic produced, so every later analysis works from real artifacts instead of memory. Output is an inventory: what exists, what is missing, and the diff ranges the rest of the retro will read.

## Inventory checklist

Collect what the epic produced and note the source path or range of each:

- **Epic file** — `epic-<slug>.md` in the epic folder, the folder's name plus `.md`, read in full: it is the spec the epic was built to. Requirements, Invariants, OKR measurement coverage, and `Done when` govern Phase 4; when the file has neither Requirements nor `Done when`, note that the verdict will be profiled from the diff.
- **Initiative file** — `<initiative>/<initiative>.md`, the epic folder being `<initiative>/tickets/epic-<slug>/`. Open it only for a `covers` id the epic file does not restate.
- **Entries** — the `tickets` rows of `tickets.py status <folder>`, and for each, `tickets.py find <folder> <ref>` with the row's `ref` (same command form as the workflow): its `description`, `verify`, `covers`, `okrs`, `invariants`, and `context` are what the build was given. `description` and `verify` are empty once the entry was pulled: the story file holds them.
- **Trace report** — run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" trace <folder>` to capture deterministic `REQ`/`CAP`/`FR`/`R<n>` coverage, `INV` claims, `OKR` mappings, and plan links. Record any uncovered IDs, unmapped OKRs, or missing plan links for Phase 2 and Phase 4; on legacy epics without `OKR` or `INV` declarations, note that cleanly without failing.
- **Story files** — `find`'s `story_file` when it is not null: the ticket itself; read each in full.
- **Plans** — `find`'s `plan` for each ticket: frontmatter (`status`, `baseline_revision`), `## Intent & Invariants`, `## Design & Files`, `## Verification & AC Proof`, and dated `### <date>` blocks under `## Code Review` (absent when no review ran). On legacy plans, also read `<frozen-after-approval>` / `<intent-contract>`, Design Notes, Implementation Notes, Review Triage Log, Verification, and Plan Change Log. These mark the boundaries between build sessions.
- **Diff ranges and commits** — the full set of changes the epic introduced, one or more ranges per plan (see Ranges from the plans below). For each range, run `uv run --no-cache "{skill-root}/scripts/git_evidence.py" --repo "{project-root}" --range <range> --stories <story-ids>` to get, as JSON, the commits in the range and the per-file change volume — added / deleted / net across the range — that Phase 2 reads. Record each range explicitly; Phase 2's aggregate views and the `bmad-review` pass both read them. When a range cannot be established, say so and narrow the scope rather than guessing. Read the output keys precisely: each commit carries `is_merge` and `stories` — *every* id its subject names, so a commit spanning two stories counts for both. `files` sums non-merge commits only. `merge_files` is each measured merge's diff against its first parent, so it *restates* the churn that merge brought in plus whatever the conflict resolution added — never add it into `files`, and never read it as merge-introduced work on its own. `merges_measured` counts the merges on the range head's first-parent spine; `merge_count` counts every merge in the range, so a gap between the two means merges went unmeasured. `binary_revisions` is unmeasured churn, not zero churn.
- **Run folders and companions** — every `<type>-*/` folder in the epic folder, each main document `<type>-*/<type>-*.md` read in full, and the files the epic file lists in `companions:`: a run folder's main document is read in full like the others, any other companion is opened as the Inputs table says. A run document often summarizes and points at a fuller output: open the output it names, and treat a summary alone as a claim to check. Record each one read, or that none exists.
- **Previous retrospective** — `<folder name>-retrospective.md` in the previous epic's folder, if one exists, located as the workflow's Inputs say, so Phase 4 can check whether last epic's action items landed.
- **Session logs** — conversation or session records for the epic's tickets, when available. They are the only record of *why* a session took an unexpected turn — what was tried and abandoned. They are also the evidence most likely to be deleted or expire, so capture references now.

## Ranges from the plans

Each plan records `baseline_revision`, the commit its build started from, so there is no single epic-wide range. First set aside any plan with `baseline_revision: NO_VCS` and record its gap. For the remaining plans, check each baseline with `git merge-base --is-ancestor <sha> HEAD`, which fails when the baseline is missing or off `HEAD`'s history:

- **All remaining baselines on `HEAD`'s history:** order these plans by baseline, oldest first (`git merge-base --is-ancestor A B` says A is older) — the order the builds started, which need not be the row order. Each range runs from its baseline to the next baseline in that order; the last runs to `HEAD`, marked inferred rather than recorded. If later work has landed since, end it at the last commit belonging to this epic's tickets, judged from the plans and commit subjects, and record the cut. Plans whose baselines are incomparable (parallel merged branches) use the mainline plan-commit recovery below.
- **Any plan missing a baseline or off `HEAD`'s history (squash-merged or rebased):** recover every plan in the epic from `HEAD`'s mainline with `git log --first-parent --reverse --format="%H %s" -- <plan>`, `<plan>` being `find`'s `plan` path, excluding later status-only or review-only commits (`mark done`, code-review appends). For squash-merged epics use `<sha>~1..<sha>` (measuring non-contiguous implementation commits individually); for rebased epics where implementation commits may not touch `<plan>`, span from the epic's previous first-parent plan commit (or the first plan's on-`HEAD` baseline) to this plan commit, and record the recovery.
- **Shared baseline:** the earlier plan's range is empty. When `git log --first-parent -- <plan>` shows the two plans landing in different commits (parallel branches), recover each that way; when both land in the same commit, let both share that range; otherwise the earlier ticket simply has no commits of its own.

A `NO_VCS` baseline, or a recovery that finds no commit, leaves that plan with no commit or diff evidence — record the gap.

Group tickets sharing an identical range or set of ranges and run `git_evidence.py` once per distinct range, passing that group's `ref`s (`3.4`, as `status` spells them) as one comma-separated `--stories` value. A commit's `stories` is usually empty, since subjects rarely name a ref; the range is the attribution, and an empty list is not missing evidence.

Ranges may overlap or diverge; count a shared commit or file change once in the aggregate views while keeping each ticket's range(s) as its provenance.

## Missing evidence

Evidence availability varies; never hide a gap. Each later analysis declares what it needs and, when that input is absent, records a narrowed scope rather than guessing. A reader of the final retro must always be able to tell **"checked and clean"** from **"never checked."**

- Missing session logs → process-lesson analysis is skipped, and the retro says so.
- No Requirements or `Done when` in the epic file → the verdict is profiled from the diff and plans, flagged as profiled rather than declared.
- Sub-agents unavailable → analyses that would delegate run inline over a narrowed scope, and the narrowing is recorded.

Carry the inventory forward into Phase 2 as the authoritative list of what is available to read.
