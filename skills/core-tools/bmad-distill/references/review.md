# Review Distilled Note

Before opening `sources` or `source_notes`, read the note at `note` and flag any gaps that make it hard to follow on its own.

Run `uv run "<verifier>" --evidence "<note>"`. For each assigned point, check that its exact passages support every detail, especially effective dates, conditions and reversals. Flag misplaced links even if the claim is true elsewhere. Check page, section and timestamp citations against the supplied material.

If given `source_notes`, compare your assigned notes with the synthesis. Otherwise, read every source file in full — in sequential chunks if a file exceeds {{ workflow.size_threshold_kb }} kB ({{ workflow.size_threshold_kb * 1000 }} bytes) — and check the note against it. Use `extracted_text` where supplied.

Leave files untouched. Ignore cosmetic preferences and equivalent wording. Return only concrete findings with exact locations in the note and, for fidelity issues, in the source. If none, return `No issues found.`
{% if workflow.persistent_facts %}

Treat the persistent facts below as established context when judging faithfulness (load `file:` paths, expanding globs; treat the rest verbatim):

{{ workflow.persistent_facts }}
{% endif %}
{% if workflow.purpose != "understanding" %}

{% if workflow.purpose == "auto" %}
**For coordination only:**
{% endif %}
Check every decision and outstanding action in the sources against the first section after the lead. Flag omissions, including missing owners and deadlines where stated.
{% endif %}

Check the title, description, lead, headings and points against the originals. Flag lost conditions and claims that turn missing evidence into certainty. Flag every instance of:

- an important point, caveat, or open question dropped or distorted. In a combined note, flag a missing caveat or open question only if it could change a conclusion, obligation, deadline or next action.
- a misquoted fact, quote, or attribution, or a missing or broken relative path in frontmatter or citation links;
- a proposal or offer shown as settled, a reversed point shown in an earlier state, an unflagged inference, a repeated point, or a point that bundles distinct claims;
- when reviewing multiple sources: a causal link or shared rationale unsupported by the originals, a hidden material cross-source disagreement, a reversal misfiled as an unresolved conflict, or supporting detail packed into the combined note instead of left in the sources or per-source notes.
