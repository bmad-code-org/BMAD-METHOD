{% if workflow.mode not in ("single", "multi") %}{{ halt('workflow.mode must be "single" or "multi", not ' ~ workflow.mode) }}{% endif %}
# BMad Distill

Distill sprawling source material — transcripts, threads, voice memos, or long documents — into a concise note a person or agent can read in one sitting and accept, challenge, or act on point by point without re-reading the source.

Keep each source untouched so every claim stays verifiable. Run without asking questions when invoked headless or with no person present.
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

{% if workflow.raw_folder %}
- **Sources:** Leave sources already inside the project in place; copy any external source (with its attachments) or fetched URL content untouched into `{{ workflow.raw_folder }}` as `YYYY-MM-DD-<slug>` (dated from the source, undated if none, `-2`/`-3` on collision) so relative links stay verifiable.
{% else %}
- **Sources:** Leave sources already inside the project in place; copy any external source (with its attachments) or fetched URL content untouched into `{{ config.core.output_folder }}/raw` as `YYYY-MM-DD-<slug>` (dated from the source, undated if none, `-2`/`-3` on collision) so relative links stay verifiable.
{% endif %}
{% if workflow.notes_folder %}
- **Notes:** Save notes in the folder the caller or user named, an obvious active folder (such as a document's `sources/` folder), or follow: `{{ workflow.notes_folder }}`.
{% else %}
- **Notes:** Save notes in the folder the caller or user named, an obvious active folder (such as a document's `sources/` folder), or `{{ config.core.output_folder }}/notes`.
{% endif %}

{% if workflow.mode == "single" %}
{% include "references/single-source.md" %}
{% else %}
{% include "references/multi-source.md" %}
{% endif %}
{% if workflow.on_complete and workflow.on_complete != "none" %}

## On complete

{{ workflow.on_complete }}
{% endif %}
