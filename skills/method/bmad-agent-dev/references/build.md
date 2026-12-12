# Build Workflow

Turn any ticket, story, bug report, or change request into verified, lint-clean code scaled to risk. Tier sizes process, not honesty.

- Ticket CLI: `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` (on non-zero exit, note why in one line and work directly with workspace files).

## 1. Inputs, Recon, and Scope Triage

Read named tickets (`tickets.py find <ref>`), stories, existing plans, `AGENTS.md`, and governing `context:`/`companions:` contracts in full. Before resuming an existing plan (`in-progress`, `in-review`, `blocked`), verify its frontmatter `ticket:` matches the requested ticket so stale plans are never reused. Scan prior sibling plans' `## Intent & Invariants`, `## Design & Files`, and ticket notes rather than full historical proof logs.

Trace live callers, DI/event bindings, serialization contracts, and shared helpers using LSP (`findReferences`/`goToDefinition`), `ast-grep`, or `rg` before triaging or editing. Re-verify any cited recon-doc paths against `git diff`.

Default to `LIGHT` and ratchet permanently to `HEAVY` on any trigger (upgrade mid-work if discovered; do not downgrade):

- **`LIGHT`:** Localized, low-risk fix with no ticket and no explicit ACs. Fix directly, add a regression test for the exact bug, run scoped checks, commit locally without pushing, and report concisely. Skip plan files.
- **`HEAVY`:** Any ticket (`tickets.toml` entry, fleshed or unfleshed), any explicit ACs, or non-trivial, risky, or ambiguous work (persistence, concurrency, auth/security, migrations, public APIs, or brownfield blast radius). Follow Sections 2 through 5.

## 2. Plan File (`HEAVY`)

- **Path:** `tickets.py find` `plan` path for a ticket, `<dir>/<story-stem>-plan.md` for a standalone story, else `{{ initiative_folder }}/plan-<slug>.md`.
- **Frontmatter:** Set `ticket` to the exact ID from `tickets.toml` or ticket frontmatter (such as `"1"`, never a prose label), or `""` when standalone, so `tickets.py trace` binds coverage. Record full `HEAD` SHA in `baseline_revision` (keeping any existing value on resume, or `NO_VCS`) and copy `context:` verbatim:
  ```yaml
  ---
  title: "<concise title>"
  ticket: "<exact id, e.g. 1, or empty>"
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
- **Interactive Plan Gate:** For a new `ready-for-dev` plan, leave code and tests untouched, report the plan path and open decisions, and wait for approval.
{% if workflow.open_plan %}
  {{ workflow.open_plan }}
{% endif %}
{% else %}
- **Factory / Halt:** For `'Halt after planning.'` or factory orchestrator handoffs, read `{{ rendered("references/factory-contract.md") }}` fully and follow it.
{% endif %}

## 3. Implement and Test

Before editing code, run `tickets.py mark <ref> in-progress` whenever a ticket tree exists (creating the per-ticket plan stub even for unfleshed `[[entry]]` tickets) and set plan `status: in-progress`. Reuse existing helpers and seams before creating parallel ones; extract cohesive domain helpers when touched code introduces duplication or crosses complexity/boundary limits (avoid tiny single-caller pass-through wrappers), leaving unrelated legacy debt untouched.
{% if workflow.mode == "auto" %}

Resolve minor ambiguities inline (`Ruling: <decision> - <why> - <cost if wrong>`). Set `status: blocked` with `blocked_reason` only on irreversible actions, security decisions, external side effects, or ungrounded specs.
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
- **Checks:** Run scoped commands from `AGENTS.md` or repository manifests (touched-code lint, typecheck, and affected tests while iterating, then cumulative unit/integration tests before finishing; mark unrun slow or external suites `NOT VERIFIED`).
{% endif %}
  Verify tests pass with the repo's default test invocation (no ad-hoc `PYTHONPATH` workarounds) before recording `AC Proof`. Fix code rather than adding unexplained linter or type suppressions or weakening analyzer configs.
{% if workflow.stop_gate != "off" %}
  Repository `{{ workflow.stop_gate }}` stop-gate hooks (`{project-root}/_bmad/custom/hooks.toml`) verify ticket status, plan invariants, and verbatim AC proof at `Stop` across Claude Code, Antigravity, Codex, and Cursor.
{% endif %}
{% if workflow.review == "terse" %}
- **Review (`terse`):** Read `{{ rendered("references/review-lenses.md") }}` fully and inspect `git diff` inline against all ACs and invariants.
{% elif workflow.review == "fresh-context" %}
- **Review (`fresh-context`):** Dispatch one blind reviewer with `{{ rendered("references/review-lenses.md") }}`, passing pointers only (`git diff HEAD`, named caller files, and ticket/plan contract; omit paraphrased summaries and rationale).
{% elif workflow.review == "cross-model" %}
- **Review (`cross-model`):** Dispatch one blind cross-model reviewer (second model family when available, else fresh-context) with `{{ rendered("references/review-lenses.md") }}`, passing pointers only (`git diff HEAD`, named caller files, and ticket/plan contract; omit paraphrased summaries and rationale).
{% endif %}
{% if workflow.review != "none" %}
  An adequate change needs no findings; fix verified in-scope defects now and re-verify.
{% endif %}
- **Exhausted:** If checks stay red after {{ workflow.max_loops }} passes, set `status: blocked` with `blocked_reason` and failing output, and stop.

## 5. Truthful AC Proof and Finalize

- **AC Proof (`HEAVY` or explicit ACs):** Append `## Verification & AC Proof` (`| ID | Implementation (file:line) | Executed Test / Command | Observed Result |`) listing every traced AC, REQ, CAP, INV, and OKR ID individually and verbatim (no range shorthand) with post-edit executed test function names or commands. For UI error/guard ACs, cite an executed test asserting the rendered alert/dialog state (not just compilation), or mark `NOT VERIFIED`. Mark unrun items `NOT VERIFIED`, leave zero placeholders (`TBD`, `TODO`, unchecked boxes), and update `## Design & Files` if shipped seams changed.
- **Status:** Mark `status: built` (only users or orchestrators mark `done`). When a ticket tree (`tickets.toml`) exists, write status exclusively to `<story-stem>-plan.md` via `tickets.py mark <ref> built` and leave the story file immutable; edit a standalone story file's status only when no ticket tree exists. Add a 1-line `tickets.py note` when downstream tickets depend on a seam decision.
- **Finish:** Confirm clean touched-code checks and passing tests after the last edit and commit locally on a feature branch without pushing. Close concisely with changed files, any unverified risk, and 1-line `Follow-ups:` bullets for genuine pre-existing out-of-scope bugs (fix verified in-scope defects now; keep follow-ups in the reply only rather than creating separate files).
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
