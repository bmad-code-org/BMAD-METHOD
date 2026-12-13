# Refactor Workflow

Improve internal code structure without altering externally observable behavior.
{% if workflow.mode == "auto" %}

For `'Halt after planning.'` or orchestrator runs, read `{{ rendered("references/factory-contract.md") }}` fully and follow it.
{% endif %}

1. **Check working tree & ticket baseline:** Read `AGENTS.md`, `ARCHITECTURE.md` (when present), and `CONTRIBUTING.md` (for git/test rules).
{% if workflow.mode == "interactive" %}
   Confirm git status is clean; if uncommitted edits exist, surface them and ask before mixing them with the refactor.
{% else %}
   Confirm git status is clean; if unrelated uncommitted edits exist, halt with `status: blocked` and `blocked_reason` rather than mixing changes.
{% endif %}
   Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`) before editing so the review step has an exact diff boundary. When working from a ticket (`uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" find <ref>`), ensure the plan file carries `ticket:` (entry ID or `backlog/` file stem) and `baseline_revision` (preserving any existing value).
{% if workflow.mode == "interactive" %}
   Confirm scope before editing; if the ticket or its plan is already `status: done`, stop and ask before reopening. Then run `tickets.py mark <ref> in-progress` (if `tickets.py mark` exits `2` on a configured tracker store, or on a standalone ticket without `tickets.toml`, update local plan/story frontmatter `status: in-progress` directly, keeping `tickets.toml` story files immutable).
{% else %}
   If `'Halt after planning.'` or `plan_checkpoint` applies to a new plan, stop at `status: ready-for-dev` without editing code. If the ticket or its plan is already `status: done`, leave code untouched and report `status: blocked` (`blocked_reason`: ticket is already `done`); otherwise run `tickets.py mark <ref> in-progress` (if `tickets.py mark` exits `2` on a configured tracker store, or on a standalone ticket without `tickets.toml`, update local plan/story frontmatter `status: in-progress` directly, keeping `tickets.toml` story files immutable).
{% endif %}
2. **Establish green baseline:** Run affected lints and tests first.
{% if workflow.mode == "interactive" %}
   If the baseline is red, surface those failures and confirm before proceeding.
{% else %}
   If the baseline is red, block via `tickets.py mark <ref> blocked --blocked "<reason>"` (if `tickets.py mark` exits `2` on a tracker store, or on standalone work, write `status: blocked` and `blocked_reason:` directly in plan frontmatter) and stop.
{% endif %}
3. **Cover and refactor:** Add characterization tests where coverage is missing, then apply small behavior-preserving steps keeping public contracts intact.
{% if workflow.review != "none" %}
4. **Verify and review ({{ workflow.max_loops }} passes):** Iterate up to {{ workflow.max_loops }} passes with a 2-strike brake:
{% else %}
4. **Verify ({{ workflow.max_loops }} passes):** Iterate up to {{ workflow.max_loops }} passes with a 2-strike brake:
{% endif %}
{% if workflow.verify_commands %}
   Run these configured checks plus affected cumulative tests:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% else %}
   Run single-gate or scoped verify commands from `AGENTS.md`, `Makefile`, `justfile`, repository manifests, or `.pre-commit-config.yaml`, then cumulative tests.
{% endif %}
{% if workflow.review == "quick" %}
   Inspect all changes since `baseline_revision` (staged and untracked files included) inline using `{{ rendered("references/review-lenses.md") }}` and base-branch `REVIEW.md` (`git show <base>:REVIEW.md`, fallback working tree or `.github/copilot-instructions.md`).
{% elif workflow.review == "thorough" %}
   Dispatch one blind fresh-context reviewer subagent with `{{ rendered("references/review-lenses.md") }}`, passing pointers only (diff from `baseline_revision` including staged/untracked files, named callers, ticket/plan contract, `AGENTS.md`, and base-branch `REVIEW.md` if present).
{% endif %}
   If checks remain red after {{ workflow.max_loops }} passes, block via `tickets.py mark <ref> blocked --blocked "<reason>"` (omitting `--blocked` clears `blocked_reason`; if `tickets.py mark` exits `2` on a tracker store, or on standalone work, write `status: blocked` and `blocked_reason:` directly in plan frontmatter) and stop.
5. **Finalize:** Append `## Verification & AC Proof` to any ticket plan and mark `status: built` (`tickets.py mark <ref> built`, or update local plan frontmatter `status: built` directly when `tickets.py mark` exits `2` on a configured tracker store, leaving `tickets.toml` story files untouched). Commit locally without pushing (skip commit on `NO_VCS`) and report changed files, executed commands, and pass/fail evidence.
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
