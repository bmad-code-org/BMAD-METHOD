{% if standalone is defined and not standalone and workflow.persistent_facts %}
## Persistent facts

Hold every entry below as fact for the whole run. Load `file:` paths (expanding globs); treat the rest as facts verbatim:

{{ workflow.persistent_facts }}

{% endif %}
## Structure

Organize the note by the pyramid principle so a reader can take it in top-down and react to any point without re-reading the source:

- **Lead with the main point:** In one short sentence give the main conclusion. Include source type, author or date only where needed to interpret it. For a short source, let the first heading serve as the lead.
{% if workflow.purpose != "understanding" %}
{% if workflow.purpose == "auto" %}
- **For coordination only:**
{% else %}
- **Decisions and action items:**
{% endif %}
  Immediately after the lead, group decisions and outstanding actions together. Include owners and deadlines where stated. Follow with only the discussion that adds new information.
  After the review and any edits, check that every decision and outstanding action in the note appears in the first section.
{% endif %}
- **Group supporting points:** Give each distinct point once. Group by takeaway, usually 3–7 groups. A short source may need only one.
- **Number each point:** Under each heading, write numbered points (`- **1.1**`, `- **1.2**`, `- **2.1**`, ...) — one claim per point, normally one sentence. Split a point if a reader could accept one part and reject another.
- **Keep detail in the sources:** Aim for a shorter body than the inputs combined. Leave examples, supporting history and tables behind the links. At each synthesis level retain the qualifications and dates needed to reconcile claims across groups. If evidence is weak, stale or unverified, end with the affected point numbers and where to check the detail.

## Fidelity and voice

- **Descriptive names:** Replace the source's shorthand labels with short, descriptive names that make sense on their own. On first mention, give enough context to tell who or what you mean.
- **Direct voice:** State each numbered point directly. Let citations carry attribution and name people or sources only when attribution, ownership, or conflict matters.
- **Strict grounding:** Preserve the limits of the evidence throughout the note. Missing evidence alone cannot establish that an event never happened. Distinguish proposals, offers, and opinions from settled decisions or commitments, and flag any inferred premise not stated outright. Do not infer dependencies between separate actions. Record owners, dates, figures, and conditions only as stated, adding calendar dates beside relative ones ("next Monday") when the source date is known. Compute date math via shell.
- **Reversals:** Reconcile explicit amendments and corrections by effective date and stated authority. Preserve the reversal. A later mention alone does not supersede a decision.
- **Oversized sources:** If a source's text exceeds {{ workflow.size_threshold_kb }} kB ({{ workflow.size_threshold_kb * 1000 }} bytes) or does not fit whole in context, read it in sequential chunks with running notes and settle cross-chunk reversals against the source before writing.
- **Alternatives:** When a source recommends a choice, preserve which alternatives it ruled out and why.
- **Unsettled points:** Mark a disagreement, ambiguity or open question inline (`Unsettled: ...`) when resolving it could change a conclusion, obligation, deadline or next action. Preserve lesser qualifications in the source note. Reassess materiality at each synthesis level.
- **Quotes:** Quote verbatim where exact wording carries weight (commitments, customer language).
- **Fetched sources:** Record the original URL in frontmatter. Use the saved local copy for citations and review.

## Cite original passages

Read text originals with `uv run "{skill-root}/scripts/verify_notes.py" --numbered "<source>"`. For chunks add `--lines FIRST LAST` (inclusive). Copy the returned line labels, which count blank lines and frontmatter.

In every numbered point, link descriptive phrases to the smallest passages supporting the entire claim, including conditions and exceptions. Cite each contributing original even in a synthesis. Use paths relative to the note, e.g. `[phrase](<path#L23>)` or `[phrase](<path#L23-L29>)`. For extracted material link the original with its page, section or timestamp, e.g. `[phrase](<path>) 00:12:40`. Never cite extraction line numbers.
