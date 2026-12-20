## Combine and review

Reuse the planned path on updates even when the source date changes. For new notes or protected paths, choose an unused `<topic-slug>.md` prefixed by the latest known source date in `YYYY-MM-DD-` form.

Work oldest to newest, matching equivalent ideas across different vocabulary. Merge only equivalent claims. Keep each reason with whoever gave it. Agreement across sources does not establish causation or a shared rationale. Preserve corrections and qualifications. Cite every supporting original.

Edit only the body, then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<combined note>" --title "<title>" --description "<one line>" {{ input_flag | default("--source-note") }} "<input>"`, repeating the input flag for every immediate input.
{% if workflow.note_fields %}
Append one quoted `--default` per entry:
{{ workflow.note_fields }}
{% endif %}

{% include "references/review-prompt.md" %}
