---
title: "Choosing a Code Review"
when: "Review depth, fixes and handoff"
tags: [review, depth, effort, none, low, medium, high, quick, thorough, review-model, lenses, code-review, audit, pull-request, report-only, handoff, incremental]
related: [method/validation-skills, method/implementation-skills, method/artifact-lifetime]
---

# Choosing a Code Review

Amelia (`bmad-agent-dev`) reviews the change she builds and fixes confirmed in-scope defects. Run `bmad-code-review` independently for another opinion, a pull request, a change someone else built or an audit without a diff.

## Choose the depth

Both skills default to `medium`. Either can report a clean review with zero findings once all required checks are covered. Choose depth per run or set `workflow.review` separately for each skill.

| Level | Built-in review | Standalone code review |
| --- | --- | --- |
| `none` | Skip review and keep verification | Unavailable |
| `low` | Direct dependencies and exposed behavior, inline or delegated once in `ORCHESTRATE` | Same scope in two inline passes |
| `medium` | Fresh reviewers inspect code before intent and check contracts between assignments | Fresh reviewers also trace callers, dependencies and related implementations. Large changes and audits split by area with a check across areas. |
| `high` | Four focused reviewers and a fresh gap check. Multi-item orchestration checks each item and the merged branch. | Parallel reviewers check behavior, history and standards, adding test, intent and risk checks where relevant. One fresh pass looks for missed issues. |

Amelia retries missed coverage once. If a required review remains incomplete, pause interactively or record `blocked` unattended. Full `high` costs at least five reviewers per item and five at integration. Users can explicitly request medium per item and high at integration.

For standalone review, `quick` selects `medium` and `thorough` selects `high`. Without subagents, choose `low`. Interactive `medium` and `high` can prepare prompts for separate sessions. Unattended runs at those levels stop if subagents are unavailable.

## Run a standalone review

- Name a PR, branch, commit range, staged or uncommitted changes, patch, ticket, result file or legacy plan. A linked ticket supplies requirements. A plan is optional.
- Name files, a directory or the repository to audit existing code. Large audits resume from the first unchecked wave. The `high` sweep covers the active wave. Staging uses `--campaign-manifest` to carry forward completed waves only when file paths and contents still match.
- Add `focus on <topic>` for extra scrutiny. For a re-review, provide the previous result or PR and optionally `since <sha>` to check open patches alongside new changes.

A staged review reads a snapshot of the index. Staged snapshots, read-only checkouts and patch files without a verified checkout produce a handoff. A failed worktree setup stops the review.

Explicit ranges and `since <sha>` use the named endpoints (`--exact-base`). Branch reviews use the common ancestor. Open fixes can be verified even with no new changes.

The staging script resolves `--paths` from its `--project-root` and reports repository-relative paths. Git audits cover tracked and nonignored files.

Reviewers inspect source and tests for defects, duplicate helpers, guide violations, stale documentation and gaps in behavior tests. The report and linked plan identify failed checks or uncovered files, including gaps found after fixes.

## Handle findings

- `patch` means the fix is clear. Interactive `apply` offers a choice before editing. Applied patches get fresh checks and stay uncommitted by default.
- `decision-needed` means the fix needs a choice. This includes a defect required by the spec (`[Spec conflict]`). Unattended runs leave these open.
- `defer` includes out-of-scope defects and material but unconfirmed risks. The report names the evidence or the check that would settle the risk.

A linked result or legacy plan gets a dated `## Code Review` section. Amelia's built-in review uses `## Review`. Standalone review leaves ticket status unchanged.

## Run without prompts or patches

`report-only` selects `fixes = "handoff"`. The reviewer provides evidence, expected behavior and verification steps without applying patches or running tests. Linked reviews, deferred findings and campaign progress are still recorded. Add `headless` to skip questions.

PRs and one-off unattended requests default to handoff unless the user requests fixes or a pipeline configures them. Setting `interactive = false` alone leaves the configured fix policy in effect. Unattended runs on untrusted forks or temporary worktrees hand off patches even with `apply`.

## Customize review

Use `bmad-customize` for team or personal defaults. Both skills support `review_levels` by `code`, `extra_review_lenses`, `verify_commands` and `review_model`. A level's `model` takes precedence for subagents. Standalone review also supports `medium_lenses` and `high_lenses` by `id`, plus `handoff_format` and `handoff_delivery`.
