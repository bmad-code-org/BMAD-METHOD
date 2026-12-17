# Verify and Review

Verify the implementation against repository checks and the selected review depth, fix confirmed defects in one pass, then finalize.

## 1. Checks

{% if workflow.verify_commands %}
Run these configured verification commands (scoped while iterating, all of them before finishing):
{% for cmd in workflow.verify_commands %}
- `{{ cmd }}`
{% endfor %}
Fix root causes instead of suppressing warnings or skipping checks; record any unrun slow or external suite as `NOT VERIFIED`.
{% else %}
Discover and run the repo's relevant verification checks (scoped while iterating, full relevant suite before finishing unless repo policy reserves slow or external suites for CI). Fix root causes instead of suppressing warnings or skipping checks; record any unrun slow or external suite as `NOT VERIFIED`.
{% endif %}

## 2. Review

Use the review level the user asked for, or `{{ workflow.review }}` if unspecified:
{% for level in workflow.review_levels %}
{% set lprompt = level.get("prompt", "") | trim %}
{% if lprompt %}
{% set ldesc = level.get("description", "") | trim %}
{% set lm = level.get("model", "") | trim %}
{% set eff_model = "" if level.code in ("none", "low") else (lm if lm else (workflow.review_model | trim)) %}
{% if ldesc %}
- `{{ level.code }}`: {{ ldesc }} — {{ lprompt }}
{% else %}
- `{{ level.code }}`: {{ lprompt }}
{% endif %}
{% if eff_model %}
  Reviewer target: {{ eff_model }} (when unavailable in this host, fall back to default host subagents on the session model and note the fallback).
{% endif %}
{% endif %}
{% endfor %}

- **Out-of-scope findings:** Never expand scope or interrupt the run for out-of-scope findings (pre-existing bugs, unrelated issues, or follow-up ideas surfaced during coding or review); keep a brief list to handle in Finalize.
{% if workflow.interactive %}
- **Post-review fixes:** After review, fix confirmed in-scope findings in one pass (proving subtle defects with a failing behavior test before editing production code), then re-run verification checks and ensure they pass. If a root cause stays unresolved, stop and report the failure rather than thrashing or silencing checks.
{% else %}
- **Post-review fixes:** After review, fix confirmed in-scope findings in one pass (proving subtle defects with a failing behavior test before editing production code), then re-run verification checks and ensure they pass. If a root cause stays unresolved, stop, report the failure, and mark any ticket or receipt `blocked` via `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" mark <ref> blocked --blocked "<reason>"` (or update `<slug>-result.md` frontmatter directly if unticketed or on exit `2`).
{% endif %}

## 3. Finalize

Read `{{ rendered("references/finalize.md") }}` fully and follow it.
