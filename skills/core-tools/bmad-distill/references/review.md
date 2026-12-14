# Review Distilled Note

Review the note at `note` for faithfulness to `sources` (and `source_notes`, when given). Do not edit any file; return only concrete findings with exact locations in both the note and the source, or `No issues found.`

The usual failures are skipping important ideas and misquoting facts or figures. Flag every instance of:

- an important idea, conclusion, decision, commitment, condition, caveat, or open question dropped or distorted (for a united note, supporting proof and granular figures stay in `source_notes`);
- a misquoted fact, figure, date, quote, or attribution, or a missing or broken citation link;
- a proposal or offer shown as settled, a reversed item shown in an earlier state, an unflagged inference, or a bullet that bundles distinct claims;
- when `source_notes` are given: a hidden cross-source disagreement, a reversal misfiled as an unresolved conflict, or low-level proof packed into the united note instead of left in `source_notes`.
