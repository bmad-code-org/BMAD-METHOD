{% set standalone = standalone | default(false) %}
{% include "references/distill.md" %}

## Write and review

{% if not standalone %}
Read the assigned source in full and distill it into `output_note_path`. Use supplied extractions for reading and review.
{% else %}
Read and distill the source into `<source-name>.md` in the note folder. Use the first free suffix on collision.
{% endif %}
For directories, read every selected file recursively, cite individual files and record the directory in frontmatter. Link relevant attachments in place.

Edit only the body, then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<note>" --title "<title>" --description "<one line>" --source "<original URL or local source path>"`. Add `--source-date YYYY-MM-DD` when the date clarifies the content.
{% if workflow.note_fields %}
Append one quoted `--default` per entry:
{{ workflow.note_fields }}
{% endif %}

{% if not standalone and workflow.subagents != "none" %}
If assigned `defer to parent`, run the mechanical check below and return `reviewed: false` without dispatching a reviewer.
{% endif %}
{% set source_review = true %}
{% include "references/review-prompt.md" %}
{% if not standalone %}

Return `note`, `source`, resolved `purpose`, `unsettled` and `reviewed` (false if the parent still needs to arrange review).
{% endif %}
