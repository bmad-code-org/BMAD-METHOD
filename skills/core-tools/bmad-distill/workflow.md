{% if workflow.size_threshold_kb <= 0 %}
{{ halt("workflow.size_threshold_kb must be a positive integer") }}
{% endif %}
{% if workflow.mode not in ("auto", "single", "direct", "multi") %}
{{ halt("workflow.mode must be auto, single, direct or multi") }}
{% endif %}
{% if workflow.purpose not in ("auto", "understanding", "coordination") %}
{{ halt("workflow.purpose must be auto, understanding or coordination") }}
{% endif %}
{% if workflow.subagents not in ("none", "low", "normal", "high") %}
{{ halt("workflow.subagents must be none, low, normal or high") }}
{% endif %}
# BMad Distill

{{ language_guidance }}

{% if workflow.icon %}
Start chat replies and progress updates with `{{ workflow.icon }}` once after any speaker icon, then a space. Stop at handoff. Skip empty or disabled icons, artifacts, headless runs and exact outputs.
{% endif %}

Distill sprawling source material — transcripts, threads, voice memos, or long documents — into a concise note a person or agent can read in one sitting and accept, challenge, or act on point by point without re-reading the source.

Keep each source untouched so every point stays verifiable. In headless or unattended runs skip questions and progress messages. Return only the final JSON object.

For each source that isn't plain text, extract its full text into a temporary file outside the input folders. Include important evidence visible only in figures and where to find it.

If a single source is unreadable or cannot be extracted faithfully, stop and report (ask the user in interactive runs). In a multi-source run, skip unreadable inputs and list them at Finish. If no readable inputs remain, stop and report the failure.

Use the extracted text for distillation and review. Pass its path alongside the original in each handoff. Keep temporary paths out of citations and frontmatter.

Select files recursively, respecting requested exclusions in every handoff. Measure only source text, including content fetched from URLs. Exclude attachments from file counts and sizes.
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

To change defaults, invoke `bmad-customize` with the relevant `workflow` key.

## Scope

Purpose: `{{ workflow.purpose }}`.
{% if workflow.purpose == "auto" %}
Choose per note. Use `coordination` for decisions and outstanding work, `understanding` otherwise. In mixed collections give research its own treatment and bring decisions and open actions to the front of the overview.
{% endif %}

{% if workflow.subagents == "none" %}
Run all roles sequentially yourself, with a separate review pass.
{% else %}
Keep at most {{ {"low":2, "normal":3, "high":6}[workflow.subagents] }} workers active across writing and review, fewer when capacity requires it.
{% endif %}

## Storage

{{ document_language_guidance }}

Use a date from the filename or source only when it helps interpret the content. Otherwise, treat the source as undated.

{% if workflow.sources_folder %}
- **Sources:** Leave sources already in the project in place. Copy external sources, their attachments, and fetched content unchanged into `{{ workflow.sources_folder }}`.
{% else %}
- **Sources:** Leave sources already in the project in place. Copy external sources, their attachments, and fetched content unchanged into `{{ config.core.output_folder }}/distill-sources`.
{% endif %}
  Preserve file extensions. Name each copy `<slug>` or `YYYY-MM-DD-<slug>` for dated sources. Use a folder for a source with attachments. If the name is taken, append `-2`, `-3`, and so on.
{% if workflow.notes_folder %}
- **Notes:** Preserve quoted material. Use the folder the user or caller named. Otherwise use the folder of the document being worked on. If neither applies, follow `{{ workflow.notes_folder }}`.
{% else %}
- **Notes:** Preserve quoted material. Use the folder the user or caller named. Otherwise use the folder of the document being worked on. If neither applies, use `{{ config.core.output_folder }}/notes`.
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

{{ conversation_language_guidance }}

Run before the final response. Keep headless output to the specified JSON.

{{ workflow.on_complete }}
{% endif %}
