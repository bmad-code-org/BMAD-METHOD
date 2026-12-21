{% if workflow.{selector} not in ({allowed_values}) %}
{{ halt('workflow.{selector} has unsupported value ' ~ workflow.{selector}) }}
{% endif %}
# {title}

{% if workflow.icon %}
Start each conversational reply and progress update, including the first, with `{{ workflow.icon }}` once followed by a space. Place it immediately after the speaking persona’s icon. Show only the foreground workflow, switching at handoff and restoring it on return.
{% else %}
Omit the workflow icon.
{% endif %}

Honor requests for no icons. Separate text labels with spaces. Keep prefixes out of artifacts, code, quotes, internal returns, headless runs and exact or machine-readable output.

{purpose: one paragraph. What the workflow produces, for whom, and what must be true of it for them to act. Said once.}

## Conventions

- When a step directs you to another file, read it fully and follow it. Load one step at a time, when it is reached.
- A step that shows a menu halts there and waits for the user.
- To change {what the selector or block decides}, invoke the `bmad-customize` skill naming `workflow.{selector}`.

## On activation

Run each of these in order before step 1 (`_None._` means skip):

{{ workflow.activation_steps_prepend }}

Hold every entry below as fact for the whole run. Entries prefixed `file:` are paths or globs under `{project-root}` to read; the rest are facts verbatim (`_None._` means none):

{{ workflow.persistent_facts }}

Then run each of these in order (`_None._` means skip):

{{ workflow.activation_steps_append }}

## First step

Read fully and follow `{{ rendered("step-01-{first_step}.md") }}`.
