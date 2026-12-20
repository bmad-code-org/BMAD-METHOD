# Refresh and Deepen

Lifecycle operations on an existing recon run folder (`{doc_workspace}`), updating only what aged or what the user wants extended rather than re-running from scratch.

## Refresh

1. Open the ledger (`uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" ledger "{doc_workspace}"`) and read `<folder name>.md` and `claims.md`.
2. Build the refresh set mechanically:
   - For web and corpus claims, run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" staleness "{doc_workspace}/claims.md"`. Include stale and undated claims, plus claims from changed local files. Use the current freshness windows and disclose any change from a saved report’s policy.
   - For codebase claims, pin the current HEAD once for this refresh. Run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" anchors "{doc_workspace}/<folder name>.md" --repo "<repository>" --at <refresh-commit>` to find moved, missing or changed citations. Give researchers and verifiers that same commit in a dated brief amendment. Preserve the original snapshot with its findings.
3. Confirm the refresh candidate set with the user in one turn (skip confirmation in headless mode).
4. Re-check only the candidate claims using the matching source track (`references/web.md`, `references/codebase.md`, or `references/corpus.md`) and `references/verification.md`. Claims outside the refresh set keep their prior status.
5. Append a dated `## Refresh delta (<date>)` section to `<folder name>.md` listing confirmed, changed, and overturned claims with updated citations and the refresh commit when applicable, log new `claim` verdicts to `claims.md`, and flag any overturned key claim prominently so downstream readers know to re-check artifacts that cited it.


## Deepen

Extend an existing recon run by adding new factual questions or digging deeper into an existing question without re-running settled sections:

1. Hold a compact plan gate for only the new or expanded questions and their source track(s).
2. Run acquisition and landing verification for that slice using the matching track (`references/codebase.md`, `references/corpus.md`, `references/web.md`, or `references/draft.md` if exporting a follow-up prompt) plus `references/verification.md`.
3. Merge the new or updated question section(s) into `<folder name>.md` and update `## Cross-question findings` and `## Open questions` only where the new evidence changes them (if nothing changed, state that explicitly).
