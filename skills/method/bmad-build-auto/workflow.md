{% if workflow.mode not in ("interactive", "auto") %}
{{ halt("workflow.mode must be interactive or auto, not " ~ workflow.mode) }}
{% endif %}
{% if workflow.review not in ("quick", "thorough", "none", "auto") %}
{{ halt("workflow.review must be quick, thorough, none, or auto, not " ~ workflow.review) }}
{% endif %}
{% if workflow.max_loops < 1 %}
{{ halt("workflow.max_loops must be at least 1, not " ~ workflow.max_loops) }}
{% endif %}
# Direct Auto Build Runner
{% if workflow.mode == "interactive" %}

Open with a single-line notice telling the user that this build flow has been upgraded and is now integrated into `bmad-agent-dev` (Amelia), where all dev capabilities live and should be used in the future. Then run the build immediately.
{% endif %}
{% if workflow.mode == "interactive" and workflow.review == "auto" %}

Note in one line that `workflow.review = "auto"` is a deprecated alias running as `quick`.
{% endif %}
{% if workflow.activation_steps_prepend %}

Run first in order:
{{ workflow.activation_steps_prepend }}
{% endif %}
{% if workflow.persistent_facts %}

Session facts (read `file:` paths and globs under `{project-root}`):
{{ workflow.persistent_facts }}
{% endif %}
{% if initiative_folder == config.core.output_folder %}

- Workspace: `{{ config.core.output_folder }}` (no active initiative; standalone work runs without a ticket tree).
{% else %}

- Ticket tree: `{{ initiative_folder }}` (`uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`).
{% endif %}
{% if workflow.mode == "auto" %}
- Autonomous mode: skip greetings and interactive prompts. Read any directed file fully before acting.
{% else %}
- Read any directed file fully before acting.
{% endif %}
{% if workflow.activation_steps_append %}

Then run in order:
{{ workflow.activation_steps_append }}
{% endif %}
{% if workflow.mode == "auto" %}

## Loop Compatibility

In addition to the build workflow below, satisfy the `bmad-loop` output contract:

- **Follow-up review pass:** When invoked on an existing plan already at `status: built` or `status: done` (without explicit reopening or external review findings), skip planning and implementation, run the review and verification pass over changes since `baseline_revision`, fix verified in-scope defects, and preserve `status: done` at finalize (never demote `done` to `in-progress` or `built`).
- **Plan frontmatter:** Keep `status` (`ready-for-dev`, `built`, `done`, or `blocked` with `blocked_reason`) and `baseline_revision` (full `HEAD` SHA or `NO_VCS`) current in `{plan_file}`, set boolean `followup_review_recommended` (`true` or `false`), and optionally append out-of-scope deferred findings to `deferred` (`[{summary, evidence, location?, severity?}]`).
{% if workflow.review == "none" %}
  Set `followup_review_recommended: false` because built-in review is disabled.
{% else %}
  Default `followup_review_recommended: false`; set `true` on a first pass if any patched review finding was `high` or two or more were `medium`, or on a follow-up pass only if this pass patched a `high` finding (naming the unverified risk under `## Auto Run Result`).
{% endif %}
- **Completion section:** Append `## Auto Run Result` to `{plan_file}` with `Status: <status>` matching frontmatter `status` (plus `Blocking condition: <reason>` when `status: blocked`).
- **Pre-plan halt:** If halting before `{plan_file}` exists, write `{{ initiative_folder }}/bmad-build-auto-result-<slug-or-timestamp>.md` with frontmatter `status: blocked` and body lines `Status: blocked` and `Blocking condition: <reason>`.
{% endif %}

Read `{{ rendered("references/build.md") }}` fully and follow it now.
