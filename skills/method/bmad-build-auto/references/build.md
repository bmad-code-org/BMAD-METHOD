# Build Workflow

Turn a ticket, bug report, or change request into verified code with process scaled to risk. Use bash and whatever repository or host tools fit the job — inspect the codebase and choose the best tooling yourself rather than assuming specific tools exist.

- **Ticket CLI** (when a ticket tree exists): `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`. Always pass `--blocked "<reason>"` with `mark <ref> blocked` (omitting it clears `blocked_reason`). If `mark` exits `2` (external tracker) or no ticket tree exists, update local plan frontmatter directly — or standalone story frontmatter when there is no `tickets.toml` — and never edit `tickets.toml` story files for status. On other non-zero exits, note why and work directly with workspace files.

## 1. Recon and Scope
{% if workflow.mode == "auto" %}

For `'Halt after planning.'`, `plan_checkpoint`, `done_checkpoint`, or factory orchestrator runs, read `{{ rendered("references/factory-contract.md") }}` fully and follow it.
{% endif %}

Read named tickets (`tickets.py find <ref>`), stories, existing plans, `AGENTS.md`, governing `context:`/`companions:` files, and relevant repo docs (`CONTRIBUTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `SECURITY.md`, `CODEOWNERS`) in full. When resuming a plan, confirm its frontmatter `ticket:` matches the requested ticket. For multi-ticket context, skim sibling plan designs and ticket notes rather than old proof logs.

Inspect live code, callers, and existing seams before planning or editing — trust live files over doc citations.

When addressing external review findings, verify each against live code and the contract first: fix confirmed in-scope defects, check off applied `[Review][Patch]` items in the plan, re-verify, and note rejected false positives (exit as a no-op if none survive).

Start at `LIGHT` and escalate to `HEAVY` on any trigger (never downgrade):

- **`LIGHT`:** Small, low-risk, unticketed fix with no explicit ACs. Fix directly, add a regression test, run checks (Section 4), skip planning and built-in review, commit locally without pushing (skip if `NO_VCS`), and report concisely.
{% if workflow.mode == "auto" %}
- **`HEAVY`:** Any ticket, explicit ACs, planning-only request, `'Halt after planning.'` / `plan_checkpoint`, `CODEOWNERS`-protected path, or non-trivial, risky (persistence, concurrency, auth/security, migrations, public APIs, CI/test-harness or review-policy edits, brownfield blast radius, one-way doors, or invariants the type checker cannot verify), or ambiguous work. Follow Sections 2–5.
{% else %}
- **`HEAVY`:** Any ticket, explicit ACs, planning-only request, `CODEOWNERS`-protected path, or non-trivial, risky (persistence, concurrency, auth/security, migrations, public APIs, CI/test-harness or review-policy edits, brownfield blast radius, one-way doors, or invariants the type checker cannot verify), or ambiguous work. Follow Sections 2–5.
{% endif %}

## 2. Plan File (`HEAVY`)

- **Path:** `tickets.py find` `plan` path for a ticket, `<dir>/<story-stem>-plan.md` for a standalone story, else `{{ initiative_folder }}/plan-<slug>.md`.
- **Frontmatter:** Set `ticket` to the exact entry ID, `backlog/` file stem, or `""` so `tickets.py trace` binds coverage; record full `HEAD` SHA in `baseline_revision` (keep existing value on resume, or `NO_VCS`); copy `context:` verbatim:
  ```yaml
  ---
  title: "<concise title>"
  ticket: "<exact id, backlog file stem, or empty>"
  status: ready-for-dev
{% if workflow.mode == "auto" %}
  mode: auto
{% endif %}
  baseline_revision: "<full git HEAD sha or NO_VCS>"
  context: []
  ---
  ```
- **Body:** When a refined story already supplies Intent, Invariants, ACs, and a Verification table, keep the plan thin (traced IDs, touched files/seams, and verification commands) without duplicating story prose. Otherwise write four concise sections:
  1. `## Intent & Invariants`: 1–3 sentences, binding invariants, `Must not change` boundaries, and every traced ID (`REQ-*`, `CAP-*`, `INV-*`, `OKR-*`, `AC-*`) listed individually and verbatim (no range shorthand like `E03-REQ-01..05`). When behavior has non-trivial inputs, boundaries, or errors, add a compact contract-only `I/O & Edge-Case Matrix` (`| ID | Scenario | Input / State | Expected Output | Error Handling |`) without inventing unrequested guards or narrowing specified behavior.
  2. `## Design & Files`: touched files, key contracts and callers, and edge cases.
  3. `## Acceptance Criteria`: verbatim or derived testable ACs.
  4. `## Verification Plan`: exact check and test commands.
{% if workflow.mode == "interactive" %}
- **Open plan:** Try to open the newly written plan file for the user.
- **Interactive Plan Gate:** For a new `ready-for-dev` plan, pause before editing code or tests and report the plan path. Never silently invent answers to material ambiguities or spec contradictions: if the core goal is unclear, ask one open question first; otherwise batch independent owner-decisions as numbered concrete proposals with affirmative defaults (so `yes` accepts) and alternatives, check converses on `only when` rules, and do not accept hedged approvals on high-blast-radius defaults.
{% else %}
- **Plan Checkpoint:** When `'Halt after planning.'` is passed or `tickets.toml` sets `plan_checkpoint = true` on a new plan (not a resumed `ready-for-dev` plan), leave code and tests untouched at `status: ready-for-dev` and exit per `{{ rendered("references/factory-contract.md") }}`.
{% endif %}

## 3. Implement and Test

{% if workflow.mode == "interactive" %}
If the ticket or its plan is already `status: done`, stop and ask before reopening it.
{% else %}
If the ticket or its plan is already `status: done` (unless explicitly reopening or running a follow-up review pass), leave code and status untouched and report `status: blocked` (`blocked_reason`: ticket is already `done`).
{% endif %}
Mark `in-progress` via `tickets.py mark <ref> in-progress` (or the frontmatter fallback above) before editing.

Reuse existing code, leave unrelated code untouched, and keep ticket IDs, plan refs, and workflow metadata out of source code.
{% if workflow.mode == "auto" %}

Record minor judgment calls inline (`Ruling: <decision> - <why> - <cost if wrong>`). Mark `blocked` only for irreversible actions, security decisions, external side effects, or ungrounded specs.
{% endif %}

Test every AC, failure path, and edge case through public behavior. Derive expected values and mocks from the contract rather than mirroring the implementation; when a test disagrees with the contract or I/O matrix, fix the code, not the assertion. Keep existing tests green without weakening, skipping, or deleting assertions, and do not mock away the logic under test.

{% if workflow.review != "none" %}
## 4. Verify and Review ({{ workflow.max_loops }} passes)
{% else %}
## 4. Verify ({{ workflow.max_loops }} passes)
{% endif %}

Run up to {{ workflow.max_loops }} passes; if two fixes fail on the same check, stop patching symptoms and re-examine your root assumption.

{% if workflow.verify_commands %}
- **Checks:** Run these commands plus the full test suite before finishing (mark unrun slow/external suites `NOT VERIFIED`):
{% for cmd in workflow.verify_commands %}
  - `{{ cmd }}`
{% endfor %}
{% else %}
- **Checks:** Discover and run the repo's own check, lint, type, and test commands from `AGENTS.md` or repository config (scoped while iterating, full suite before finishing; mark unrun slow/external suites `NOT VERIFIED`).
{% endif %}
  Tests must pass under the repo's standard invocation (no ad-hoc environment workarounds). Fix root causes instead of adding unexplained suppressions or weakening analyzer configs.
- **Simplify:** Review your code diff for dead code, leftovers from earlier attempts, code that only made sense earlier in the change, duplicated logic to share, or shortcuts taken; simplify what you find and re-run checks before review.
{% if workflow.review in ("quick", "auto") %}
- **Review (`quick`):** Read `{{ rendered("references/review-lenses.md") }}` fully plus base-branch `REVIEW.md` (`git show <base>:REVIEW.md`, falling back to working tree or `.github/copilot-instructions.md`). Run an inline review over all changes since `baseline_revision` (staged, unstaged, and untracked; all working-tree changes if `NO_VCS`) against the contract and lenses.
{% elif workflow.review == "thorough" %}
- **Review (`thorough`):** Dispatch one blind reviewer subagent in a fresh context window without reading `{{ rendered("references/review-lenses.md") }}` in this session or paraphrasing the diff or contract. Instruct it not to invoke review skills or spawn subagents, and pass pointers only: `{{ rendered("references/review-lenses.md") }}`, the diff since `baseline_revision` (staged and untracked), named caller files, ticket or plan contract, `AGENTS.md`, base-branch `REVIEW.md`, and raw test command exit/tail output. If subagents are unavailable, run inline and label the review `inline fallback (not isolated)`.
{% endif %}
{% if workflow.review != "none" %}
- **Triage:** Account for every finding — fix verified in-scope defects (checking sibling sites in the diff for the same bug class) or record a 1-line pushback with code refutation in the plan and reply; never drop a finding silently. Verify each independently against live code (never dismiss B by similarity to prior false positive A or an unrelated true fact; refute only with a mitigation you read), grading by single-occurrence harm rather than rarity or fix cost.
- **Follow-up passes:** Scope re-reviews to fix commits, pass unchanged pushbacks (`already decided; leave out`, matched by file and issue class), verify attempted fixes resolved the underlying defect, and escalate if all high/medium findings are pushed back or passes do not converge.
{% endif %}
- **Exhausted:** If checks remain red after {{ workflow.max_loops }} passes, mark `blocked` with the failing output and stop.

## 5. AC Proof and Finalize

- **AC Proof (`HEAVY` or explicit ACs):** Append `## Verification & AC Proof` (`| ID | Implementation (file:line) | Executed Test / Command | Observed Result |`) listing every traced AC, REQ, CAP, INV, and OKR ID individually and verbatim (no range shorthand). Cite post-edit executed tests proving observed behavior (not just compilation) — and for UI error, empty, or guard criteria, cite an executed test or distinct rendered non-default state — mark anything unrun `NOT VERIFIED`, leave zero placeholders (`TBD`, `TODO`, unchecked boxes), and update `## Design & Files` if shipped seams changed.
{% if workflow.review != "none" %}
- **Review Record (`HEAVY`):** Append `## Review` recording review mode, verdict, and any 1-line pushbacks.
{% endif %}
- **Status:** Mark `status: built` (only users or orchestrators mark `done`; if `done_checkpoint = true`, flag it for sign-off). Add a 1-line `tickets.py note` when downstream tickets need a seam decision.
- **Finish:** Once the last edit passes verification, commit locally without pushing (skip if `NO_VCS`). Reply concisely with changed files, neutral split diff stats (`prod +N/-M | tests +N/-M`), executed commands/results, any unverified risk or review pushbacks, and 1-line `Follow-ups:` for pre-existing out-of-scope bugs (in the reply only, no extra files).
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
