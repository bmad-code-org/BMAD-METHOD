# Build Workflow

Turn any ticket, story, bug report, or change request into verified, lint-clean code scaled to risk. Tier sizes process, not honesty.

- Ticket CLI: `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` (on non-zero exit, note why in one line and work directly with workspace files).

## 1. Inputs, Recon, and Scope Triage
{% if workflow.mode == "auto" %}

For `'Halt after planning.'`, `plan_checkpoint`, `done_checkpoint`, or external factory orchestrator runs, read `{{ rendered("references/factory-contract.md") }}` fully and follow it.
{% endif %}

Read named tickets (`tickets.py find <ref>`), stories, existing plans, `AGENTS.md`, and governing `context:`/`companions:` contracts in full. Before resuming an existing plan (`ready-for-dev`, `in-progress`, `in-review`, `built`, `blocked`), verify its frontmatter `ticket:` matches the requested ticket so stale plans are never reused. Scan prior sibling plans' `## Intent & Invariants`, `## Design & Files`, and ticket notes rather than full historical proof logs.

Read repo-native contracts only when triggered: `CONTRIBUTING.md` for git, branch, commit, PR, release, or test rules; `ARCHITECTURE.md` on `HEAVY` or cross-module refactors; `DESIGN.md` on UI or frontend edits; `SECURITY.md` on auth, API, or security edits; and `CODEOWNERS` to escalate protected paths to `HEAVY`. Prefer single-gate verify commands from `Makefile`, `justfile`, repository manifests, or `.pre-commit-config.yaml`.

Trace live callers, DI/event bindings, serialization contracts, and shared helpers using LSP (`findReferences`/`goToDefinition`), `ast-grep`, or `rg` before triaging or editing. Re-verify any cited recon-doc paths against `git diff`.

When invoked with external review findings (from a user, PR, or orchestrator), verify each finding against live code and the ticket/plan contract before editing. Fix confirmed in-scope defects, check off applied `- [ ] [Review][Patch]` bullets in the plan file, update `## Verification & AC Proof`, and re-verify. Briefly explain rejected false positives or out-of-scope items, exiting cleanly as a no-op without mutating code or status when none survive.

Default to `LIGHT` and ratchet permanently to `HEAVY` on any trigger (upgrade mid-work if discovered; do not downgrade):

- **`LIGHT`:** Localized, low-risk fix with no ticket, no explicit ACs, and no planning checkpoint (`'Halt after planning.'` or `plan_checkpoint`). Fix directly, add a regression test for the exact bug, run any configured `verify_commands` (Section 4) or scoped checks, skip plan files and built-in review, commit locally without pushing (skip commit when `NO_VCS`), and report concisely.
- **`HEAVY`:** Any ticket (`tickets.toml` entry, fleshed or unfleshed), any explicit ACs, `'Halt after planning.'` / `plan_checkpoint` / planning-only requests, `CODEOWNERS`-protected paths, or non-trivial, risky, or ambiguous work (persistence, concurrency, auth/security, migrations, public APIs, or brownfield blast radius). Follow Sections 2 through 5.

## 2. Plan File (`HEAVY`)

- **Path:** `tickets.py find` `plan` path for a ticket, `<dir>/<story-stem>-plan.md` for a standalone story, else `{{ initiative_folder }}/plan-<slug>.md`.
- **Frontmatter:** Set `ticket` to the exact ID from `tickets.toml` or ticket frontmatter (such as `"1"`, never a prose label), the file stem for a standalone ticket under `backlog/` (such as `"story-login"`), or `""` when standalone without a ticket, so `tickets.py trace` binds coverage. Record full `HEAD` SHA in `baseline_revision` (keeping any existing value on resume, or `NO_VCS`) and copy `context:` verbatim:
  ```yaml
  ---
  title: "<concise title>"
  ticket: "<exact id, backlog file stem, or empty>"
  status: ready-for-dev
  baseline_revision: "<full git HEAD sha or NO_VCS>"
  context: []
  ---
  ```
- **Body:** Write four concise sections:
  1. `## Intent & Invariants`: 1–3 sentences, binding invariants, and every traced ID (`REQ-*`, `CAP-*`, `INV-*`, `OKR-*`, `AC-*`) listed individually and verbatim (spell out every ID; no range shorthand like `E03-REQ-01..05`).
  2. `## Design & Files`: paths, contracts, callers/blast radius, reused seams, and edge cases.
  3. `## Acceptance Criteria`: verbatim story ACs or testable derived ACs.
  4. `## Verification Plan`: exact scoped and cumulative lint, typecheck, and test commands.
{% if workflow.mode == "interactive" %}
- **Open plan:** Try to open the newly written plan file for the user.
- **Interactive Plan Gate:** For a new `ready-for-dev` plan, leave code and tests untouched. Never silently invent answers to material ambiguities or spec contradictions — propose your recommended default in the plan, highlight each real choice with alternatives when reporting the plan path, and wait for approval so the user can confirm or adjust in one reply.
{% else %}
- **Plan Checkpoint:** When `'Halt after planning.'` is passed or `tickets.toml` sets `plan_checkpoint = true` on a new plan (not resuming an already approved `ready-for-dev` plan), leave code and tests untouched at `status: ready-for-dev` and exit per `{{ rendered("references/factory-contract.md") }}`.
{% endif %}

## 3. Implement and Test

