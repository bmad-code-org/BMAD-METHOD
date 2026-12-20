Run `uv run "{skill-root}/scripts/verify_notes.py" --evidence "<note>"` before review and after edits. Add `--temporary "<extraction folder>"` when applicable. Compare each point with the returned passages. If a detail is supported only elsewhere, correct the range, add a link or narrow the claim. Repeat until the passages support every point and the command exits 0. Use the final `unsettled` count at Finish.

Replace `{prompt}` with the following brief. Use absolute paths and omit absent fields.

> Read `{{ rendered("references/review.md") }}` in full and follow it.
>
> - `verifier` = `{skill-root}/scripts/verify_notes.py`
> - `note` = `<note path>`
> - `sources` = `<selected local files>`
{% if workflow.purpose == "auto" %}
> - `purpose` = `<resolved purpose of this note>`
{% else %}
> - `purpose` = `{{ workflow.purpose }}`
{% endif %}
> - `source_notes` = `<immediate child notes for this review>`
> - `extracted_text` = `<extractions paired with originals>`

{% if workflow.subagents == "none" %}
Run the brief as a separate pass.
{% elif source_review | default(false) %}
{{ workflow.source_review_handoff | trim }}
{% else %}
{{ workflow.combined_review_handoff | trim }}
{% endif %}

In headless runs use the platform’s wait action or end the waiting turn with only whitespace. Reserve all visible text for the final JSON. Collect all assigned reviews. Check findings against the originals and correct only affected passages. Retain material unresolved conflicts inline.
