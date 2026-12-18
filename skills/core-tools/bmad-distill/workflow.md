{% if workflow.size_threshold_kb <= 0 %}
{{ halt("workflow.size_threshold_kb must be a positive integer") }}
{% endif %}
{% if workflow.mode not in ("auto", "single", "direct", "multi") %}
{{ halt("workflow.mode must be auto, single, direct or multi") }}
{% endif %}
{% if workflow.purpose not in ("auto", "understanding", "coordination") %}
{{ halt("workflow.purpose must be auto, understanding or coordination") }}
{% endif %}
# BMad Distill

Distill sprawling source material — transcripts, threads, voice memos, or long documents — into a concise note a person or agent can read in one sitting and accept, challenge, or act on point by point without re-reading the source.

Keep each source untouched so every point stays verifiable. Run without asking questions when invoked headless or with no person present.

For each source that isn't plain text, extract its full text into a temporary file outside the input folders. If you're unsure how to do this faithfully, stop and ask the user. In headless runs, report the problem and stop.

Use the extracted text for distillation and review. Pass its path alongside the original in each handoff. Keep temporary paths out of citations and frontmatter.

Measure only source text, including files in directories and content fetched from URLs. Exclude attachments from file counts and sizes. If any file's text exceeds {{ workflow.size_threshold_kb }} kB ({{ workflow.size_threshold_kb * 1000 }} bytes), stop the run, name the oversized files and suggest splitting them or raising `workflow.size_threshold_kb` for this run.
{% if workflow.activation_steps_prepend %}

## Before starting

{{ workflow.activation_steps_prepend }}
{% endif %}
{% if workflow.persistent_facts %}

## Persistent facts

Hold every entry below as fact for the whole run. Load `file:` paths (expanding globs); treat the rest as facts verbatim:

{{ workflow.persistent_facts }}
{% endif %}
{% if workflow.activation_steps_append %}

## On activation

{{ workflow.activation_steps_append }}
{% endif %}
{% if workflow.purpose == "auto" %}

Choose one purpose for the whole run. Inspect enough of each source to tell whether people are deciding what to do or coordinating work.

- If all sources fit, use `coordination`.
- If none fit, use `understanding`.
- Otherwise, ask the user which purpose to use. In headless runs, stop and report that the intended purpose is unclear.

Pass the chosen purpose to every distiller and reviewer, including in subagent handoffs.
{% endif %}

## Storage

Use a date from the filename or source only when it helps interpret the content. Otherwise, treat the source as undated.

{% if workflow.sources_folder %}
- **Sources:** Leave sources already in the project in place. Copy external sources, their attachments, and fetched content unchanged into `{{ workflow.sources_folder }}`.
{% else %}
- **Sources:** Leave sources already in the project in place. Copy external sources, their attachments, and fetched content unchanged into `{{ config.core.output_folder }}/distill-sources`.
{% endif %}
  Name each copy `<slug>` or `YYYY-MM-DD-<slug>` for dated sources. Use a folder for a source with attachments. If the name is taken, append `-2`, `-3`, and so on.
{% if workflow.notes_folder %}
- **Notes:** Use the folder the user or caller named. Otherwise use the folder of the document being worked on. If neither applies, follow `{{ workflow.notes_folder }}`.
{% else %}
- **Notes:** Use the folder the user or caller named. Otherwise use the folder of the document being worked on. If neither applies, use `{{ config.core.output_folder }}/notes`.
{% endif %}
- Before writing a note or assigning its path to a subagent, check whether the destination resolves to any input file. If so, add `-2`, `-3`, … before `.md` until the path is unused.

{% if workflow.mode == "auto" %}
## Choose a workflow

Read and follow the first matching workflow in full.

- For one file, one URL, or a single directory containing just one source file, follow `{{ rendered("references/single-source.md") }}`.
- If the user requests one note per source or per file, or the total size of the source text is {{ workflow.size_threshold_kb }} kB or more, follow `{{ rendered("references/multi-source.md") }}`.
- Otherwise, follow `{{ rendered("references/single-source.md") }}` for one directory or `{{ rendered("references/direct.md") }}` for several inputs.
{% elif workflow.mode == "single" %}
{% include "references/single-source.md" %}
{% elif workflow.mode == "direct" %}
{% include "references/direct.md" %}
{% else %}
{% include "references/multi-source.md" %}
{% endif %}
{% if workflow.on_complete and workflow.on_complete != "none" %}

## On complete

{{ workflow.on_complete }}
{% endif %}
