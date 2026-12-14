# Refactor Workflow

Improve internal structure without changing externally observable behavior. Use bash and whatever repository or host tools fit the job.
{% if workflow.mode == "auto" %}

For `'Halt after planning.'` or orchestrator runs, read `{{ rendered("references/factory-contract.md") }}` fully and follow it.
{% endif %}

- **Tickets (when applicable):** Use `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"` (`find`, `mark <ref> in-progress|built`, `mark <ref> blocked --blocked "<reason>"` — omitting `--blocked` clears `blocked_reason`). On exit `2` (external tracker) or standalone tickets without `tickets.toml`, edit local plan or standalone story frontmatter directly without mutating `tickets.toml` story files.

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
{% if workflow.verify_commands %}
   Run these configured checks plus the full test suite:
{% for cmd in workflow.verify_commands %}
   - `{{ cmd }}`
{% endfor %}
{% else %}
   Discover and run the repo's check, lint, type, and test commands from `AGENTS.md` or repository config, then the full test suite.
{% endif %}
{% if workflow.review == "quick" %}
   Review all changes since `baseline_revision` (staged, unstaged, untracked) inline with `{{ rendered("references/review-lenses.md") }}` and base-branch `REVIEW.md` (`git show <base>:REVIEW.md`, falling back to working tree or `.github/copilot-instructions.md`).
{% elif workflow.review == "thorough" %}
   Dispatch one blind reviewer subagent in a fresh context window without reading `{{ rendered("references/review-lenses.md") }}` in this session or paraphrasing the diff or contract. Instruct it not to invoke review skills or spawn subagents, and pass pointers only: `{{ rendered("references/review-lenses.md") }}`, diff since `baseline_revision` (staged and untracked), named caller files, ticket or plan contract, `AGENTS.md`, base-branch `REVIEW.md`, and raw test exit/tail output. If subagents are unavailable, run inline and label the review `inline fallback (not isolated)`.
{% endif %}
   If checks remain red after {{ workflow.max_loops }} passes, mark `blocked` with the failing output and stop.
5. **Finalize:** Append `## Verification & AC Proof` to any ticket plan and mark `status: built`. Commit locally without pushing (skip on `NO_VCS`) and report changed files, executed commands, and pass/fail evidence.
{% if workflow.on_complete %}

{{ workflow.on_complete }}
{% endif %}
