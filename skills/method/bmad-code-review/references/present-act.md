# Present, Record, Cleanup, and Act

Write persisted blocks, handoffs, and replies in pragmatic ASD-STE100 prose (active voice, exact paths and commands, concrete bounds, no filler). Render every finding, verdict, evidence sentence, route, option, and rejection reason solely from `{triage_file}`.

## Rules

- When `failed_layers` is non-empty, lead the chat report, any `{plan_file}` block, and any `handoff` block with `⚠️ Incomplete review — failed or uncovered: {failed_layers}.`
- When `{plan_file}` is set, record findings there before offering action choices. Keep ticket files and frontmatter `status` untouched (marking a ticket done remains the user's call).
{% if not workflow.interactive %}
- Unattended mode: include every actionable detail directly in the chat report so a reader never has to open external files to act, and skip all prompts and halts.
{% endif %}

## 1. Zero-Finding Outcome

When zero `F` findings survive triage:

- If `failed_layers` is non-empty, warn that the review is incomplete (`{failed_layers}`); otherwise announce `✅ Clean review — all lenses passed.`
- Run Section 2 for applicable records, including resolved prior patches and completed campaign waves.
{% if workflow.interactive %}
- When `{plan_file}` is empty, output the Section 3 headline and `Rejected` appendix in chat.
{% else %}
- Output the Section 3 headline and `Rejected` appendix in chat.
{% endif %}
{% if workflow.fixes != "apply" and workflow.interactive %}
Then proceed to Section 5 (carrying any `failed_layers` warning into the handoff).
{% elif workflow.fixes != "apply" %}
Then proceed to Section 4 (carrying any `failed_layers` warning into the handoff).
{% elif workflow.interactive %}
Run cleanup. Then proceed to Section 6 (Next Steps).
{% elif workflow.on_complete %}
Run cleanup, then proceed to On Complete.
{% else %}
Run cleanup, then stop.
{% endif %}

## 2. Record Findings to Files

When `{plan_file}` is set, append a `### {date}` block under `## Code Review` (creating it if absent) holding any warning, the Section 3 headline, `F` findings below, and `Rejected` appendix:

1. `decision-needed`: `- [ ] [Review][Decision] <Title> — <Detail> Options: <one-line options>. Recommended: <option> — <reason>.`
2. `patch`: `- [ ] [Review][Patch] <Title> [<file>:<line>]`
3. `defer`: `- [x] [Review][Defer] <Title> [<file>:<line>] — deferred: <pre-existing reason, or settling check for PLAUSIBLE>`

Append every `defer` finding to `{{ initiative_folder }}/deferred-work.md` under `## Deferred from: code review ({date})` (adding `of <plan_file basename>` when `{plan_file}` is set), one bullet with description and evidence. When `{plan_file}` and `{prior_review_file}` are both set, check off (`- [x]`) any prior `[Review][Patch]` item recorded `resolved-prior` in `{triage_file}`.

At the end of each campaign wave, after any gap sweep, save the findings summary in `{campaign_manifest}`. Check the covered files and mark `Wave complete` only after full coverage and successful verification. Keep the generated fingerprint intact. Leave incomplete waves unchecked.

## 3. Present Summary

Output this exact headline line:

> **Code review complete.** <D> `decision-needed`, <P> `patch`, <W> `defer`, <R> rejected.

Next line: executed review level, target mode / `scale_tier` (plus `{review_root}` cleanroom note and any `Reviewer target` fallback note), and paths of records actually written, if any.

{% if workflow.interactive %}
When `{plan_file}` is empty, list findings in chat ordered `decision-needed` (options + recommendation), `patch` (location + outcome fix), `defer` (reason/settling check), highest severity first within each, ending with the `Rejected` appendix (`REFUTED` with disproving `file:line`; dropped `low`/low-impact `PLAUSIBLE` with why).
{% else %}
List findings directly in the report ordered `decision-needed` (open, options + recommendation), `patch` (location + outcome fix), `defer` (reason/settling check), highest severity first within each, ending with the `Rejected` appendix (`REFUTED` with disproving `file:line`; dropped `low`/low-impact `PLAUSIBLE` with why).
{% endif %}
{% if workflow.interactive %}

On PRs, offer a preview of the summary and inline comments at head line numbers. Omit internal IDs and rejected items. Wait for explicit approval before posting a comment, requesting changes or submitting a review.

## 4. Resolve `decision-needed` Findings

When `decision-needed` findings exist, present each with its evidence and numbered options.

**HALT** — waiting for your numbered choice before continuing.

Convert each resolved item into `patch`, `defer`, or `rejected`.

- When the user chooses `defer` (whether or not `{plan_file}` is set), ask: `Quick one-line reason for deferring this item? (helps future reviews)` — then append the item with that reason to `{{ initiative_folder }}/deferred-work.md` under `## Deferred from: code review ({date})`.
- When `{plan_file}` is set, update each resolved `[Review][Decision]` bullet to its chosen outcome (checking off `[Review][Defer]` with that deferral reason).
{% endif %}

{% if workflow.interactive %}
## 5. Handle `patch` Findings
{% else %}
## 4. Handle `patch` Findings
{% endif %}

{% if workflow.fixes != "apply" %}
{% if workflow.handoff_format %}
{{ workflow.handoff_format }}
{% else %}
Write one Markdown block so a coding agent can apply fixes without repeating the review:

- Name the base and reviewed commit by full SHA (or note uncommitted changes on top of the base SHA, or `NO_VCS`), plus any `failed_layers` warning.
- For each `patch` finding (including any resolved from `decision-needed`), state what is wrong with live-code evidence, touched files or symbols, the fixed behavior as an outcome rather than a line-by-line recipe, and how to verify the fix. If none exist, say so.
- Under separate headings, list unresolved `decision-needed` items and `defer` items with reasons so the coding agent leaves them alone.
{% endif %}

No fixes or checks ran during this no-code review.

{{ workflow.handoff_delivery | default("Show it in this chat.", true) }}
{% elif workflow.interactive %}
For a snapshot or diff-only target, emit the patch brief. Otherwise honor an explicit choice already made for this target, requiring explicit approval before executing fork code. If no choice was made and patches exist, offer the applicable menu.

- **If `fork_untrusted` is `true`, `cleanroom` is `true`, or `mode` is `"pr"`:**
  - When `fork_untrusted` is `true`, first warn that running builds, tests, or repo hooks on an external fork executes untrusted code (do not promote a branch worktree unless explicitly approved).
  - Offer these choices and **HALT** — waiting for your numbered choice before continuing:
    1. **Emit handoff / PR patch brief in chat**.
    2. **Draft or post PR review comments on the host (`gh pr review` / `gh api`)** *(show only when `mode == "pr"`)*.
    3. **Apply patches** — run the Verified Patch Pass in `{review_root}`. For a detached worktree, first create a dedicated branch there and keep the worktree (`--keep-worktree`). Report the path.
    4. **Leave as action items** *(show only when `{plan_file}` is set)*.
- **Otherwise (`cleanroom` is `false` and `mode` is not `"pr"`):**

When `{plan_file}` is set, present:

> **How would you like to handle the `<P>` `patch` findings?**
> 1. **Apply every patch** — fix all confirmed patches now, run relevant checks fresh, and leave `defer` and unresolved `decision-needed` items untouched.
> 2. **Leave as action items** — they are already recorded in `{plan_file}`.
> 3. **Walk through each patch** — inspect details before deciding.

When `{plan_file}` is not set, present:

> **How would you like to handle the `<P>` `patch` findings?**
> 1. **Apply every patch** — fix all confirmed patches now, run relevant checks fresh, and leave `defer` and unresolved `decision-needed` items untouched.
> 2. **Walk through each patch** — inspect details before deciding.

**HALT** — waiting for your numbered choice before continuing.

- **Apply every patch:** Run the Verified Patch Pass below.
- **Leave as action items** *(only when `{plan_file}` is set)*: Leave code untouched, then run the `high` Bounded Gap Sweep below if `gap_sweep_ran` is still `false`.
- **Walk through each patch:** Show each finding's live-code evidence, diff context, and minimal fix, then re-offer the applicable menu above and **HALT** — waiting for your numbered choice before continuing.
{% else %}
For an untrusted fork, cleanroom, snapshot or diff-only target, skip execution and emit the Markdown handoff block (listing full base/head SHAs, live-code evidence, outcome fixes, verification steps, and untouched `decision-needed`/`defer` items, noting why local apply was skipped).

Otherwise apply every `patch` finding without asking, leaving `defer` and `decision-needed` items untouched, via the Verified Patch Pass below.
{% endif %}
{% if workflow.fixes == "apply" %}

### Verified Patch Pass

{% if workflow.interactive %}
Run this subsection only when applying patches locally (active tree or promoted cleanroom worktree):
{% endif %}
- For subtle defects, add or confirm a failing behavior test before editing production code.
{% if workflow.verify_commands %}
- Apply every `patch` item cleanly, run these configured verification commands fresh after the last edit (inspecting actual exit codes and pass/fail counts):
{% for cmd in workflow.verify_commands %}
  - `{{ cmd }}`
{% endfor %}
{% else %}
- Apply every `patch` item cleanly, run relevant repository checks fresh after the last edit (inspecting actual exit codes and pass/fail counts).
{% endif %}
- Summarize changes. Only check off `[Review][Patch]` items in `{plan_file}` after checks pass. Resolve regressions and rerun checks, or report the blocker and leave unverified items open.
- Leave applied edits uncommitted in the working tree unless the user or `on_complete` explicitly asks to commit.

### Bounded Gap Sweep (`high` only)

When running `high` and `gap_sweep_ran` is still `false`, run the single fresh gap sweep from `{{ rendered("references/review-high.md") }}` over the current diff since baseline (post-fix when patches were applied, or clean-slate when interactive choices finished without editing code) with the resolved and `PLAUSIBLE` list, then set `gap_sweep_ran = true`. Verify, grade and route new candidates through triage without repeating the sweep.

- When patches were applied, run the Verified Patch Pass for new `patch` items only.
- Record any new unapplied `patch`, `decision-needed`, `defer`, or `Rejected` items in the report and applicable Section 2 records.
{% endif %}
{% if workflow.interactive %}

Run cleanup (unless a cleanroom worktree was kept via `--keep-worktree`).

**✅ Code review actions complete** — Decision-needed resolved: `<D>` | Patches handled: `<P>` | Deferred: `<W>` | Rejected: `<R>`.

## 6. Next Steps

Offer applicable follow-up choices (include continuing the next unchecked wave when `campaign-manifest.md` has waves remaining, posting a PR summary/approval via `gh pr review` after preview and confirmation on PR targets not yet posted, or mentioning Winston `bmad-agent-architect` `agent-readiness` when an audit surfaced systemic pattern drift):
{% if workflow.fixes != "apply" %}

> 1. **Re-run code review (incremental)** — verify fixes since this review
> 2. **Done** — end the workflow
{% else %}

> 1. **Build the next ticket** — run `tickets.py next` and invoke the `bmad-agent-dev` skill with the next ready reference
> 2. **Re-run code review (incremental)** — verify fixes since this review
> 3. **Done** — end the workflow
{% endif %}

**HALT** — waiting for your numbered choice before continuing.
{% else %}

Run cleanup before finishing.
{% endif %}
{% if workflow.on_complete %}

## On Complete

{{ workflow.on_complete }}
{% endif %}
