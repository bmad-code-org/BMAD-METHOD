# Debug Workflow

Isolate the root cause of a defect and ship the smallest verified fix without unrelated refactors. Use bash and whatever repository or host tools fit the job.
{% if workflow.mode == "auto" %}

When driven by `'Halt after planning.'` or an orchestrator, load `{{ rendered("references/factory-contract.md") }}` first.
{% endif %}

- **Ticket status (when ticketed):** Use `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` (`find`, `mark <ref> in-progress|built`, `mark <ref> blocked --blocked "<reason>"` — omitting `--blocked` clears `blocked_reason`). If `mark` exits `2` (external tracker) or there is no `tickets.toml`, update plan or standalone story frontmatter directly and leave `tickets.toml` story files read-only.

1. **Reproduce first:** Observe the failure with a read-only command before modifying code or test files (write the regression test only after any plan checkpoint or approval). Read `AGENTS.md` and relevant repo docs (`CONTRIBUTING.md`, `SECURITY.md`, `DESIGN.md`).
2. **Isolate root cause:** Trace live code, callers, and state to prove why the failure occurs. After two failed hypotheses, challenge the shared assumption instead of patching symptoms.
3. **Plan & fix:** Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`) before editing, preserving any existing value on a resumed ticket plan (`ticket:` set to entry ID or `backlog/` stem).
{% if workflow.mode == "interactive" %}
   Confirm fix scope when ticketed; if the ticket or plan is already `status: done`, ask before reopening. Mark `in-progress` before editing.
{% else %}
   Pause at `status: ready-for-dev` without editing code or tests when `'Halt after planning.'` or `plan_checkpoint` applies to a new plan. If already `status: done`, leave code untouched and report `status: blocked` (`blocked_reason`: ticket is already `done`). Otherwise mark `in-progress`.
{% endif %}
   Write a failing regression test and apply the minimal root-cause fix without breaking existing contracts.
{% if workflow.review != "none" %}
4. **Verify and review ({{ workflow.max_loops }} passes):** Run up to {{ workflow.max_loops }} passes confirming the regression test and suite pass without weakening assertions:
{% else %}
4. **Verify ({{ workflow.max_loops }} passes):** Run up to {{ workflow.max_loops }} passes confirming the regression test and suite pass without weakening assertions:
{% endif %}
{% if workflow.verify_commands %}
   Run these configured commands plus the full test suite:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% else %}
   Discover and run the repo's check, lint, type, and test commands from `AGENTS.md` or repository config, then the full test suite.
{% endif %}
{% if workflow.review == "quick" %}
   Audit changes since `baseline_revision` (staged, unstaged, untracked) inline with `{{ rendered("references/review-lenses.md") }}` and base-branch `REVIEW.md` (`git show <base>:REVIEW.md`, falling back to working tree or `.github/copilot-instructions.md`).
{% elif workflow.review == "thorough" %}
   Use one fresh-context blind reviewer subagent with `{{ rendered("references/review-lenses.md") }}` and raw pointers only (diff from `baseline_revision` including staged/untracked, callers, contract, `AGENTS.md`, and base-branch `REVIEW.md` if present).
{% endif %}
   If checks stay red after {{ workflow.max_loops }} passes, mark `blocked` with failing output and stop.
5. **Close:** Write `## Verification & AC Proof` in any ticket plan and mark `status: built`. Commit locally without pushing (skip on `NO_VCS`), reporting root cause, changed files, executed commands, and observed results.
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
