# Headless Mode

Unattended execution when no interactive user is present. Never ask questions or wait at gates.

## Defaults and constraints

- **Source and intent inference:**
  - For multiple source types combine all applicable tracks in one report.
  - Repository path or repo question → `codebase` recon.
  - Local files, books, datasets, reports, or folders → `corpus` recon (run `recon_kit.py corpus-index` first; skip unreadable files in multi-file runs and list them in `open_questions`).
  - Explicit prompt request → `draft` (`brief.md` is the deliverable).
  - Existing run folder with refresh/deepen ask → `refresh` or `deepen`.
  - Bare topic ask → `web` recon (if web access is unavailable, halt `blocked`).
- **Plan-and-proceed:** draft the bounded factual question set directly, honor configured `{workflow.*}` knobs plus invocation overrides (skip optional offers, keeping mandatory validation checks), skip interactive checkpoints and ADR approval prompts, and log every judgment call as an `assumption` in `claims.md`.
- **Single-file asks:** run and write the report as asked rather than answering only in chat.
- **Blocked conditions:** halt with `"status": "blocked"` only when:
  - Topic or target source cannot be inferred,
  - An unbounded ask yields no bounded question set (return candidate bounded asks in `open_questions`),
  - A single-source local corpus is unreadable, or
  - Web recon is required with no web/search access.

## Closing JSON contract

End with one JSON object:

```json
{
  "status": "complete",
  "intent": "recon",
  "sources": ["corpus"],
  "report": "{doc_workspace}/<folder name>.md",
  "claims_file": "{doc_workspace}/claims.md",
  "claims": {"verified": 12, "unverified": 3, "overturned": 0},
  "open_questions": [],
  "external_handoffs": []
}
```

- Copy `claims` verbatim from `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" tally "{doc_workspace}/claims.md"` — never hand-count.
- Omit keys for artifacts not produced (`report` omitted for `draft`, which adds `"brief"`).
- `refresh` adds `"deltas"` for the refreshed set alongside the full ledger tally.
- Copy unanswered questions into `open_questions`. Put any ADR proposals only in this JSON field, marked unapproved.
