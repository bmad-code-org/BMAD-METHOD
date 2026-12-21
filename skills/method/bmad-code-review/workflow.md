{% set active_reviews = [] %}
{% for level in workflow.review_levels %}
{% if level.get("prompt", "") | trim %}
{% set _ = active_reviews.append(level.code) %}
{% endif %}
{% endfor %}
{% if not active_reviews %}
{{ halt("workflow.review_levels must keep at least one active review level (non-empty prompt)") }}
{% endif %}
{% set review_aliases = {"quick": "medium", "thorough": "high"} %}
{% set eff_review = review_aliases.get(workflow.review, workflow.review) %}
{% if eff_review not in active_reviews %}
{{ halt("workflow.review must be one of " ~ (active_reviews | join(", ")) ~ ", not " ~ workflow.review) }}
{% endif %}
{% if workflow.interactive is not boolean %}
{{ halt("workflow.interactive must be true or false, not " ~ workflow.interactive) }}
{% endif %}
{% set fixes_aliases = {"no-code": "handoff", "read-only": "handoff", "report": "handoff", "report-only": "handoff"} %}
{% set eff_fixes = fixes_aliases.get(workflow.fixes, workflow.fixes) %}
{% if eff_fixes not in ("apply", "handoff") %}
{{ halt("workflow.fixes must be apply or handoff (or alias no-code, read-only, report, report-only), not " ~ workflow.fixes) }}
{% endif %}
# Code Review

{% if workflow.icon %}
Start each conversational reply and progress update, including the first, with `{{ workflow.icon }}` once followed by a space. Place it immediately after the speaking persona’s icon. Show only the foreground workflow, switching at handoff and restoring it on return.
{% else %}
Omit the workflow icon.
{% endif %}

Honor requests for no icons. Separate text labels with spaces. Keep prefixes out of artifacts, code, quotes, internal returns, headless runs and exact or machine-readable output.

Inspect changes or existing code with zero finding quotas, trace affected dependencies at the selected depth, verify every candidate against code and tests, triage by root cause, and present findings to apply or hand off.
{% if eff_fixes == "handoff" %}

## No-code review

Skip code edits, builds, tests and quality gates. Write applicable review records (result or plan, deferred work and campaign progress) and deliver the handoff.
{% endif %}
{% if workflow.activation_steps_prepend %}

## Before starting

{{ workflow.activation_steps_prepend }}
{% endif %}
{% if workflow.persistent_facts %}

## Session facts

Hold each entry below as fact for this run (read any `file:` paths or globs under `{project-root}`; follow plain entries verbatim):

{{ workflow.persistent_facts }}
{% endif %}
{% if workflow.activation_steps_append %}

## On activation

{{ workflow.activation_steps_append }}
{% endif %}

## Conventions

- Use `{project-root}` for the BMad runtime and records. Pass the active checkout or non-Git workspace as `{source_root}` to the stager, even if the runtime comes from another worktree. Inspect only the returned `{review_root}`.
- Keep staging through the last sweep. Before every exit after the stager returns `staging_dir`, including early stops, run `uv run "{skill-root}/scripts/stage_review.py" cleanup --staging-dir "{staging_dir}" --project-root "{source_root}"` unless the user kept a promoted worktree. Remove other temporary files created for this run.
- **Model floor:** Unless the selected review level sets a `Reviewer target`, run every review subagent at the same model capability as the current session.
- Account for every assigned file (only the active wave in a campaign). Keep `low` inline. At `medium` and `high`, add reviewers across areas or specialties when size or risk warrants it.
{% if workflow.interactive %}
- Use subagents wherever the active level calls for them; if the host requires permission to spawn subagents, request it once now for the whole run.
{% else %}
- Use subagents wherever the active level calls for them. Unattended mode: apply every named default without prompting, and stop reporting what is missing when no default exists.
{% endif %}
- Read each referenced file fully when reached. Pair ticket or requirement IDs with short plain-English handles (omitting raw IDs in chat when unneeded), link files/headings/URLs in chat, and keep `[file:line]` inside persisted files.
- Invoke the `bmad-customize` skill whenever the user asks to adjust `[workflow]` defaults.

## 1. Classify Target, Resolve Ticket Ladder, and Stage

Act on the target named in the triggering prompt or prior conversation — never start from a blank slate. Run BMad ticket commands via `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`.

### Focus Directive and Incremental Intent

- **`{focus_directive}`:** Distill any user-requested scrutiny area (such as `"focus on auth edge cases"` or `"check SQL performance"`) into one neutral directive (`Extra scrutiny requested: <topics>`) stripped of author excuses or claims (`""` when none). Pass `{focus_directive}` to every active lens, including cold lenses.
- **Incremental / re-review:** Note when the prompt asks for `re-review`, `incremental`, `verify fixes`, or `since <sha>`.

### 3-Tier Ticket Resolution Ladder

Resolve governing intent in strict priority order:

1. **Explicit link (authoritative):** `*-result.md` / `*-plan.md` frontmatter `ticket:`, user-named ticket ref, PR/commit `Closes/Fixes/Implements`/`Ticket:` reference, or linked tracker issue metadata (`ticket_hints.explicit_refs` from staging output).
2. **Verified branch token:** Issue key or `story-<slug>` extracted from the branch name (`ticket_hints.branch_tokens`) confirmed via `tickets.py find` or tracker lookup.
3. **Tagged semantic inference:** Candidate match from `tickets.py status` or open tracker issues — confirm interactively, or label *inferred candidate intent* unattended (never fail contract checks on an unconfirmed guess).

For a ticket entry without a story file, build intent from the entry’s description, verification, context and trace IDs returned by `tickets.py find`. Include only matching parent clauses.

### Load the Single Matching Playbook

Read only the one playbook below matching the resolved target, then proceed to Step 2:

- **Pull Request** (PR URL/number or hosted PR review payload) — read `{{ rendered("references/mode-pr.md") }}` fully.
- **Existing Code Audit** (files, directory, service slice, or whole-repo codebase review without a diff) — read `{{ rendered("references/mode-audit.md") }}` fully.
- **Code Change** (ticket, `*-result.md`/`*-plan.md`, branch, commit/range, staged/uncommitted changes, diff file, or unnamed target) — read `{{ rendered("references/mode-change.md") }}` fully.

For PRs and code changes with `diff_empty = true`, stop and report unless prior patches remain open. For open patches, skip diff reviewers and verify each item against `{review_root}` in Step 3. For `high`, write the prior locations and their callers to `{manifest_file}` in staging for the gap sweep. Flag unavailable locations in `failed_layers`.

When `snapshot` or `diff_only` is true, hand off patches without applying them. For a supplied diff, check that local source matches the hunks. Report unavailable live checks in `failed_layers`.

## 2. Run Review

Use the level requested in the prompt (mapping legacy `quick` to `medium` and `thorough` to `high`), or `{{ eff_review }}` if unspecified:
{% for level in workflow.review_levels %}
{% set lprompt = level.get("prompt", "") | trim %}
{% if lprompt %}
{% set ldesc = level.get("description", "") | trim %}
{% set lm = level.get("model", "") | trim %}
{% set eff_model = "" if level.code == "low" else (lm if lm else (workflow.review_model | trim)) %}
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

## 3. Verify, Triage, and Route

Read `{{ rendered("references/triage-route.md") }}` fully and follow it.

## 4. Present, Record, Cleanup, and Act

Read `{{ rendered("references/present-act.md") }}` fully and follow it.
