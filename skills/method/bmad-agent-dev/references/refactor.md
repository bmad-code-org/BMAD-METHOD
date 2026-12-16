# Refactor Workflow

Improve internal structure without changing externally observable behavior.
{% if workflow.mode == "auto" %}

For `'Halt after planning.'` or orchestrator runs, read `{{ rendered("references/factory-contract.md") }}` fully and follow it.
{% endif %}

- **Tickets (when applicable):** `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` (`find`, `mark <ref> in-progress|built`, `mark <ref> blocked --blocked "<reason>"`). On exit `2` or without `tickets.toml`, update local plan or standalone story frontmatter; never edit `tickets.toml` story files for status.

1. **Baseline & scope:** Read `AGENTS.md` and relevant repo docs (`ARCHITECTURE.md`, `CONTRIBUTING.md`).
{% if workflow.mode == "interactive" %}
   Check `git status`; ask before mixing uncommitted edits with the refactor.
{% else %}
   Check `git status`; if unrelated uncommitted edits exist, halt `status: blocked` with `blocked_reason`.
{% endif %}
   Record full `HEAD` SHA as `baseline_revision` (or `NO_VCS`) and `mode: {{ workflow.mode }}` before editing, keeping any existing `baseline_revision` on a resumed ticket plan (with `ticket:` set to entry ID or `backlog/` stem).
{% if workflow.mode == "interactive" %}
   Confirm scope; if the ticket or plan is already `status: done`, stop and ask before reopening. Mark `in-progress` before editing.
{% else %}
   On a new plan with `'Halt after planning.'` or `plan_checkpoint`, stop at `status: ready-for-dev` without editing code. If already `status: done`, leave code untouched and report `status: blocked` (`blocked_reason`: ticket is already `done`). Otherwise mark `in-progress`.
{% endif %}
2. **Green baseline:** Run affected checks and tests first.
{% if workflow.mode == "interactive" %}
   If the baseline is red, surface failures and confirm before proceeding.
{% else %}
   If the baseline is red, mark `blocked` with the failure details and stop.
{% endif %}
3. **Cover and refactor:** Add characterization tests where coverage is thin, then apply small behavior-preserving steps removing dead paths, unnecessary indirection, and duplication while keeping public contracts intact.
{% if workflow.review != "none" %}
4. **Verify and review ({{ workflow.max_loops }} passes):** Run up to {{ workflow.max_loops }} passes; after two failed fixes on the same check, re-examine your root assumption.
{% else %}
4. **Verify ({{ workflow.max_loops }} passes):** Run up to {{ workflow.max_loops }} passes; after two failed fixes on the same check, re-examine your root assumption.
{% endif %}
   Discover and run the repo's check, lint, type, and test commands from `AGENTS.md` or repository config, then the full test suite.
{% if workflow.verify_commands %}
   Always include these configured checks:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% endif %}
{% if workflow.review == "quick" %}
   Review all changes since `baseline_revision` (staged, unstaged, untracked) inline with `{{ rendered("references/review-lenses.md") }}` and base-branch `REVIEW.md` (`git show <base>:REVIEW.md`, falling back to working tree or `.github/copilot-instructions.md`). Fix confirmed in-scope findings and re-verify.
{% elif workflow.review in ("thorough", "cross-model") %}
   Dispatch a fresh blind reviewer subagent without reading `{{ rendered("references/review-lenses.md") }}` here or summarizing your work. Give it only pointers: `{{ rendered("references/review-lenses.md") }}`, the diff since `baseline_revision` (including untracked files), relevant caller files, the contract, repo standards (`AGENTS.md`, `REVIEW.md`), and raw test output. Tell it not to invoke review skills. Fix confirmed in-scope findings and re-verify.
{% if workflow.review == "cross-model" %}
   Dispatch the reviewer on a second model family when the host supports model selection (otherwise use the default model and note the fallback).
{% endif %}
{% endif %}
{% if workflow.review != "none" %}
   If checks remain red or confirmed review findings remain unresolved after {{ workflow.max_loops }} passes, mark `blocked` with the failing output or open findings and stop.
{% else %}
   If checks remain red after {{ workflow.max_loops }} passes, mark `blocked` with the failing output and stop.
{% endif %}
{% if workflow.commit == "local" %}
5. **Finalize:** Before appending `## Verification & AC Proof` to any ticket plan, ensure its frontmatter carries `baseline_revision` and verbatim ticket `context:`. Mark `status: built`, commit locally without pushing (skip on `NO_VCS`), and report changed files, executed commands, and pass/fail evidence.
{% else %}
5. **Finalize:** Before appending `## Verification & AC Proof` to any ticket plan, ensure its frontmatter carries `baseline_revision` and verbatim ticket `context:`. Mark `status: built`, leave verified changes uncommitted in the working tree, and report changed files, executed commands, and pass/fail evidence.
{% endif %}
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
