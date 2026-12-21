# Target Mode: Code Change

Review a local branch, commit or range, staged/uncommitted diff, provided `.patch` file, or BMad ticket/`*-result.md`/`*-plan.md` baseline using head-line-numbered diffs and isolated cleanroom checkouts when the target differs from the active tree.

## 1. Identify Target

Resolve ticket context independently of the diff. Use `tickets.py find ["<folder>"] <ref>` for named tickets and the `ticket:` in a supplied result or plan. Keep `story_file` or `epic_file` as `{ticket_file}` and an existing, readable result or legacy plan as `{plan_file}`. Otherwise leave `{plan_file}` empty.

Use the first available diff source:

- Explicit patch (`--diff-in`), staged changes (`--staged`), working changes (`--untracked`), commit (`--head`), branch (`--base <default-branch> --head <branch>`), or range (`--base <base> --head <head> --exact-base`).
- A plan’s `baseline_revision` other than empty or `NO_VCS`. Pass it as `--base` with `--untracked` locally or `--head <branch>` across branches. If the branch merged upstream since the baseline, use the latest merged upstream tip descended from the baseline to exclude incoming changes.
{% if workflow.interactive %}
- **Ticket tree offer:** When nothing was named, run `tickets.py status`; on zero exit with `review`-state rows, offer each `<ref>` and `<title>` plus an other-target choice and halt for the user's pick.
- **Current branch check:** When HEAD sits off the default branch, ask to confirm diffing this branch against the default branch.
- **Ask:** Otherwise halt and ask for branch/base, commit range, staged/uncommitted work, or diff file.
{% else %}
- **Current branch default:** When nothing was named and HEAD sits off the default branch, diff against the default branch without asking. If on the default branch, stop reporting no review target identified.
{% endif %}

## 2. Stage Deterministically

Invoke the staging script with flags matching the resolved target (set `fork_untrusted = false`, `{pr_threads_file}` empty). Whenever `{plan_file}` is readable, pass `--prior-review-file "{plan_file}"` so prior `## Code Review` items are parsed automatically. On an incremental / re-review request (`since <sha>`), use `--base <sha> --exact-base` when supplied while keeping `{prior_review_file}` active so open patches are verified in `{review_root}`:

```bash
uv run "{skill-root}/scripts/stage_review.py" stage \
  --project-root "{source_root}" --mode change \
  [--base "<base>"] [--exact-base] [--head "<head>"] [--untracked] [--staged] [--diff-in "<file>"] \
  [--prior-review-file "{plan_file}"] \
  [--branch-name "<branch>"] [--claims-extra-file "<extra_claims_tmp>"]
```

Retain the staging JSON for reviewers and cleanup. A detached worktree isolates committed targets when needed. `--staged` exports an index snapshot without unstaged edits.

## 3. Plan Context, `{intent_file}`, and Profile

- **Plan mode:** Set `review_mode = full` when `{plan_file}` is readable after the 3-tier Ticket Ladder and prompt check; otherwise set `review_mode = no-plan` automatically without prompting for a plan path.
- **Intent & docs:** Populate `{intent_file}` outside the repo using the 3-tier Ticket Resolution Ladder (`{ticket_file}` sections + matching parent epic `REQ`/`INV`/`OKR` clauses and unresolved trace IDs; `{plan_file}` `source:`, sibling `<stem>.md`, or frozen contract; else user change goal). When `review_mode` is `full`, load `context:` docs (warning on missing paths) and open `sources:`/`companions:` only for cited sections.
- **Change profile:** Emit one compact line covering target kind, diff stats, `scale_tier` (`focused` or `sharded` clusters), touched surfaces, and risk triggers.

## Staged Summary

Print a compact 2-line summary covering base/head refs, `{review_root}` (`cleanroom` status), diff stats, `scale_tier` and clusters, `review_mode`, `{focus_directive}` (if set), `{prior_review_file}` counts (if non-empty), excluded `untrusted_new_rule_files`, and `rule_files` (base-pinned rules and 1-hop links).
{% if workflow.interactive %}
Launch Step 2 reviewers immediately — halt beforehand only when confirming an unnamed current-branch fallback or a Tier-3 inferred ticket match.
{% endif %}
