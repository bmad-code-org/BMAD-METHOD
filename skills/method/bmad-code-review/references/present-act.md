# Present, Record, Cleanup, and Act

Write persisted blocks, handoffs, and replies in pragmatic ASD-STE100 prose (active voice, exact paths and commands, concrete bounds, no filler). Render every finding, verdict, evidence sentence, route, option, and rejection reason solely from `{triage_file}`.

## Rules

- When `failed_layers` is non-empty, lead the chat report, any `{plan_file}` block, and any `handoff` block with `⚠️ Incomplete review — failed or uncovered: {failed_layers}.`
- When `{plan_file}` is set, record findings there before offering action choices. Keep ticket files and frontmatter `status` untouched (marking a ticket done remains the user's call).
- **Cleanup obligation:** Whenever `staging_dir` was created by `stage_review.py` and the user did not keep a cleanroom branch worktree (`--keep-worktree`), run `uv run "{skill-root}/scripts/stage_review.py" cleanup --staging-dir "{staging_dir}" --project-root "{project-root}"` before ending or proceeding to Next Steps.
{% if not workflow.interactive %}
- Unattended mode: include every actionable detail directly in the chat report so a reader never has to open external files to act, and skip all prompts and halts.
{% endif %}

## 1. Zero-Finding Outcome

When zero `F` findings survive triage:

- If `failed_layers` is non-empty, warn that the review is incomplete (`{failed_layers}`); otherwise announce `✅ Clean review — all lenses passed.`
- When `{plan_file}` is set, write Section 2's dated block (warning, Section 3 headline, `Rejected` appendix). Update `campaign-manifest.md` wave status when running a campaign.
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
Then proceed to Section 6 (Next Steps).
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

Append every `defer` finding to `{{ initiative_folder }}/deferred-work.md` under `## Deferred from: code review ({date})` (adding `of <plan_file basename>` when `{plan_file}` is set), one bullet with description and evidence. When `{plan_file}` and `{prior_review_file}` are both set, check off (`- [x]`) any prior `[Review][Patch]` item recorded `resolved-prior` in `{triage_file}`. When a `campaign-manifest.md` is active, mark completed wave checkboxes and record the wave's findings summary there.

## 3. Present Summary

Output this exact headline line:

> **Code review complete.** <D> `decision-needed`, <P> `patch`, <W> `defer`, <R> rejected.

Next line: executed review level, target mode / `scale_tier` (plus `{review_root}` cleanroom note and any `Reviewer target` fallback note), and either `Findings written to {plan_file}.` or `Findings are listed above. No result or plan file was provided, so nothing was persisted.`

{% if workflow.interactive %}
When `{plan_file}` is empty, list findings in chat ordered `decision-needed` (options + recommendation), `patch` (location + outcome fix), `defer` (reason/settling check), highest severity first within each, ending with the `Rejected` appendix (`REFUTED` with disproving `file:line`; dropped `low`/low-impact `PLAUSIBLE` with why).
{% else %}
List findings directly in the report ordered `decision-needed` (open, options + recommendation), `patch` (location + outcome fix), `defer` (reason/settling check), highest severity first within each, ending with the `Rejected` appendix (`REFUTED` with disproving `file:line`; dropped `low`/low-impact `PLAUSIBLE` with why).
{% endif %}
{% if workflow.interactive %}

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

Nothing was executed during this no-code review; never claim a fix works or a check passed.

{{ workflow.handoff_delivery | default("Show it in this chat.", true) }}
{% elif workflow.interactive %}
When `patch` findings exist (including items resolved above), branch on `fork_untrusted`, `cleanroom`, and `mode`:

- **If `fork_untrusted` is `true`, `cleanroom` is `true`, or `mode` is `"pr"`:**
  - When `fork_untrusted` is `true`, first warn that running builds, tests, or repo hooks on an external fork executes untrusted code (do not promote a branch worktree unless explicitly approved).
  - Offer these choices and **HALT** — waiting for your numbered choice before continuing:
    1. **Emit handoff / PR patch brief in chat** — leave `{project-root}` untouched and remove `{staging_dir}`.
    2. **Draft or post PR review comments on the host (`gh pr review` / `gh api`)** *(show only when `mode == "pr"`)* — preview the concise summary plus inline head-line-numbered comments (omit internal `F`-IDs and `Rejected` noise), wait for explicit approval before posting (`--comment`, `--request-changes`, or pending draft review), then remove `{staging_dir}`.
    3. **Promote cleanroom to a dedicated branch worktree & apply patches** — keep the worktree (`--keep-worktree`), verify/bootstrap checks, run the Verified Patch Pass inside `{review_root}`, and report the worktree path.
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
When `fork_untrusted` is `true` OR `cleanroom` is `true`, do not modify `{project-root}` or execute untrusted fork code — emit the Markdown handoff block (listing full base/head SHAs, live-code evidence, outcome fixes, verification steps, and untouched `decision-needed`/`defer` items, noting why local apply was skipped), then run cleanup.

Otherwise (`cleanroom` is `false` and `fork_untrusted` is `false`), apply every `patch` finding without asking, leaving `defer` and `decision-needed` items untouched, via the Verified Patch Pass below.
{% endif %}
{% if workflow.fixes == "apply" %}

### Verified Patch Pass

{% if workflow.interactive %}
Run this subsection only when applying patches locally (active tree or promoted cleanroom worktree):
{% endif %}
- For subtle defects, add or confirm a failing behavior test before editing production code.
{% if workflow.verify_commands %}
- Apply every `patch` item cleanly, run these configured verification commands fresh after the last edit (inspecting actual exit codes and pass/fail counts), summarize changes, and check off applied `[Review][Patch]` items in `{plan_file}` when set:
{% for cmd in workflow.verify_commands %}
  - `{{ cmd }}`
{% endfor %}
{% else %}
- Apply every `patch` item cleanly, run relevant repository checks fresh after the last edit (inspecting actual exit codes and pass/fail counts), summarize changes, and check off applied `[Review][Patch]` items in `{plan_file}` when set.
{% endif %}
- Leave applied edits uncommitted in the working tree unless the user or `on_complete` explicitly asks to commit.

### Bounded Gap Sweep (`high` only)

When running `high` and `gap_sweep_ran` is still `false`, run the single fresh gap sweep from `{{ rendered("references/review-high.md") }}` over the current diff since baseline (post-fix when patches were applied, or clean-slate when interactive choices finished without editing code) with the resolved and `PLAUSIBLE` list, then set `gap_sweep_ran = true`. Verify any new candidates with 3-state live-code verification:

- When patches were applied, fix any new `CONFIRMED` in-scope defect (re-running checks until green).
- Record any new unapplied `patch`, `decision-needed`, `defer`, or `Rejected` items in `{plan_file}` (plus `deferred-work.md` for `defer`) and the report.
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

Run cleanup before finishing (unless `--keep-worktree` was requested).
{% endif %}
{% if workflow.on_complete %}

## On Complete

{{ workflow.on_complete }}
{% endif %}
