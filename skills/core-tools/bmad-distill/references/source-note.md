{% set standalone = standalone | default(false) %}
{% include "references/distill.md" %}

{% if not standalone %}
1. Read the assigned source in full and distill it into `output_note_path`.
   - When given extracted text, read it and pass its path to the reviewer alongside the original file.
{% else %}
1. Read and distill the source into `<source-name>.md` in the note folder. If that path is the source itself or another file that is not an earlier note for this source, use the first free suffix (`-2`, `-3`, …).
{% endif %}
   - For a directory, read all source files, cite the individual files, and pass the directory path as the source for frontmatter and review.
   - Link important attachments from the sources folder rather than copying them into the note folder.
   - Write only the Markdown body with your editor. Then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<note>" --title "<title>" --description "<one line for deciding whether to open the note>" --source "<original URL or local source path>"`. Add `--source-date YYYY-MM-DD` only when the date helps interpret the content. The script preserves the body and makes local paths relative to the note.
2. Use the following prompt for the source review.
{% include "references/review-prompt.md" %}

   {{ workflow.source_review_handoff | trim | indent(3) }}

{% if not standalone %}
   If you're a subagent and can't run this handoff, return `reviewed: false` for the parent to run it.

{% endif %}
   Wait for the review. Check each finding against the source before editing, fix real issues, and mark genuine ambiguities inline (`Unsettled: ...`).
{% if not standalone %}
3. When running as a subagent, return `note`, `source`, `unsettled` (count of `Unsettled:` markers in the note), and `reviewed` (`true`/`false`).
{% endif %}
