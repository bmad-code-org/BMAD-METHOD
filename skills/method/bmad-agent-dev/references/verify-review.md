# Verify and Review

Verify the implementation against repository checks and the selected review depth, fix confirmed defects in one pass, then finalize.

## 1. Checks

{% if workflow.verify_commands %}
Run all configured verification commands fresh after your final edit:
{% for cmd in workflow.verify_commands %}
- `{{ cmd }}`
{% endfor %}
{% else %}
Run the full relevant repository verification suite fresh after your final edit — task scope bounds what you edit, not what you verify (skip only slow or external suites reserved for CI and record them as `NOT VERIFIED`).
{% endif %}

Inspect the actual exit code and pass/fail counts from each run, name any pre-existing failing tests explicitly instead of omitting them, and fix root causes rather than suppressing warnings or skipping checks.

Whenever the spec names a runtime check — or the change touches user-visible UI, HTTP/API, CLI, or persisted state and the app runs locally — verify the real running boundary too. Start the local app or server with demo or seeded data, drive the real UI/browser/Playwright or HTTP/CLI flow, check for runtime or console errors, and stop any started server cleanly. Record any unrun slow, external, or unrunnable live check as `NOT VERIFIED` instead of passing mocked unit tests off as runtime proof.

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
- **Post-review fixes:** After review (or inside `high` before its post-fix gap sweep), fix every part of every confirmed in-scope finding in one pass (proving subtle defects with a failing behavior test before editing production code), then re-run full verification checks fresh (and repeat any applicable live boundary check, or record it as `NOT VERIFIED`) and confirm zero regressions. If a root cause stays unresolved, stop and report the failure rather than thrashing or silencing checks.
{% else %}
- **Post-review fixes:** After review (or inside `high` before its post-fix gap sweep), fix every part of every confirmed in-scope finding in one pass (proving subtle defects with a failing behavior test before editing production code), then re-run full verification checks fresh (and repeat any applicable live boundary check, or record it as `NOT VERIFIED`) and confirm zero regressions. If a root cause stays unresolved, stop, report the failure, and mark any ticket or result file `blocked` via `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" mark <ref> blocked --blocked "<reason>"` (or update `<slug>-result.md` frontmatter directly if unticketed or on exit `2`).
{% endif %}

## 3. Finalize

Read `{{ rendered("references/finalize.md") }}` fully and follow it.
