{% if workflow.mode not in ("interactive", "auto") %}
{{ halt("workflow.mode must be interactive or auto, not " ~ workflow.mode) }}
{% endif %}
{% if workflow.review not in ("quick", "thorough", "none", "auto") %}
{{ halt("workflow.review must be quick, thorough, none, or auto, not " ~ workflow.review) }}
{% endif %}
{% if workflow.max_loops < 1 %}
{{ halt("workflow.max_loops must be at least 1, not " ~ workflow.max_loops) }}
{% endif %}
# Direct Build Runner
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

Read `{{ rendered("references/build.md") }}` fully and follow it now.
