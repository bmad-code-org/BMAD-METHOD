   Replace `{prompt}` with exactly the quoted text below. Fill in the chosen purpose and absolute paths. Include `source_notes` only when reviewing a synthesis of those notes and `extracted_text` only when supplied. Open the review instructions only if you do the review yourself.

   > Read and follow `{{ rendered("references/review.md") }}`.
   >
   > - `note` = `<note path>`
   > - `sources` = `<local source paths>`
{% if workflow.purpose == "auto" %}
   > - `purpose` = `<resolved purpose of this note>`
{% else %}
   > - `purpose` = `{{ workflow.purpose }}`
{% endif %}
   > - `source_notes` = `<per-source note paths>`
   > - `extracted_text` = `<extracted text paths paired with originals>`

{% if workflow.subagents == "none" %}
   Run the brief yourself as a separate review pass.
{% elif standalone is defined %}
   {{ workflow.source_review_handoff | trim | indent(3) }}
{% else %}
   {{ workflow.combined_review_handoff | trim | indent(3) }}
{% endif %}
