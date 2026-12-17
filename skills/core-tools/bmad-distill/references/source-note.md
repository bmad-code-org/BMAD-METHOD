{% set standalone = standalone | default(false) %}
{% include "references/distill.md" %}

{% if not standalone %}
1. Read the assigned source in full and distill it into `output_note_path`.
{% else %}
1. Read and distill the source into `<source-name>.md` in the note folder. If that file exists and is not a previous note for this source, use the first free suffix (`-2`, `-3`, …).
{% endif %}
   - For a directory, read all its files, cite the individual files, and pass the directory path as the source for frontmatter and review.
   - Link important attachments from the sources folder rather than copying them into the note folder.
   - Write only the Markdown body with your editor. Then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<note>" --title "<title>" --description "<one line for deciding whether to open the note>" --source "<source path or URL>"`. Use the local copy when available. Add `--source-date YYYY-MM-DD` when known. The script preserves the body and makes local paths relative to the note.
2. Fill in absolute paths in the reviewer prompt (`{prompt}`). Pass the instruction file by path without reading it first.

   > Follow `{{ rendered("references/review.md") }}` with `note` = `<note path>` and `sources` = `<source path or URL>`. Read the full source, including every file in a directory.

   {{ workflow.source_review_handoff | trim | indent(3) }}

{% if not standalone %}
   If you're a subagent and can't run this handoff, return `reviewed: false` for the parent to run it.

{% endif %}
   Wait for the review. Check each finding against the source before editing, fix real issues, and mark genuine ambiguities inline (`Unsettled: ...`).
{% if not standalone %}
3. When running as a subagent, return `note`, `source`, `unsettled` (count of `Unsettled:` markers in the note), and `reviewed` (`true`/`false`).
{% endif %}
