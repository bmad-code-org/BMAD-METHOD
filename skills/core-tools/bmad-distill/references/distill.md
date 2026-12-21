{% if standalone is defined and not standalone and workflow.persistent_facts %}
## Persistent facts

Hold every entry below as fact for the whole run. Load `file:` paths (expanding globs); treat the rest as facts verbatim:

{{ workflow.persistent_facts }}

{% endif %}
## Structure

Organize the note by the Pyramid Principle so a reader can take it in top-down and react to any point without rereading the source.

- Give the main conclusion in one short sentence. Include source type, author or date only when needed to interpret it. For a short source, let the first heading lead. Save the list of decisions and exceptions for the points below. Use the description to identify the topic and scope.
{% if workflow.purpose != "understanding" %}
{% if workflow.purpose == "auto" %}
- **For coordination only:**
{% else %}
- **Decisions and action items:**
{% endif %}
  Immediately after the lead, group decisions and outstanding actions together. Include owners and deadlines where stated. Follow with only the discussion that adds new information.
  After the review and any edits, check that every decision and outstanding action in the note appears in the first section.
{% endif %}
- Group supporting points into roughly 3–7 non-overlapping, logically ordered groups, each headed by its takeaway rather than a bare topic label. Use one group for a short source. State each fact once under the heading where a reader would look for it.
- Number points (`- **1.1**`, `- **1.2**`, `- **2.1**`, ...). State one claim directly in a short sentence with its conditions. Split independently disputable claims even when the source lists them together.
- Aim for a shorter body than the inputs combined. Leave examples, history and tables behind the links. Keep the dates and qualifications needed to reconcile claims across groups. For weak, stale or unverified evidence, end with the affected point numbers and where to check.

## Fidelity and voice

- Use plain names a new reader can understand. Let links carry attribution unless identity, ownership or disagreement matters.
- Preserve scope and certainty throughout, including the title, description and lead. Distinguish findings from recommendations. Keep proposals, opinions and offers distinct from decisions and commitments. Missing evidence cannot establish that an event never happened.
- Flag inferences. Do not infer dependencies between actions. Give owners, dates, figures and conditions only as stated. When the source date is known, calculate calendar dates via shell and add them beside relative dates.
- **Reversals:** Reconcile explicit amendments and corrections by effective date and stated authority. Preserve the reversal. A later mention alone does not supersede a decision.
- **Oversized sources:** If a source's text exceeds {{ workflow.size_threshold_kb }} kB ({{ workflow.size_threshold_kb * 1000 }} bytes) or does not fit whole in context, read it in sequential chunks with running notes and settle cross-chunk reversals against the source before writing.
- **Alternatives:** When a source recommends a choice, preserve which alternatives it ruled out and why.
- **Unsettled points:** If a disagreement, ambiguity or open question could change a conclusion, obligation, deadline or next action, state it once inline as `Unsettled: ...`. Let the marker introduce the uncertainty instead of repeating it in parentheses. Preserve lesser qualifications in the source note. Reassess materiality at each synthesis level.
- **Quotes:** Quote verbatim where exact wording carries weight (commitments, customer language).
- **Fetched sources:** Record the original URL in frontmatter. Use the saved local copy for citations and review.

## Cite original passages

Read text originals with `uv run "{skill-root}/scripts/verify_notes.py" --numbered "<source>"`. For chunks add `--lines FIRST LAST` (inclusive). Copy the returned line labels, which count blank lines and frontmatter.

Each numbered point’s links must support the entire claim. Include the lines that supply scope, exceptions and dates. For a calculated date, cite both the dated context and the relative wording. Extend a range to include a needed heading or earlier premise.

Link a short descriptive phrase to the smallest sufficient passage. Use one link per passage and cite every contributing original, even in a synthesis. Use paths relative to the note, e.g. `[phrase](<path#L23>)` or `[phrase](<path#L23-L29>)`. For extracted material link the original with its page, section or timestamp, e.g. `[phrase](<path>) 00:12:40`. Never cite extraction line numbers.