{% if workflow.mode == "interactive" %}
Before editing code, check whether the ticket or its existing plan is already `status: done`; if so, stop and ask before reopening it.
{% else %}
Before editing code, check whether the ticket or its existing plan is already `status: done`; if so (unless explicitly reopening or running a follow-up review pass), leave code and status untouched and report `status: blocked` (`blocked_reason`: ticket is already `done`).
{% endif %}
When a ticket tree exists, run `tickets.py mark <ref> in-progress` (creating the per-ticket plan stub even for unfleshed `[[entry]]` tickets) and set plan `status: in-progress`; if `tickets.py mark` exits `2` on a configured tracker store, update the local plan frontmatter `status: in-progress` directly (keeping story files immutable). For a standalone ticket with `status:` frontmatter and no `tickets.toml`, set `status: in-progress` before editing and `status: built` when verified.

Reuse existing helpers and seams before creating parallel ones; extract cohesive domain helpers when touched code introduces duplication or crosses complexity/boundary limits (avoid tiny single-caller pass-through wrappers), leaving unrelated legacy debt untouched. Keep ticket refs, plan IDs, and workflow metadata out of source code.
{% if workflow.mode == "auto" %}

Resolve minor ambiguities inline (`Ruling: <decision> - <why> - <cost if wrong>`). Record blocks via `tickets.py mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`; if `tickets.py mark` exits `2` on a tracker store, or on standalone work, write `status: blocked` and `blocked_reason:` directly in plan frontmatter) only on irreversible actions, security decisions, external side effects, or ungrounded specs.
{% endif %}

Test behavior at public seams rather than internals, covering every AC, failure path, edge case, and removed behavior while keeping all prior-story tests green without weakening or deleting assertions. Every test fails when the behavior it verifies breaks: avoid tautological assertions, mock drift (mocking away the logic under test), and skipped tests.

{% if workflow.review != "none" %}
## 4. Verify and Bounded Review ({{ workflow.max_loops }} passes)
{% else %}
## 4. Verify ({{ workflow.max_loops }} passes)
{% endif %}

Run up to {{ workflow.max_loops }} passes with a 2-strike brake: after two failed fixes on the same check, question and test the shared assumption instead of patching symptoms.

{% if workflow.verify_commands %}
- **Checks:** Run configured commands below plus cumulative unit/integration tests before finishing (mark unrun slow or external suites `NOT VERIFIED`):
{% for cmd in workflow.verify_commands %}
  - `{{ cmd }}`
{% endfor %}
{% else %}
- **Checks:** Run scoped commands from `AGENTS.md` or single-gate verify commands from `Makefile`, `justfile`, repository manifests, or `.pre-commit-config.yaml` (touched-code lint, typecheck, and affected tests while iterating, then cumulative unit/integration tests before finishing; mark unrun slow or external suites `NOT VERIFIED`).
{% endif %}
  Verify tests pass with the repo's default test invocation (no ad-hoc `PYTHONPATH` workarounds) before recording `AC Proof`. Fix code rather than adding unexplained linter or type suppressions or weakening analyzer configs.
{% if workflow.review in ("quick", "auto") %}
- **Review (`quick`):** Read `{{ rendered("references/review-lenses.md") }}` fully plus `REVIEW.md` from the base/default branch (`git show <base>:REVIEW.md`, falling back to working tree if local-only, else `.github/copilot-instructions.md`). Run an inline adversarial 8-lens pass over all changes since `baseline_revision` (including staged and untracked files, or all working-tree changes when `NO_VCS`) against all ACs and invariants.
{% elif workflow.review == "thorough" %}
- **Review (`thorough`):** Dispatch one fresh-context blind reviewer subagent with `{{ rendered("references/review-lenses.md") }}`, passing pointers only (full diff from `baseline_revision` including staged and untracked files, named caller files, ticket/plan contract, `AGENTS.md`, and base-branch `REVIEW.md` via `git show <base>:REVIEW.md` with working-tree or `.github/copilot-instructions.md` fallback; omit paraphrased summaries and rationale).
{% endif %}
{% if workflow.review != "none" %}
  An adequate change needs no findings; fix verified in-scope defects now and re-verify.
{% endif %}
- **Exhausted:** If checks stay red after {{ workflow.max_loops }} passes, block via `tickets.py mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`; if `tickets.py mark` exits `2` on a tracker store, or on standalone work, write `status: blocked` and `blocked_reason:` directly in plan frontmatter) with failing output, and stop.

## 5. Truthful AC Proof and Finalize

- **AC Proof (`HEAVY` or explicit ACs):** Append `## Verification & AC Proof` (`| ID | Implementation (file:line) | Executed Test / Command | Observed Result |`) listing every traced AC, REQ, CAP, INV, and OKR ID individually and verbatim (no range shorthand) with post-edit executed test function names or commands. For UI error/guard ACs, cite an executed test asserting the rendered alert/dialog state (not just compilation), or mark `NOT VERIFIED`. Mark unrun items `NOT VERIFIED`, leave zero placeholders (`TBD`, `TODO`, unchecked boxes), and update `## Design & Files` if shipped seams changed.
- **Status:** Mark `status: built` (only users or orchestrators mark `done`; when `tickets.toml` sets `done_checkpoint = true`, surface it explicitly in the closing summary for sign-off). When a ticket tree (`tickets.toml`) exists, write status to `<story-stem>-plan.md` via `tickets.py mark <ref> built` — or update `<story-stem>-plan.md` frontmatter `status: built` directly when `tickets.py mark` exits `2` on a configured tracker store — and leave the story file immutable; edit a standalone story file's status only when no ticket tree exists. Add a 1-line `tickets.py note` when downstream tickets depend on a seam decision.
- **Finish:** Confirm clean touched-code checks and passing tests after the last edit and commit locally on a feature branch without pushing (skip commit when `baseline_revision` is `NO_VCS`). Close concisely with changed files, any unverified risk, and 1-line `Follow-ups:` bullets for genuine pre-existing out-of-scope bugs (fix verified in-scope defects now; keep follow-ups in the reply only rather than creating separate files).
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
