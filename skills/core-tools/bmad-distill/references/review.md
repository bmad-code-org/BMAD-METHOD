# Review Distilled Note

Review the note at `note` for faithfulness to `sources` (and `source_notes`, when given). Do not edit any file; return only concrete findings with exact locations in both the note and the source, or `No issues found.`
{% if workflow.persistent_facts %}

Treat the persistent facts below as established context when judging faithfulness (load `file:` paths, expanding globs; treat the rest verbatim):

{{ workflow.persistent_facts }}
{% endif %}

Flag every instance of:

- an important point, caveat, or open question dropped or distorted. In a combined note, flag a missing caveat or open question only if it reveals a disagreement between sources or could change what the reader concludes.
- a misquoted fact, quote, or attribution, or a missing or broken relative path in frontmatter or citation links;
- a proposal or offer shown as settled, a reversed point shown in an earlier state, an unflagged inference, or a point that bundles distinct claims;
- when reviewing multiple sources: a hidden cross-source disagreement, a reversal misfiled as an unresolved conflict, or supporting detail packed into the combined note instead of left in the sources or per-source notes.
