---
title: 'Review a Change'
description: 'Use bmad-code-review to review a PR, recheck a fix, or audit existing code. Choose review depth, apply patches, or get a report for another developer.'
sidebar:
  order: 3
---

Use `bmad-code-review` to check a pull request, a local change, or existing code for defects. You can start without a ticket, plan, or even a diff.

To check your uncommitted work without applying fixes, start a fresh chat and enter this prompt.

```text
/bmad-code-review Review my uncommitted changes in report-only mode. Focus on missing tests.
```

The default `medium` review checks the code in a fresh context. You get findings with evidence, questions that need your decision, and instructions for verifying each proposed fix.

## When to use standalone review

- Get an independent check after [Amelia builds a change](build-a-change.md). Her built-in review already runs by default, so a second review is optional.
- Review someone else's PR or verify that a follow-up commit resolves earlier findings.
- Audit a file, service, or whole repository for problems that may predate the latest change.

To **address existing PR comments**, give them to [Amelia](../agents/amelia-dev.md). To understand unfamiliar code together, use [Walk Through a Change](walk-through-a-change.md). For feedback on the wording of a ticket or plan, use [`bmad-review`](../reference/skills-and-agents.md#bmad-review).

If coding agents keep missing project conventions, ask [Winston](../agents/winston-architect.md) for an agent-readiness assessment. To update the instructions in `AGENTS.md`, use [`bmad-project-context`](../existing-codebases/set-and-maintain-project-context.md).

## Run a review

### 1. Name the target

| What to check | Example prompt |
| --- | --- |
| A pull request | `/bmad-code-review Review PR #42 with high effort` |
| A local change | `/bmad-code-review Review my staged changes` |
| A branch or commit range | `/bmad-code-review Review dev..feature/checkout` |
| A built story against its requirements | `/bmad-code-review Review story-checkout-result.md` |
| Existing code without a diff | `/bmad-code-review Audit src/billing/ for duplicate logic and missing tests` |

You can also give a PR URL, a commit, a patch file, a ticket reference, or a legacy `*-plan.md`. The reviewer uses explicit ticket links first, then checks the branch name for a matching ticket. If the only match is a guess, it asks you to confirm or labels the match as tentative in unattended runs.

For your own PR or a teammate's, make sure your code host's CLI can read it. When you're on a different commit or have local changes, the reviewer checks out the PR revision in a temporary Git worktree. You can leave your current branch and edits in place. If Git cannot create the required worktree, staging stops.

Branch reviews compare with the common ancestor of the target and base branches. Explicit commit ranges and `since <sha>` compare the endpoints directly (`--exact-base` in the staging script). The reviewer can verify open findings even when there are no new changes.

Staged reviews use a snapshot of the Git index, so unstaged edits stay out of the review. For staged snapshots, read-only checkouts and patch files without a verified checkout, the reviewer hands off fixes. The report lists checks that need missing source or history.

### 2. Choose a depth

Standalone review and [Amelia's built-in build review](../agents/amelia-dev.md) share the same three effort levels. Both default to `medium` and have separate settings. Only Amelia offers `none` by default, which skips built-in review and keeps repository checks.

| Level | Choose it for | How it works |
| --- | --- | --- |
| `low` | A small edit or a host without subagents | Runs two inline passes over the target and direct dependencies. Follows exposed behavior through wrappers. |
| `medium` (default) | Everyday changes | Fresh reviewers inspect the code first, then compare it with requirements, project rules, and tests. |
| `high` | Risky or cross-cutting changes | Parallel reviewers examine behavior, history, and standards. They add checks for intent, test coverage, security, and concurrency where relevant, then make one fresh pass for missed issues. |

Add `focus on <topic>` to direct every reviewer to a concern such as rounding at currency boundaries. Other checks still run.

Without subagents, interactive `medium` and `high` reviews prepare prompts you can run in separate chats. Unattended runs at those levels stop and report `no subagents`.

### 3. Choose how to handle fixes

| What you want | What to request | What happens |
| --- | --- | --- |
| A report for another developer | `report-only` or `no-code` | You get a handoff with evidence, expected behavior, and verification steps. The reviewer skips code edits, builds, and tests. |
| A choice before edits | `apply` in interactive chat | You can inspect the patches, apply them, or leave action items in a linked result or plan. |
| A report without questions | `headless report-only` | The report includes open decisions and recommendations. |
| Automatic fixes on your working tree | `headless apply` | The reviewer applies clear fixes and runs checks. Decisions stay open. |

Interactive local reviews default to `apply`. After applying patches, the reviewer runs the relevant checks and leaves edits uncommitted unless you or your configured `on_complete` instruction request a commit.

**PRs and one-off unattended requests default to handoff** unless you request fixes or have configured a pipeline. For an interactive PR, you can preview a summary and inline comments and approve them before posting.

When reviewing another branch in a temporary worktree, you can keep that worktree to apply patches there. An untrusted fork requires explicit approval before running its code. Unattended reviews of untrusted forks or temporary worktrees hand off fixes even if you requested `apply`.

:::caution[Configuring unattended reviews]
Setting `interactive = false` in a customization file skips questions and keeps the configured fix policy. Set `fixes = "handoff"` too if the job should only report findings. The shipped value of `fixes` is `"apply"`.
:::

## What reviewers check

- **Behavior across files.** At medium and high, reviewers check callers and dependencies two steps away and compare related implementations. They check removed safeguards against Git history when available.
- **Reuse and maintenance.** Reviewers look for existing helpers the change could reuse and search related docs and help for outdated instructions, including files outside the diff.
- **Requirements and standards.** Reviewers compare the behavior with linked requirements and applicable rules such as `REVIEW.md`. With a Git baseline, they use the earlier version of modified rules so a change cannot relax its own checks.
- **Test coverage.** Reviewers read assertions to see whether a test would catch a regression. For example, a test that only checks that checkout completes could miss an incorrect total.

## Read the report

Each candidate gets checked against the code and classified as confirmed, plausible, or refuted. The reviewer groups findings by root cause and separates the evidence from the severity of the outcome.

A review can be clean with zero findings. If a required check fails or misses files, even in the final `high` sweep, the report flags **Incomplete review** and lists the gaps. A gap discovered after fixes also updates the linked plan.

| Finding | What to do |
| --- | --- |
| `decision-needed` | Choose between the options. A `[Spec conflict]` means following the stated requirement would itself cause a problem. |
| `patch` | Apply the clear fix or pass it to another developer with its verification steps. |
| `defer` | Track an out-of-scope issue or run the suggested check to settle an unconfirmed risk. |
| Rejected | Read the reason if you want to know why the reviewer dismissed a concern. |

A handoff skips code edits. The review can still produce records, and ticket status stays unchanged.

- With a linked result or legacy plan, look for a dated `## Code Review` section. Amelia's built-in review uses `## Review`.
- Without a result or plan, look in chat.
- Deferred findings go to `deferred-work.md` in the active initiative or output folder.

## Verify fixes from a previous review

```text
/bmad-code-review Re-review PR #42 since abc1234. Verify fixes and report only.
```

Replace `abc1234` with the last reviewed commit. For a story, point to the same result file so the reviewer can check open `[Review][Patch]` items against the current code. It checks off resolved patches and skips settled findings when the relevant code and contract are unchanged.

## Review a large change or repository

For changes over six files or 400 added and removed lines combined, `medium` and `high` split work by area and check how the areas interact.

For an audit, the reviewer lists the files in scope. Git audits include tracked files and nonignored local files. The staging script resolves `--paths` relative to its `--project-root` and reports repository-relative paths. An audit of at most 40 files and 8,000 lines runs as a single group. Above either limit, it groups files into waves, prioritizing larger areas that changed frequently in the last 90 days. In chat, you choose how many waves to run. Unattended reviews work through waves as context allows.

At `high` depth, the final sweep checks only the active wave. A wave with missing coverage stays open.

To resume, name the same scope and ask to continue from the first unchecked wave in `code-review-<slug>/campaign-manifest.md` under your active initiative or output folder. The staging script uses `--campaign-manifest` to compare file paths and contents. Added, removed or edited files reopen the affected wave. A change in rank alone preserves progress.

## Customize future reviews

Ask [`bmad-customize`](../customize/customize-bmad.md) to change team or personal defaults for `bmad-code-review`. Amelia's build settings are separate.

```text
/bmad-customize Set bmad-code-review to high for our team and hand off fixes by default. Keep Amelia's build review unchanged.
```

| Setting under `workflow` | Use it to |
| --- | --- |
| `review`, `review_levels` | Pick a default or customize levels by `code`. An empty `prompt` disables a level. Keep the default active. |
| `review_model` | Choose a reviewer for subagents. A level's `model` takes priority. Inline `low` ignores both. |
| `extra_review_lenses` | Add team checks or `file:` references without influencing the initial independent code reading. |
| `medium_lenses`, `high_lenses` | Add or override a reviewer by `id`, including an external CLI. An empty `instruction` disables it. |
| `verify_commands` | Replace automatic check discovery with explicit commands to run after applying fixes. |
| `handoff_format`, `handoff_delivery` | Change the default Markdown handoff or where it goes. |

For a single run, add `review_model=<target>` to the prompt. If the host cannot use that target, the reviewer reports the fallback and uses the session model.

## Update review settings from 7.2

The 7.2.1 standalone skill defaulted to `thorough`. With no override, the new default is `medium`. An explicit `review = "thorough"` still selects `high`, and `review = "quick"` selects `medium`. Only Amelia's built-in review accepts `none` by default.

If you customized individual reviewers, ask `bmad-customize` to migrate `quick_lenses` and `thorough_lenses` to `medium_lenses` and `high_lenses`. Check reviewer IDs and instructions as well as the table names. The old keys block startup in either `_bmad/custom/bmad-code-review.toml` or `_bmad/custom/bmad-code-review.user.toml`.
