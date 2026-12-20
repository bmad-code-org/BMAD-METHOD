# Headless Mode

Unattended execution when no interactive user is present. Never ask questions or wait at gates.

## Defaults and constraints

Infer the sources and intent from the request. A bare topic implies web research. Skip user approval and proceed with a bounded plan, honor the configured limits and validation, and log material assumptions in `claims.md`. Produce a report even for one file, or just the brief for Draft.

Return `"status": "blocked"` if you cannot infer the target, bound the questions or access any usable local source for a required corpus, or if required web access is unavailable. Include candidate questions and source gaps in `open_questions`.

## Closing JSON contract

End with one JSON object:

```json
{
  "status": "complete",
  "intent": "recon",
  "sources": ["corpus"],
  "report": "{doc_workspace}/<folder name>.md",
  "claims_file": "{doc_workspace}/claims.md",
  "claims": {"verified": 12, "unverified": 3},
  "open_questions": [],
  "external_handoffs": []
}
```

- Copy `fields.claims` from the final `frontmatter --claims-from` result. Omit zero-count statuses.
- Omit keys for artifacts not produced (`report` omitted for `draft`, which adds `"brief"`).
- `refresh` adds `"deltas"` for the refreshed set alongside the full ledger tally.
- Copy unanswered questions into `open_questions`. Put any ADR proposals only in this JSON field, marked unapproved.
