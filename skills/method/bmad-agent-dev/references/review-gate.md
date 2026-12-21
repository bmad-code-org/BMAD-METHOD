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

- **Coverage:** A review can be clean with zero findings. Check assigned files, untracked changes and key callers for every required pass, including the final sweep. Finish missed inline checks yourself. For independent reviews, match each `Checked:` list to its assignment. Retry only failed or missing work once with a fresh reviewer. Never substitute self-review.
- **Fix authority:** Check each claim against the code. Fix confirmed defects caused or exposed by this change and unmet requirements, even if the bug predates the diff. Reserve product decisions and spec conflicts for the user. Separate issues go to closeout without blocking the task.
{% if workflow.interactive %}
- If coverage remains incomplete, pause for a retry or an explicit change of level. Ask before acting on a decision.
{% else %}
- If required review is incomplete or a decision blocks work, stop before merge, success, commit or hooks. Preserve edits and `baseline_revision`. Record requested and actual review plus gaps in `## Review`. Follow `{{ rendered("references/factory-contract.md") }}` for the `blocked` result, reason, ticket update and five-key JSON. In orchestration, block the parent. For a pre-merge block, also block the affected item and isolate its work.
{% endif %}
