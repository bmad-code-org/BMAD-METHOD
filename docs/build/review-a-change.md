---
title: 'Review a Change'
description: Use bmad-code-review for a focused standalone review of a pull request, branch, commit, or built story with quick, thorough, or cross-model modes.
sidebar:
  order: 3
---

Ten seconds of your attention costs more than ten minutes of model compute, and a bug that reaches production costs far more than one caught during development. `bmad-code-review` checks any code change against its ticket, plan, or stated intent, verifies every candidate finding against real callers, and reports only real issues — zero findings is a valid result.

If you came from [Build a Change](build-a-change.md), `bmad-agent-dev` already ran its built-in verification and review pass. Use `bmad-code-review` when you want a standalone pass on a pull request, another developer's branch, a commit range, uncommitted changes, or an already `built` or `done` ticket.

To review a document, ticket, or plan instead of code, or to run specific editorial lenses (such as `structure` and `prose` on a README), use [`bmad-review`](../reference/skills-and-agents.md#bmad-review). It reports findings without editing code, while `bmad-code-review` can prompt, apply fixes, or emit a coding-agent handoff block.

## Run `bmad-code-review`

Start a fresh chat and invoke the skill with the target you want checked: a pull request URL, commit, branch, commit range, file list, ticket ref, plan file, or your current uncommitted diff.

Pass the spec, ticket, PR description, or stated goal whenever you have it so the reviewer can separate missing requirements (**Spec** defects) from code-quality issues (**Standards** defects).

```text
/bmad-code-review
```

```text
/bmad-code-review Review https://github.com/org/repo/pull/42
```

```text
/bmad-code-review thorough Review ticket 2.3
```

With no target named in `interactive` mode, `bmad-code-review` checks `tickets.py status` for tickets in `review` state, falls back to diffing a non-default branch against the default branch, or asks what to review. When given a ticket or plan carrying `baseline_revision`, it diffs every commit since that baseline and checks implementation and test coverage against traced `REQ`, `CAP`, `INV`, and `OKR` IDs without editing ticket files or changing `status`.

## What a Run Does

On every review, `bmad-code-review` reads root and touched-directory `AGENTS.md` plus `REVIEW.md` from the base/default branch (`git show <base>:REVIEW.md`, falling back to the working tree or `.github/copilot-instructions.md`), honoring its `Always check` and `Skip` rules. It skips anything linters and typecheckers already enforce and inspects the diff, named caller files, tests, and contract across Spec and Standards lenses: AC/spec compliance, backwards compatibility, edge cases, concurrency/state integrity, security, error handling, performance/resource hygiene, test validity (rejecting tautological tests, mock drift, and unexplained suppressions), and bounded dead-code/simplicity checks.

Every candidate finding is accounted for and verified independently against surrounding callers and guards before surviving triage (never dismissing finding B by similarity to a prior false positive, and refuting only with a mitigation actually read):

- **Spec defects** are evaluated before and reported separately ahead of **Standards** defects, ordered by single-occurrence harm (`high`, `medium`, `low`) with concrete user-reachable triggers required for `high`/`medium` findings.
- **`decision-needed`:** Ambiguous intent or public-surface trade-off requiring a human choice (lists options and a recommendation; never guesses a patch).
- **`patch`:** Unambiguous in-scope defect or missing test introduced by this change.
- **`follow-up`:** Genuine pre-existing bug outside this change's scope, or an unverified medium/high concern (noting what settles it).

An adequate change needs no findings. Reports include neutral split diff stats (`prod +N/-M | tests +N/-M`) and 1-line `Pushbacks:` bullets with code refutations for any rejected findings. During interactive `prompt` or `apply` runs on a ticket with an existing plan file, `bmad-code-review` appends a dated `### YYYY-MM-DD` block under `## Code Review` containing the summary, unchecked decision/patch bullets, pushbacks, and any 1-line `Follow-ups:` bullets. Read-only `fixes=report` and `fixes=handoff` runs leave the plan file and all repository files untouched. It never changes `status` — marking a story `done` stays your decision.

## Choose the Review Mode

Three review modes come built in (`workflow.review`):

| Mode | What it runs |
| --- | --- |
| `thorough` (default) | One bounded blind reviewer subagent in a fresh context window given pointers only (`review-lenses.md` path, diff, named caller files, verbatim contract, `AGENTS.md`, base-branch `REVIEW.md`, raw test output — no author summary or paraphrased diff; falls back cleanly to labeled inline review if subagents are unavailable) |
| `quick` | Single-pass inline review over the diff, callers, tests, `AGENTS.md`, base-branch `REVIEW.md`, and contract — fast, zero subagents, zero padded quotas |
| `cross-model` | Same blind pointer-only reviewer dispatched on a second model family when your host supports model selection (falls back cleanly to `thorough`) |

Say `quick`, `thorough`, or `cross-model` in your prompt to override the mode for one run. Invoke `bmad-customize` to change defaults permanently or append project-specific rules to `workflow.extra_review_lenses`.

## Handle Patches and Automated Pipelines

Control interaction and patch handling with two strict enums (override per run or permanently via `bmad-customize`):

| Selector | Values | Use when |
| --- | --- | --- |
| `presentation` | `interactive` (default), `handoff` | Use `handoff` in CI, PR bots, or automated workflows so the review never pauses for input and puts every finding directly in the response text |
| `fixes` | `prompt` (default), `apply`, `handoff`, `report` | `prompt` asks how to handle patches; `apply` fixes verified patches and re-verifies; `handoff` stays read-only and emits a self-contained coding-agent handoff block; `report` stays read-only and reports findings only |

For an automated read-only PR bot, configure `presentation = "handoff"` and `fixes = "handoff"` (or `"report"`) in `_bmad/custom/bmad-code-review.toml`.

## Keep Reviews Fast and High-Signal

- **Pair with lifecycle hooks:** Configure `_bmad/custom/hooks.toml` via `bmad-customize` so ticket status, plan invariants, and verbatim AC proof are verified deterministically at `Stop` before review, letting review focus on logic and contracts.
- **Keep `AGENTS.md` lean:** Bloated repo instruction files dilute attention on large diffs; trim them with `bmad-project-context`.
- **Stop after diminishing returns:** If repeated passes still uncover serious issues, fix the upstream spec or repo conventions rather than looping review endlessly.
