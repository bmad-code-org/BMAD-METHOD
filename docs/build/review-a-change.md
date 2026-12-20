---
title: 'Review a Change'
description: Use bmad-code-review for a standalone low, medium, or high review of a pull request, branch, commit, diff, ticket, or existing code slice/repository.
sidebar:
  order: 3
---

Ten seconds of your attention costs more than ten minutes of model compute, and a bug that reaches production costs far more than one caught during development. Code an agent just wrote can and should be reviewed and cleaned up by independent reviewers before any human inspects it.

If you came from [Build a Change](build-a-change.md), you have already seen this in action because `bmad-agent-dev` includes a built-in review stage (`workflow.review` defaults to `medium`, with `none`, `low`, and `high` effort levels, plus an optional `workflow.review_model` override). Use `bmad-code-review` for independent reviews across three dedicated target modes: pull requests (`mode-pr.md`), code changes such as branches, commits, diffs, or `built`/`done` tickets (`mode-change.md`), and existing-code defect audits covering a service slice or full repository (`mode-audit.md`).

Keep the boundary clean across sibling skills:

- **Document, ticket, or plan prose review:** [`bmad-review`](../reference/skills-and-agents.md#bmad-review).
- **Agentic-readiness diagnosis** (competing conventions, `AGENTS.md` bloat, slow feedback loops): Winston (`bmad-agent-architect`) `agent-readiness` assessment.
- **`AGENTS.md` setup, refresh, or audit:** [`bmad-project-context`](../existing-codebases/set-and-maintain-project-context.md).
- **Existing-code defects, security, concurrency, and test gaps:** `bmad-code-review`.

## Run `bmad-code-review`

Start a fresh chat and invoke the skill with the target you want inspected: a pull request URL or number, commit, branch, commit range, diff file, current uncommitted changes, built ticket, or existing service directory / repository.

```text
run code review
```

```text
/bmad-code-review Review https://github.com/org/repo/pull/42
```

```text
/bmad-code-review Audit src/payments/ for security bugs, races, and missing tests
```

With no target named, `bmad-code-review` scans your ticket tree for stories awaiting review and lets you pick one. To link governing intent deterministically, it follows a **3-tier ticket resolution ladder**:

1. **Explicit link (authoritative):** `*-result.md` / `*-plan.md` frontmatter `ticket:`, a user-named ticket ref, PR/commit `Closes/Fixes/Implements`/`Ticket:` references, or linked tracker metadata.
2. **Verified branch token:** An issue key (`PROJ-123`) or `story-<slug>` extracted from the branch name and confirmed via `tickets.py find` or tracker lookup.
3. **Tagged semantic inference:** A candidate match from `tickets.py status` or open tracker issues — confirmed interactively, or labeled *inferred candidate intent* unattended without failing hard checks on an unconfirmed guess.

Without a ticket, spec, or result file, the skill automatically runs in **no-plan mode** (no confirmation prompt asking for a missing plan). On unambiguous targets (named PR, branch, commit, ticket, diff, or `slice` audit), it prints a compact 2-line staged summary and launches reviewers immediately — pausing beforehand only when confirming an unnamed current-branch fallback, a Tier-3 inferred ticket match, or multi-wave `campaign` scope.

Pass inline focus areas such as `"focus on auth edge cases"` or `"check SQL performance"`: the skill distills them into a neutral **`{focus_directive}`** sent to **all** active lenses (including cold hunters, where it can also activate `security-concurrency` or a dedicated focus subagent). Pass **`re-review`**, **`incremental`**, **`verify fixes`**, or **`since <sha>`** to parse any prior `## Code Review` block via `stage_review.py --prior-review-file`, verify prior open `[Review][Patch]` items closed cleanly, hunt delta changes, and skip re-raising settled `Defer`/`Rejected` entries on untouched lines.

## Cleanroom Checkouts and Deterministic Staging

Before launching reviewers, `bmad-code-review` runs its offline stdlib helper `scripts/stage_review.py` to separate `{project-root}` (your workspace holding `_bmad/`, `tickets.py`, receipts, and `deferred-work.md`) from `{review_root}` (the source tree reviewers inspect):

- **Automatic cleanroom `git worktree`:** When reviewing a PR, another branch, or a historical commit that differs from your active working tree, `stage_review.py` creates a temporary detached worktree with hooks disabled (`-c core.hooksPath=/dev/null`) so subagents read exact post-change files, callers, and tests without switching your branch or running untrusted repo hooks. Temporary cleanrooms are cleaned up automatically on exit unless you choose to keep one to apply fixes.
- **Head-line-numbered diffs:** Diffs are numbered in PR-Agent format (left column = head-file line number; `-` lines removed) so `file:line` citations and inline PR comments stay aligned.
- **Hosted pre-staged pass-through:** Cloud PR review workers (such as BMad Enterprise's review bot) can mount a read-only PR head checkout directly and supply a staged diff without spawning a nested worktree.
- **Untrusted-fork safety:** External fork PRs set `fork_untrusted = true`; `bmad-code-review` never auto-executes builds, tests, or repo hooks locally on untrusted forks, defaulting to a Markdown handoff brief instead.

## What a Run Does

Reviewers stay read-only, use zero finding quotas (an adequate change returns zero findings), and separate cold code reading from framing:

- **3-direction `N+2` dependency DAG traversal:** Cold passes read full enclosing functions, check git blame/history on removed guards and tricky modified lines, and trace contracts across upstream callers (`+1`) and outer route/UI/event/queue/DB consumers (`+2`), downstream callees (`+1`) and backing implementations/locks/errors (`+2`), and lateral sibling implementations.
- **Duplicate-logic and related-doc checks:** Reviewers search `{review_root}` when new helpers, parsers, queries, or components duplicate or slightly vary an existing utility that should be reused or extended. When commands, config keys, accepted values or limits, or public behavior change, they also check touched docs and grep `docs/`, `README*`, and `help/` for the affected identifier (even when one doc was already updated) to catch contradictions or forgotten updates without hunting unrelated legacy files.
- **Base-pinned hierarchical rules and 1-hop pointer following:** `stage_review.py` walks from the repo root into touched directories for `AGENTS.md`, `CLAUDE.md`, `REVIEW.md` (`Always check` / `Skip` / path rules), `CODING_STANDARDS.md`, `CONTRIBUTING.md`, `TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `SECURITY.md`, `GLOSSARY.md`, `.github/copilot-instructions.md`, `.github/agents/`, `.github/instructions/`, `.cursor/rules/`, `docs/adr/`, `.coderabbit.yaml`, and `greptile.json`. It then follows **1-hop relative links and backticked file pointers** inside `AGENTS.md`, `CLAUDE.md`, and `REVIEW.md` (skipping Tier 3 noise such as `README.md` and `CODEOWNERS`). Modified or deleted rule and linked files are materialized from `base_revision`, and newly added rule files in the diff are excluded as untrusted so a PR cannot weaken its own review rules.
- **Adversarial 3-state verification and completeness gate:** Before triage begins, `Checked:` footers are matched against every assigned cluster or manifest unit so skipped files are re-dispatched or surfaced as incomplete. Triage verifies every candidate — including test-gap proofs against live tests — as `CONFIRMED`, `PLAUSIBLE` (realistic runtime risk with its settling check), or `REFUTED` (quoting the disproving `file:line`), spawning deep-dive probes when deeper DAG tracing can settle high-impact risks.
- **Tautological test and spec-conflict checks:** Test-gap review rejects source-text, no-throw, snapshot-only, mock-only, formula-mirroring, schema-drifting mock, and non-discriminating inputs. Verified defects, security flaws, or ADR conflicts prescribed by the spec or ticket route to `decision-needed` labeled `[Spec conflict]` instead of being rejected.
- **Root-cause deduplication and routing:** Confirmed in-scope findings route to `patch` (one unambiguous fix), `decision-needed` (ambiguous intent or `[Spec conflict]`), or `defer` (out-of-scope pre-existing bugs or medium/high `PLAUSIBLE` risks).

Every run prints `> **Code review complete.**` followed by counts and the triaged summary in chat. On tracked result/plan runs, dated findings append under `## Code Review` (distinct from `bmad-agent-dev`'s `## Review` section). Every `defer` finding appends to `deferred-work.md` in your active initiative folder (or output folder when unset). `bmad-code-review` never changes a ticket's `status`.

## Effort Floors and Target Scale

Standalone `bmad-code-review` defines `low`, `medium` (default), and `high` (plus legacy `quick` → `medium` and `thorough` → `high` aliases) as **minimum isolation and rigor floors, not ceilings**: capable models and harnesses are explicitly authorized to shard clusters, add cross-cluster seam reviewers, and spawn domain specialists as target size and risk grow.

| Depth | Minimum isolation and rigor floor |
| --- | --- |
| `low` | Inline two-pass review (zero subagents, `+1` DAG neighbors) |
| `medium` (default) | Fresh-context two-pass reviewer subagent(s) scaled across clusters with full `N+2` DAG tracing and a cross-cluster seam check on large/audit targets |
| `high` | Parallel focused reviewers (`[[workflow.high_lenses]]`) — `enclosing-flow` (cold), `cross-file-history` (cold + late claims), adaptive `verification-gap`, isolated `intent-alignment`, `standards-and-context`, and adaptive `security-concurrency` (cold) plus cluster/seam scaling — recall-first 3-state verification, deep-dive probes on high-impact risks, and 1 bounded gap sweep |

Execution topology adapts automatically to target scale:

| Scale Tier | Trigger | Topology |
| --- | --- | --- |
| **Focused change** | `<= 6` files and `<= 400` changed lines | Perspectives run over the full diff + `N+2` DAG |
| **Sharded change** | `> 6` files or `> 400` changed lines | Parallel cluster reviewers + cross-cluster seam check + unified triage |
| **Slice audit** | Existing code (`<= 40` files and `<= 8,000` LOC) | Every file in `manifest.md` audited and checked off before synthesis |
| **Repo campaign** | Whole-repo / large audit (`> 40` files or `> 8,000` LOC) | Ranked waves (`90-day churn × LOC`) persisted to `campaign-manifest.md` for resumable sweeps (pair with `/goal` unattended) |

Both `bmad-agent-dev` and `bmad-code-review` share `[[workflow.review_levels]]`, `workflow.review_model`, and `workflow.extra_review_lenses`. Say `low`, `medium`, or `high` (or legacy `quick`/`thorough`) and optional `review_model=<target>` per run, or invoke `bmad-customize` to persist defaults.

## Customize Levels, Lenses, and Extra Checks

Customize `bmad-code-review` via `bmad-customize` (`_bmad/custom/bmad-code-review.toml`):

- Override built-in tiers in `[[workflow.review_levels]]` by `code`, disable with `prompt = ""`, or append custom levels (such as `xhigh`).
- Override, disable (`instruction = ""`), or append individual lenses in `[[workflow.medium_lenses]]` and `[[workflow.high_lenses]]` by `id` — each entry's `instruction` is an optional prompt that can launch a specialist subagent or run any external CLI reviewer or static analyzer (with optional `when` gates).
- Add team-specific rules or `file:` paths/globs to `workflow.extra_review_lenses` (applied to non-cold passes and the `high` gap sweep while keeping cold roles and descriptive `intent-alignment` clean).
- Pin explicit post-patch check commands in `workflow.verify_commands` (empty discovers repo checks automatically). Applied review patches stay uncommitted unless you or `on_complete` ask to commit.
- Set standing facts in `workflow.persistent_facts` and default model routing in `workflow.review_model`.

## Automatic Reviews and Patch Handling

Configure unattended pipelines (CI or PR review bots) via two settings:

1. Tell the skill not to ask questions (`non-interactive`, `auto`, `unattended`, `headless`, `-H`, `--headless`), or set `interactive = false` via `bmad-customize`.
2. Choose `fixes = "apply"` (default on active trees) or `fixes = "handoff"` (aliases: `no-code`, `read-only`, `report`, `report-only`, `just review`, `don't fix`, `don't edit`, `post to PR`). Ad-hoc inline `headless`/`-H`/`report` and PR runs default to `handoff` unless you explicitly ask to fix code or configure an auto-fixing pipeline.

On interactive PR reviews, `bmad-code-review` can also preview and post concise summary + head-line-numbered inline review comments via `gh pr review` / `gh api` (waiting for explicit approval before posting). On cross-branch cleanroom reviews and untrusted fork PRs, unattended runs emit a handoff brief rather than mutating the wrong branch or running untrusted code.

Customize `workflow.handoff_format` (for example structured JSON findings blocks), `workflow.handoff_delivery` (for example posting as a PR comment), and `workflow.on_complete` via `bmad-customize`.

## Why Does Review Take a Long Time?

- **Exhaustive on purpose:** `high` review treats a production defect as far costlier than extra model compute. Lower depth to `medium` or `low`, or run `high` asynchronously on PRs.
- **Bloated rules or huge files:** Oversized `AGENTS.md` / `REVIEW.md` files and giant modules burn reviewer context. Keep `AGENTS.md` lean with `bmad-project-context` and shard large specs with `bmad-shard-pro`.
- **Platform subagent limits:** When a host serializes or lacks subagents, parallel reviews slow down and lose isolation.

## Why Use This Alongside Built-In `/code-review` Commands?

Generic single-pass commands skip triage, cleanroom isolation, base-pinned rule checking, `N+2` DAG tracing, and live-test verification. If a platform command catches valuable extra issues on your repo, plug it into `[[workflow.medium_lenses]]` or `[[workflow.high_lenses]]`, `workflow.extra_review_lenses`, or a custom `[[workflow.review_levels]]` tier via `bmad-customize`.
