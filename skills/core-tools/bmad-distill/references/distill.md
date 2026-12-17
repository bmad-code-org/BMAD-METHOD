{% if workflow.mode == "multi" and workflow.persistent_facts %}
## Persistent facts

Hold every entry below as fact for the whole run. Load `file:` paths (expanding globs); treat the rest as facts verbatim:

{{ workflow.persistent_facts }}

{% endif %}
## Structure

Organize the note by the pyramid principle so a reader can take it in top-down and react to any point without re-reading the source:

- **Lead with the main point:** Give brief context only when the reader needs it, then state the main conclusion(s) everything below supports.
- **Group supporting points:** Organize the supporting points into roughly 3–7 non-overlapping, logically ordered groups, each headed by its takeaway rather than a bare topic label.
- **Number each point:** Under each heading, write numbered points (`- **1.1**`, `- **1.2**`, `- **2.1**`, ...) — one distinct claim, finding, decision, or commitment per point in 1–2 crisp sentences.
{% if workflow.mode == "multi" %}
- **Keep supporting detail in the source:** State each point without packing in supporting history, examples, granular figures, or deep tables — link to the source (or per-source notes) instead. Close with any points resting on weak, stale, or unverified evidence (by number) and a short note on what supporting detail stays in the sources.
{% else %}
- **Keep supporting detail in the source:** State each point without packing in supporting history, examples, granular figures, or deep tables — link to the source instead. Close with any points resting on weak, stale, or unverified evidence (by number) and a short note on what supporting detail stays in the source.
{% endif %}

## Fidelity and voice

- **Descriptive names:** Replace the source's shorthand labels with short, descriptive names that make sense on their own.
- **Direct voice:** State each point directly rather than narrating who spoke or which source mentioned it; let citations carry attribution and name people or sources in prose only when attribution, ownership, or conflict matters.
- **Strict grounding:** Include nothing the source does not say. Distinguish proposals, offers, and opinions from settled decisions or commitments, and flag any inferred premise not stated outright. Record owners, dates, figures, and conditions only as stated, adding calendar dates beside relative ones ("next Monday") when the source date is known. Compute date math via shell.
- **Reversals and unsettled points:** When a position is later reversed or corrected, state the final state and note that it changed. Put unresolved contradictions, ambiguities, or open questions inline on the point they affect (`Unsettled: ...`) rather than smoothing them over or separating them into a recap table.
- **Quotes:** Quote verbatim where exact wording carries weight (commitments, customer language).
- **Clickable citations:** In every point, link a short, descriptive phrase in the sentence to the supporting passage. Use a Markdown link relative to the note (`[phrase](<path>#L23)` or `[phrase](<path>) 00:12:40`).

## Single-source workflow

{% if workflow.mode == "multi" %}
1. Read and distill `source` into `output_note_path` (or `<source-name>.md` in the note folder when run directly); if `target_source_path` is given, copy the external source with its attachments, or fetched URL content, untouched there.
{% else %}
1. Read and distill the source into `<source-name>.md` in the note folder (suffix `-2`, `-3` only when a different source already owns that name).
{% endif %}
   - Link important attachments from the sources folder rather than copying them into the note folder.
   - Write only the Markdown body with your editor. Then run `uv run "{skill-root}/scripts/set_frontmatter.py" "<note>" --title "<title>" --description "<one line for deciding whether to open the note>" --source "<local source path or URL>"`. Use the local copy when available. Add `--source-date YYYY-MM-DD` when known. The script preserves the body and makes local paths relative to the note.
2. Spawn a review subagent with fresh context (no inherited conversation history), passing `{{ rendered("references/review.md") }}` directly (without reading it first) and:
   - `note`: `<note path>`
   - `sources`: `<source path>`

{% if workflow.mode == "multi" %}
   When running as a subagent and nested subagents are unavailable, skip the review and return `reviewed: false` so the parent runs it. Otherwise, if subagents are unavailable, read `{{ rendered("references/review.md") }}` and run a separate review pass yourself. Check each finding against the source before editing, fix real issues, and mark anything genuinely ambiguous inline (`Unsettled: ...`).
3. When running as a subagent, return `note`, `source`, `unsettled` (count of `Unsettled:` markers in the note), and `reviewed` (`true`/`false`).
{% else %}
   If subagents are unavailable, read `{{ rendered("references/review.md") }}` and run a separate review pass yourself. Check each finding against the source before editing, fix real issues, and mark anything genuinely ambiguous inline (`Unsettled: ...`).
{% endif %}
