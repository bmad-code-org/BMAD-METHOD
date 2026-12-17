{% if workflow.size_threshold_kb <= 0 %}
{{ halt("workflow.size_threshold_kb must be a positive integer") }}
{% endif %}
{% if workflow.mode not in ("auto", "single", "direct", "multi") %}
{{ halt("workflow.mode must be auto, single, direct or multi") }}
{% endif %}
# BMad Distill

Distill sprawling source material — transcripts, threads, voice memos, or long documents — into a concise note a person or agent can read in one sitting and accept, challenge, or act on point by point without re-reading the source.

Keep each source untouched so every point stays verifiable. Run without asking questions when invoked headless or with no person present.

Check the size of each source file, including files inside directories and content fetched from URLs. If any file exceeds {{ workflow.size_threshold_kb }} kB ({{ workflow.size_threshold_kb * 1000 }} bytes), stop the whole run, name the oversized files and recommend sharding them first (`bmad-shard-pro` for Markdown).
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

## Storage

{% if workflow.sources_folder %}
- **Sources:** Leave sources already inside the project in place; copy any external source (with its attachments) or fetched URL content untouched into `{{ workflow.sources_folder }}` as `YYYY-MM-DD-<slug>` (file, or folder when it has attachments; dated from the filename or source when known, undated if none, `-2`/`-3` on collision) so relative links stay verifiable.
{% else %}
- **Sources:** Leave sources already inside the project in place; copy any external source (with its attachments) or fetched URL content untouched into `{{ config.core.output_folder }}/distill-sources` as `YYYY-MM-DD-<slug>` (file, or folder when it has attachments; dated from the filename or source when known, undated if none, `-2`/`-3` on collision) so relative links stay verifiable.
{% endif %}
{% if workflow.notes_folder %}
- **Notes:** Save notes in the folder the caller or user named, an active document folder, or follow: `{{ workflow.notes_folder }}`.
{% else %}
- **Notes:** Save notes in the folder the caller or user named, an active document folder, or `{{ config.core.output_folder }}/notes`.
{% endif %}
- Before writing a note or assigning its path to a subagent, check whether the destination resolves to any input file. If so, add `-2`, `-3`, … before `.md` until the path is unused.

{% if workflow.mode == "auto" %}
## Choose a workflow

Read and follow the first matching workflow in full.

- For one file, one URL, or a single directory containing just one file, follow `{{ rendered("references/single-source.md") }}`.
- If the user requests per-source notes or the files total {{ workflow.size_threshold_kb }} kB or more, follow `{{ rendered("references/multi-source.md") }}`.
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
