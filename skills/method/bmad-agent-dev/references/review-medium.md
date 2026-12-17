# Medium Review

Run a scaled fresh-context two-pass review over all changes since `baseline_revision` (including untracked files).
{% set med = namespace(model=workflow.review_model | trim) %}
{% for level in workflow.review_levels %}
{% if level.code == "medium" %}
{% if level.get("model", "") | trim %}
{% set med.model = level.get("model", "") | trim %}
{% endif %}
{% endif %}
{% endfor %}

1. **Dispatch fresh reviewer(s):** Without reading `{{ rendered("references/review-two-pass.md") }}` here or summarizing your work, launch fresh pointer-only reviewer subagent(s) scaled to change size, risk, and distinct subsystems (one reviewer for a focused diff; parallel reviewers on distinct diff-specific angles for large or multi-domain changes, deduplicating afterward). Pass only pointers and references:
   - `{{ rendered("references/review-two-pass.md") }}`
   - `baseline_revision` (so the reviewer inspects changes via `git diff <baseline_revision>` and `git status`, or a saved diff file if the reviewer lacks shell access) and affected caller paths
   - `AGENTS.md`, `REVIEW.md` (if present), executed verification commands with pass/fail results (or a saved log path), and any spec or ticket path (never pasted inline, keeping Pass 1 spec-blind)
{% if med.model %}
   Route reviewer subagent(s) through {{ med.model }} when available here; otherwise use default host subagents on the session model and note the fallback.
{% endif %}
2. **Handle findings:** Treat reviewer reports as unverified claims — verify each against the code, prove subtle edge cases with a failing behavior test before editing production code (reject unrealistic claims instead of adding speculative guards), fix confirmed in-scope defects, and record rejected findings with 1-line reasons.
