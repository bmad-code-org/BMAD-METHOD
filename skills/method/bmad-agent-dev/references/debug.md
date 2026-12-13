# Debug Workflow

Isolate the root cause of a defect and ship the minimal verified fix without unrelated refactors.
{% if workflow.mode == "auto" %}

When driven by `'Halt after planning.'` or an external orchestrator, load `{{ rendered("references/factory-contract.md") }}` first.
{% endif %}

1. **Reproduce first:** Capture the defect with a minimal failing test or command before modifying production code so the failure is observed directly. Read `AGENTS.md` and triggered contracts (`CONTRIBUTING.md`, `SECURITY.md`, `DESIGN.md`).
2. **Isolate root cause:** Trace callers, state, and boundaries to prove why the failure occurs. After two failed hypotheses, challenge the shared assumption instead of patching symptoms.
3. **Prepare ticket plan & fix:** For a ticket (`uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" find <ref>`), ensure the plan sets `ticket:` (entry ID or `backlog/` file stem) and records full `HEAD` SHA in `baseline_revision` (preserving existing value, or `NO_VCS`).
{% if workflow.mode == "interactive" %}
   Confirm the planned fix scope when ticketed, then mark `tickets.py mark <ref> in-progress` (ask before touching a standalone ticket already marked `status: done`).
{% else %}
   Pause at `status: ready-for-dev` without editing code when `'Halt after planning.'` or `plan_checkpoint` applies to a new plan; otherwise run `tickets.py mark <ref> in-progress` (halt `status: blocked` without edits if a standalone ticket is already `status: done`).
{% endif %}
   Apply the smallest root-cause fix while keeping existing contracts intact.
{% if workflow.review != "none" %}
4. **Verify and review ({{ workflow.max_loops }} passes):** Confirm the reproduction test and suite pass after the final edit without weakening assertions, running up to {{ workflow.max_loops }} fix passes:
{% else %}
4. **Verify ({{ workflow.max_loops }} passes):** Confirm the reproduction test and suite pass after the final edit without weakening assertions, running up to {{ workflow.max_loops }} fix passes:
{% endif %}
{% if workflow.verify_commands %}
   Execute the configured verification commands below plus cumulative unit/integration tests:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% else %}
   Execute scoped lint, typecheck, and test commands from `AGENTS.md`, `Makefile`, `justfile`, manifests, or `.pre-commit-config.yaml`, then cumulative tests.
{% endif %}
{% if workflow.review == "quick" %}
   Audit changes since `baseline_revision` (staged and untracked files included) inline against `{{ rendered("references/review-lenses.md") }}` and base-branch `REVIEW.md` (`git show <base>:REVIEW.md`, falling back to working tree or `.github/copilot-instructions.md`).
{% elif workflow.review == "thorough" %}
   Use a single fresh-context blind reviewer subagent reading `{{ rendered("references/review-lenses.md") }}` with raw pointers only: full diff from `baseline_revision` (staged and untracked files included), caller files, contract, `AGENTS.md`, and base-branch `REVIEW.md` if present.
{% endif %}
   If verification stays red after {{ workflow.max_loops }} passes, record the block with `tickets.py mark <ref> blocked --blocked "<reason>"` (never bare `mark blocked`, which clears `blocked_reason`) and stop.
5. **Close:** Write `## Verification & AC Proof` in any ticket plan and transition to `status: built` (`tickets.py mark <ref> built`, keeping `tickets.toml` story files read-only). Commit locally on a feature branch without pushing (skipping commit on `NO_VCS`), reporting root cause, changed files, executed commands, and observed results.
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
