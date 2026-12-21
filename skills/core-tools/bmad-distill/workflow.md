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

{% if workflow.icon %}
Start each conversational reply and progress update, including the first, with `{{ workflow.icon }}` once followed by a space. Place it immediately after the speaking persona’s icon. Show only the foreground workflow, switching at handoff and restoring it on return.
{% else %}
Omit the workflow icon.
{% endif %}

Honor requests for no icons. Separate text labels with spaces. Keep prefixes out of artifacts, code, quotes, internal returns, headless runs and exact or machine-readable output.

Distill sprawling source material — transcripts, threads, voice memos, or long documents — into a concise note a person or agent can read in one sitting and accept, challenge, or act on point by point without re-reading the source.

Keep each source untouched so every point stays verifiable. In headless or unattended runs, skip questions and progress messages and return only the final JSON object without fences.

Cover the supplied material end to end. Preserve the authors’ recommendations without adding advice or researching external claims.

To change project defaults, users can invoke `bmad-customize` naming the `workflow` key.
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

## Scope

Purpose: `{{ workflow.purpose }}`.
{% if workflow.purpose == "auto" %}
Choose per note. Use coordination for decisions and outstanding work, understanding otherwise. In mixed collections give research its own treatment and bring stated decisions and open actions into the combined note. Pass each resolved purpose to its reviewer.
{% endif %}

{% if workflow.subagents == "none" %}
Run all roles sequentially yourself, with a separate review pass.
{% else %}
Keep at most {{ {"low":2, "normal":3, "high":6}[workflow.subagents] }} workers active across writing and review, fewer when capacity requires it. Reserve capacity for independent review.
{% endif %}

For a collection update or resume, first read `{{ rendered("references/update.md") }}` in full. Use its recovered inputs and route in place of the normal route below.

## Storage

Use a date from the filename or source only when it helps interpret the content. Otherwise, treat the source as undated.

{% if workflow.sources_folder %}
- **Sources:** Leave sources already in the project in place. Copy external sources, their attachments, and fetched content unchanged into `{{ workflow.sources_folder }}`.
{% else %}
- **Sources:** Leave sources already in the project in place. Copy external sources, their attachments, and fetched content unchanged into `{{ config.core.output_folder }}/distill-sources`.
{% endif %}
  Preserve file extensions. Name each copy `<slug>` or `YYYY-MM-DD-<slug>` for dated sources. Use a folder for a source with attachments. If the name is taken, append `-2`, `-3`, and so on.
{% if workflow.notes_folder %}
- **Notes:** Use the folder the user or caller named. Otherwise use the folder of the document being worked on. If neither applies, follow `{{ workflow.notes_folder }}`.
{% else %}
- **Notes:** Use the folder the user or caller named. Otherwise use the folder of the document being worked on. If neither applies, use `{{ config.core.output_folder }}/notes`.
{% endif %}
- Before writing a note or assigning its path to a subagent, check whether the destination resolves to any input file. If so, add `-2`, `-3`, … before `.md` until the path is unused.

## Select inputs

For directories, multiple inputs, per-file requests or a forced multi-source run, read `{{ rendered("references/selection.md") }}` in full. Use the selected files and total readable text size from inventory.

Extract non-text documents faithfully to a temporary folder outside the inputs. When using inventory, repeat it with a fresh scratch path and `--text "<original>" "<extraction>"` for each pair. Use extracted text for sizing, reading and review. Pass the pairs through every handoff and keep temporary paths out of notes.

If an input is unreadable, report it under Skipped and exclude it from inventory. If none remain, stop and report failure.
{% if workflow.mode == "auto" %}

## Choose a workflow

Read and follow the first matching workflow in full. Updates always use `{{ rendered("references/multi-source.md") }}`.

- For one note per source or per file, follow `{{ rendered("references/multi-source.md") }}` even if only one input qualifies.
- For one file, one URL, or a single directory containing just one source file, follow `{{ rendered("references/single-source.md") }}`.
- If the total size of the source text is {{ workflow.size_threshold_kb }} kB or more, follow `{{ rendered("references/multi-source.md") }}`.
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

Run before the final response. Keep headless output to the specified JSON.

{{ workflow.on_complete }}
{% endif %}
