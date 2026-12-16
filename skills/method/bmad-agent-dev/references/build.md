# Build Workflow

- **Tickets (when in a ticket tree):** `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`. Always pass `--blocked "<reason>"` with `mark <ref> blocked`. Never edit `tickets.toml` story files for status (on exit `2` or without a tree, update plan or standalone story frontmatter).

## 1. Recon and Scope
{% if workflow.mode == "auto" %}

For `'Halt after planning.'`, `plan_checkpoint`, `done_checkpoint`, or factory orchestrator runs, read `{{ rendered("references/factory-contract.md") }}` fully and follow it.
{% endif %}

Read the target ticket (via `tickets.py find <ref>`), story, or existing plan, any linked `context:`, `references:`, `companions:`, and `sources:` docs, `AGENTS.md`, and relevant repo docs (`CONTRIBUTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `SECURITY.md`, `CODEOWNERS`).

Inspect live code, callers, and existing seams before planning or editing — trust live files over doc citations.

For external review findings: verify each against live code and the contract first, fix confirmed in-scope defects, check off applied `[Review][Patch]` items, re-verify, and note false positives (exit as a no-op if none survive).

Start at `LIGHT` and escalate to `HEAVY` on any trigger (never downgrade):

- **`LIGHT`:** Small, low-risk, unticketed fix with no explicit ACs. Fix directly, add a regression test, run checks (Section 4), skip planning and review, and finish per Section 5.
- **`HEAVY`:** Any ticket, explicit ACs, planning-only request, `CODEOWNERS` path, or non-trivial, ambiguous, or risky change (security, persistence, concurrency, public APIs, or wide blast radius). Follow Sections 2–5.
{% if workflow.mode == "interactive" %}

If the ticket or its plan is already `status: done`, stop and ask before reopening it or modifying its plan.
{% else %}

If the ticket or its plan is already `status: done` (unless explicitly reopening or running a follow-up review pass), leave code, plan, and status untouched and report `status: blocked` (`blocked_reason`: ticket is already `done`).
{% endif %}

{% if workflow.plan == "always" or (workflow.plan == "interactive-only" and workflow.mode == "interactive") %}
## 2. Plan File (`HEAVY`)

- **Path:** `tickets.py find` `plan` path for a ticket, `<dir>/<story-stem>-plan.md` for a standalone story, else `{{ initiative_folder }}/plan-<slug>.md`.
- **Frontmatter** (only set `status: ready-for-dev` on a new plan; preserve existing `status` and `baseline_revision` on resume; copy `context:` verbatim):
  ```yaml
  ---
  title: "<concise title>"
  ticket: "<exact id, backlog file stem, or empty>"
  status: ready-for-dev
  mode: {{ workflow.mode }}
  review: {{ workflow.review }}
  baseline_revision: "<full git HEAD sha or NO_VCS>"
  context: []
  ---
  ```
- **Body:** If a refined story already supplies Intent, Invariants, ACs, and Verification, keep the plan thin (traced IDs, touched seams, verification commands). Otherwise write four concise sections:
  1. `## Intent & Invariants`: 1–3 sentences, binding invariants, `Must not change` boundaries, every traced ID verbatim (no range shorthand), and a compact `I/O & Edge-Case Matrix` (`| ID | Scenario | Input / State | Expected Output | Error Handling |`) for non-trivial inputs/errors without inventing unrequested behavior.
  2. `## Design & Files`: touched files, key contracts/callers, and edge cases.
  3. `## Acceptance Criteria`: verbatim or derived testable ACs.
  4. `## Verification Plan`: exact check and test commands.
{% else %}
## 2. Plan (`HEAVY`, in-context)

- **In-context plan:** Skip writing a new plan file unless resuming an existing plan, handling a planning-only request, or honoring a plan checkpoint (when writing a plan file for those cases, place it at `tickets.py find` `plan`, `<dir>/<story-stem>-plan.md`, or `{{ initiative_folder }}/plan-<slug>.md` with YAML frontmatter `title`, `ticket`, `status: ready-for-dev`, `mode: {{ workflow.mode }}`, `review: {{ workflow.review }}`, `baseline_revision`, `context: []` and sections for Intent & Invariants, Design & Files, Acceptance Criteria, and Verification Plan).
- **Baseline & scope:** Record full `HEAD` SHA as `baseline_revision` in session (or `NO_VCS`), and identify traced IDs, touched files/callers, `Must not change` boundaries, key edge cases, and verification commands before editing.
{% endif %}
{% if workflow.mode == "interactive" %}
- **Interactive Plan Gate:** Report the plan (try to open the plan file if one was written) and pause before editing code. Never guess on material ambiguities or spec contradictions: ask one open question if the core goal is unclear, or surface owner decisions in chat as numbered proposals with clear defaults.
{% else %}
- **Plan Checkpoint:** When `'Halt after planning.'` is passed or `tickets.toml` sets `plan_checkpoint = true` on a new plan, write the `status: ready-for-dev` plan file, leave code and tests untouched, and exit per `{{ rendered("references/factory-contract.md") }}`.
{% endif %}

## 3. Implement and Test

Mark ticketed work `in-progress` before editing.

Reuse existing code, leave unrelated code untouched, and keep ticket or plan metadata out of source code.
{% if workflow.mode == "auto" %}

Record minor judgment calls inline (`Ruling: <decision> - <why> - <cost if wrong>`). Mark `blocked` only for irreversible actions, security decisions, external side effects, or ungrounded specs.
{% endif %}

Test every AC, failure path, and edge case through public behavior, deriving assertions from the contract rather than mirroring the implementation (if a test disagrees with the contract, fix the code). Keep existing tests green without weakening, skipping, or deleting assertions, and do not mock away the logic under test.

## 4. Verify

- **Checks:** Discover and run the repo's lint, type, and test commands from `AGENTS.md` or repository config (scoped while iterating, full suite before finishing; mark unrun slow/external suites `NOT VERIFIED`). Tests must pass under the repo's standard invocation; fix root causes instead of adding suppressions or weakening analyzers.
{% if workflow.verify_commands %}
  Always include these configured commands:
{% for cmd in workflow.verify_commands %}
  - `{{ cmd }}`
{% endfor %}
{% endif %}
{% if workflow.review == "quick" %}
- **Review (`quick`):** Read `{{ rendered("references/review-lenses.md") }}` and base-branch `REVIEW.md` (or `.github/copilot-instructions.md`), and run an inline review over all changes since `baseline_revision` (including untracked files) against the contract and lenses. Fix confirmed in-scope bugs; briefly note any rejected false positives in your summary.
{% elif workflow.review in ("thorough", "cross-model") %}
- **Review (`{{ workflow.review }}`):** Dispatch a fresh blind reviewer subagent without reading `{{ rendered("references/review-lenses.md") }}` here or summarizing your work. Give it only pointers: `{{ rendered("references/review-lenses.md") }}`, the diff since `baseline_revision` (including untracked files), relevant caller files, the contract, repo standards (`AGENTS.md`, `REVIEW.md`), and raw test output. Tell it not to invoke review skills. Fix confirmed in-scope bugs; briefly note any rejected false positives in your summary.
{% if workflow.review == "cross-model" %}
  Dispatch the reviewer on a second model family when the host supports model selection (otherwise use the default model and note the fallback).
{% endif %}
{% endif %}
{% if workflow.review != "none" %}
- **Loop limit:** Repeat checks and review after fixes, up to {{ workflow.max_loops }} cycles; if issues remain, stop and report the failing output (marking any ticket `blocked`).
{% else %}
- **Loop limit:** Repeat checks after fixes, up to {{ workflow.max_loops }} cycles; if issues remain, stop and report the failing output (marking any ticket `blocked`).
{% endif %}

## 5. AC Proof and Finalize

{% if workflow.plan == "always" or (workflow.plan == "interactive-only" and workflow.mode == "interactive") %}
- **AC Proof (`HEAVY` or explicit ACs):** Append `## Verification & AC Proof` (`| ID | Implementation (file:line) | Executed Test / Command | Observed Result |`) listing every traced ID verbatim (no ranges) with post-edit test or UI-state evidence (mark unrun items `NOT VERIFIED`; zero placeholders), and update `## Design & Files` if seams changed.
{% else %}
- **AC Proof (`HEAVY` or explicit ACs):** Include a `Verification & AC Proof` table (`| ID | Implementation (file:line) | Executed Test / Command | Observed Result |`) in the closing reply (and append to an existing plan file only when it already has a body, leaving `tickets.py mark` frontmatter-only stubs bodyless) listing every traced ID verbatim (no ranges) with post-edit test or UI-state evidence (mark unrun items `NOT VERIFIED`).
{% endif %}
{% if workflow.review != "none" %}
- **Review Record (`HEAVY`):** Record review mode, verdict, and any 1-line pushbacks (in `## Review` when a full plan file exists, and in the closing reply).
{% endif %}
- **Status:** Mark `status: built` (only users or orchestrators mark `done`; if `done_checkpoint = true`, flag it for sign-off). Add a 1-line `tickets.py note` when downstream tickets need a seam decision.
{% if workflow.commit == "local" %}
- **Commit:** Once the last edit passes verification, commit locally without pushing (skip if `NO_VCS`).
{% else %}
- **Commit:** Leave verified changes uncommitted in the working tree (do not commit or push).
{% endif %}
- **Report:** Reply concisely with changed files, neutral split diff stats (`prod +N/-M | tests +N/-M`), executed commands/results, any unverified risk or pushbacks, and 1-line `Follow-ups:` for pre-existing out-of-scope bugs.
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
