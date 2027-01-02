{% if standalone is defined and not standalone and workflow.persistent_facts %}
## Persistent facts

Hold every entry below as fact for the whole run. Load `file:` paths (expanding globs); treat the rest as facts verbatim:

{{ workflow.persistent_facts }}

{% endif %}
## Structure

Organize the note by the pyramid principle so a reader can take it in top-down and react to any point without re-reading the source:

- **Lead with the main point:** Briefly identify the kind of source, its author if known, and its date if it helps interpret the content. Then state the main conclusions the rest of the note supports.
{% if workflow.purpose != "understanding" %}
{% if workflow.purpose == "auto" %}
- **For coordination only:**
{% else %}
- **Decisions and action items:**
{% endif %}
  Immediately after the lead, group decisions and outstanding actions together. Include owners and deadlines where stated. Follow with the substantive discussion.
  After the review and any edits, check that every decision and outstanding action in the note appears in the first section.
{% endif %}
- **Group supporting points:** Organize the supporting points into roughly 3–7 non-overlapping, logically ordered groups, each headed by its takeaway rather than a bare topic label.
- **Number each point:** Under each heading, write numbered points (`- **1.1**`, `- **1.2**`, `- **2.1**`, ...) — one claim per point, normally one sentence. Split a point if a reader could accept one part and reject another.
{% if standalone is not defined %}
- **Keep supporting detail in the source:** State each point without packing in supporting history, examples, granular figures, or deep tables — link to the source (or per-source note) instead. End with the numbers of any points that rest on weak, stale, or unverified evidence and a short note on what detail stays in the sources.
{% else %}
- **Keep supporting detail in the source:** State each point without packing in supporting history, examples, granular figures, or deep tables — link to the source instead. End with the numbers of any points that rest on weak, stale, or unverified evidence and a short note on what detail stays in the source.
{% endif %}

## Fidelity and voice

- **Descriptive names:** Replace the source's shorthand labels with short, descriptive names that make sense on their own. On first mention, give enough context to tell who or what you mean.
- **Direct voice:** State each numbered point directly. Let citations carry attribution and name people or sources only when attribution, ownership, or conflict matters.
- **Strict grounding:** Include nothing the source does not say. Distinguish proposals, offers, and opinions from settled decisions or commitments, and flag any inferred premise not stated outright. Record owners, dates, figures, and conditions only as stated, adding calendar dates beside relative ones ("next Monday") when the source date is known. Compute date math via shell.
- **Reversals:** Give the final position and note any reversal or correction.
- **Oversized sources:** If a source's text exceeds {{ workflow.size_threshold_kb }} kB ({{ workflow.size_threshold_kb * 1000 }} bytes) or does not fit whole in context, read it in sequential chunks with running notes and settle cross-chunk reversals against the source before writing.
- **Alternatives:** When a source recommends a choice, preserve which alternatives it ruled out and why.
- **Visual evidence:** Inspect images, charts and diagrams, including attachments. State the important values, relationships and exceptions in words so the note stands alone. Cite the original figure.
{% if standalone is not defined %}
- **Unsettled points:** Mark unresolved disagreements between sources inline on the affected point (`Unsettled: ...`). Mark other uncertainties the same way only if they could change a conclusion in the combined note. Leave the rest in the sources.
{% else %}
- **Unsettled points:** Mark an uncertainty inline (`Unsettled: ...`) only if it could change a conclusion, decision, or next action.
{% endif %}
- **Quotes:** Quote verbatim where exact wording carries weight (commitments, customer language).
- **Fetched sources:** Record the original URL in frontmatter. Use the saved local copy for citations and review.
- **Clickable citations:** In every point, link a short, descriptive phrase to the supporting passage in the specific file. Use a Markdown link relative to the note (`[phrase](<path#L23>)` or `[phrase](<path>) 00:12:40`). For extracted text, cite the original page, section, or timestamp. Use `#L` only for line numbers in the original.
