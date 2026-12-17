{% if standalone is defined and not standalone and workflow.persistent_facts %}
## Persistent facts

Hold every entry below as fact for the whole run. Load `file:` paths (expanding globs); treat the rest as facts verbatim:

{{ workflow.persistent_facts }}

{% endif %}
## Structure

Organize the note by the pyramid principle so a reader can take it in top-down and react to any point without re-reading the source:

- **Lead with the main point:** Give brief context only when the reader needs it, then state the main conclusion(s) everything below supports.
- **Group supporting points:** Organize the supporting points into roughly 3–7 non-overlapping, logically ordered groups, each headed by its takeaway rather than a bare topic label.
- **Number each point:** Under each heading, write numbered points (`- **1.1**`, `- **1.2**`, `- **2.1**`, ...) — one distinct claim, finding, decision, or commitment per point in 1–2 crisp sentences.
{% if standalone is not defined %}
- **Keep supporting detail in the source:** State each point without packing in supporting history, examples, granular figures, or deep tables — link to the source (or per-source note) instead. End with the numbers of any points that rest on weak, stale, or unverified evidence and a short note on what detail stays in the sources.
{% else %}
- **Keep supporting detail in the source:** State each point without packing in supporting history, examples, granular figures, or deep tables — link to the source instead. End with the numbers of any points that rest on weak, stale, or unverified evidence and a short note on what detail stays in the source.
{% endif %}

## Fidelity and voice

- **Descriptive names:** Replace the source's shorthand labels with short, descriptive names that make sense on their own.
- **Direct voice:** State each point directly rather than narrating who spoke or which source mentioned it; let citations carry attribution and name people or sources in prose only when attribution, ownership, or conflict matters.
- **Strict grounding:** Include nothing the source does not say. Distinguish proposals, offers, and opinions from settled decisions or commitments, and flag any inferred premise not stated outright. Record owners, dates, figures, and conditions only as stated, adding calendar dates beside relative ones ("next Monday") when the source date is known. Compute date math via shell.
- **Reversals:** Give the final position and note any reversal or correction.
{% if standalone is not defined %}
- **Unsettled points:** Mark unresolved disagreements between sources inline on the affected point (`Unsettled: ...`). Mark other uncertainties the same way only if they could change a conclusion in the combined note. Leave the rest in the sources.
{% else %}
- **Unsettled points:** Put unresolved contradictions, ambiguities, or open questions inline on the point they affect (`Unsettled: ...`) rather than smoothing them over or separating them into a recap table.
{% endif %}
- **Quotes:** Quote verbatim where exact wording carries weight (commitments, customer language).
- **Fetched sources:** Record the original URL in frontmatter. Use the saved local copy for citations and review.
- **Clickable citations:** In every point, link a short, descriptive phrase to the supporting passage in the specific file. Use a Markdown link relative to the note (`[phrase](<path>#L23)` or `[phrase](<path>) 00:12:40`). For extracted text, cite the original page, section, or timestamp. Use `#L` only for line numbers in the original.
