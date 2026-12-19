# Target Mode: Code Change

Review a local branch, commit or range, staged/uncommitted diff, provided `.patch` file, or BMad ticket/`*-result.md`/`*-plan.md` baseline using head-line-numbered diffs and isolated cleanroom checkouts when the target differs from the active tree.

## 1. Identify Target

Check in order and stop at the first match:

- **Ticket ref or result/plan file:** Resolve a named ticket via `tickets.py find ["<folder>"] <ref>` (setting `{ticket_file}` to `story_file` else `epic_file`, plus `plan` if present). For a supplied `*-result.md` or legacy `*-plan.md`, set `{plan_file}`, resolve frontmatter `ticket:` via `tickets.py find "<file's folder>" <ticket>` when unset, and read frontmatter `baseline_revision` (when non-empty and not `NO_VCS`, pass `--base <baseline_revision>` with `--untracked` on the active branch or `--head <branch>` cross-branch).
- **Explicit git or diff target:** A commit, branch, commit range (`<base>..<head>`), staged changes (`--staged`), uncommitted changes (`--untracked`), or a provided diff/patch file (`--diff-in <file>`).
{% if workflow.interactive %}
- **Ticket tree offer:** When nothing was named, run `tickets.py status`; on zero exit with `review`-state rows, offer each `<ref>` and `<title>` plus an other-target choice and halt for the user's pick.
- **Current branch check:** When HEAD sits off the default branch, ask to confirm diffing this branch against the default branch.
- **Ask:** Otherwise halt and ask for branch/base, commit range, staged/uncommitted work, or diff file.
{% else %}
- **Current branch default:** When nothing was named and HEAD sits off the default branch, diff against the default branch without asking. If on the default branch, stop reporting no review target identified.
{% endif %}

## 2. Stage Deterministically

Invoke the staging script with flags matching the resolved target (set `fork_untrusted = false`, `{pr_threads_file}` empty). Whenever `{plan_file}` is readable, pass `--prior-review-file "{plan_file}"` so prior `## Code Review` items are parsed automatically. On an incremental / re-review request (`since <sha>`), scope `--base` to `<sha>` when supplied while keeping `{prior_review_file}` active so open patches are verified in `{review_root}`:

```bash
uv run "{skill-root}/scripts/stage_review.py" stage \
  --project-root "{project-root}" --mode change \
  [--base "<base>"] [--head "<head>"] [--untracked] [--staged] [--diff-in "<file>"] \
  [--prior-review-file "{plan_file}"] \
  [--branch-name "<branch>"] [--claims-extra-file "<extra_claims_tmp>"]
```

Cross-branch or historical `--head` reviews automatically populate `{review_root}` via a hooks-disabled detached cleanroom worktree (`cleanroom = true`). Hold the stager's returned JSON fields (`staging_dir`, `review_root`, `cleanroom`, `base_revision`, `head_revision`, `diff_file`, `manifest_file`, `claims_file`, `prior_review_file`, `prior_review`, `scale_tier`, `clusters`, `rule_files`, `untrusted_new_rule_files`, `ticket_hints`) for Step 2 and cleanup. Read `{diff_file}` yourself whenever you inspect raw hunks later. Stop and report if `diff_empty` is true (unless verifying prior open patches in `{prior_review_file}`).

## 3. Plan Context, `{intent_file}`, and Profile

- **Plan mode:** Set `review_mode = full` when `{plan_file}` is readable after the 3-tier Ticket Ladder and prompt check; otherwise set `review_mode = no-plan` automatically without prompting for a plan path.
- **Intent & docs:** Populate `{intent_file}` outside the repo using the 3-tier Ticket Resolution Ladder (`{ticket_file}` sections + matching parent epic `REQ`/`INV`/`OKR` clauses and unresolved trace IDs; `{plan_file}` `source:`, sibling `<stem>.md`, or frozen contract; else user change goal). When `review_mode` is `full`, load `context:` docs (warning on missing paths) and open `sources:`/`companions:` only for cited sections.
- **Change profile:** Emit one compact line covering target kind, diff stats, `scale_tier` (`focused` or `sharded` clusters), touched surfaces, and risk triggers.

## Staged Summary

Print a compact 2-line summary covering base/head refs, `{review_root}` (`cleanroom` status), diff stats, `scale_tier` and clusters, `review_mode`, `{focus_directive}` (if set), `{prior_review_file}` counts (if non-empty), excluded `untrusted_new_rule_files`, and `rule_files` (base-pinned rules and 1-hop links).
{% if workflow.interactive %}
Launch Step 2 reviewers immediately — halt beforehand only when confirming an unnamed current-branch fallback or a Tier-3 inferred ticket match.
{% endif %}
