# Debug Workflow

Isolate the root cause of a defect and ship the smallest verified fix without unrelated refactors.
{% if workflow.mode == "auto" %}

When driven by `'Halt after planning.'` or an orchestrator, load `{{ rendered("references/factory-contract.md") }}` first.
{% endif %}

- **Ticket status (when ticketed):** `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` (`find`, `mark <ref> in-progress|built`, `mark <ref> blocked --blocked "<reason>"`). On exit `2` or without `tickets.toml`, update plan or standalone story frontmatter and keep `tickets.toml` story files read-only.

1. **Reproduce first:** Observe the failure with a read-only command before modifying code or test files (write the regression test only after any plan checkpoint or approval). Read `AGENTS.md` and relevant repo docs (`CONTRIBUTING.md`, `SECURITY.md`, `DESIGN.md`).
2. **Isolate root cause:** Trace live code, callers, and state to prove why the failure occurs. After two failed hypotheses, challenge the shared assumption instead of patching symptoms.
3. **Plan & fix:** Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`) and `mode: {{ workflow.mode }}` before editing, preserving any existing `baseline_revision` on a resumed ticket plan (`ticket:` set to entry ID or `backlog/` stem).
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
   Discover and run the repo's check, lint, type, and test commands from `AGENTS.md` or repository config, then the full test suite.
{% if workflow.verify_commands %}
   Always include these configured commands:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% endif %}
{% if workflow.review == "quick" %}
   Audit changes since `baseline_revision` (staged, unstaged, untracked) inline with `{{ rendered("references/review-lenses.md") }}` and base-branch `REVIEW.md` (`git show <base>:REVIEW.md`, falling back to working tree or `.github/copilot-instructions.md`). Fix confirmed in-scope findings and re-verify.
{% elif workflow.review in ("thorough", "cross-model") %}
   Dispatch a fresh blind reviewer subagent without reading `{{ rendered("references/review-lenses.md") }}` here or summarizing your work. Give it only pointers: `{{ rendered("references/review-lenses.md") }}`, the diff since `baseline_revision` (including untracked files), relevant caller files, the contract, repo standards (`AGENTS.md`, `REVIEW.md`), and raw test output. Tell it not to invoke review skills. Fix confirmed in-scope findings and re-verify.
{% if workflow.review == "cross-model" %}
   Dispatch the reviewer on a second model family when the host supports model selection (otherwise use the default model and note the fallback).
{% endif %}
{% endif %}
{% if workflow.review != "none" %}
   If checks stay red or confirmed review findings remain unresolved after {{ workflow.max_loops }} passes, mark `blocked` with failing output or open findings and stop.
{% else %}
   If checks stay red after {{ workflow.max_loops }} passes, mark `blocked` with failing output and stop.
{% endif %}
{% if workflow.commit == "local" %}
5. **Close:** Before appending `## Verification & AC Proof` to any ticket plan, ensure its frontmatter carries `baseline_revision` and verbatim ticket `context:`. Mark `status: built`, commit locally without pushing (skip on `NO_VCS`), and report root cause, changed files, executed commands, and observed results.
{% else %}
5. **Close:** Before appending `## Verification & AC Proof` to any ticket plan, ensure its frontmatter carries `baseline_revision` and verbatim ticket `context:`. Mark `status: built`, leave verified changes uncommitted in the working tree, and report root cause, changed files, executed commands, and observed results.
{% endif %}
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
