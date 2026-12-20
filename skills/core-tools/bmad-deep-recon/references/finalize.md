# Finalize

Shared closeout for every recon run that assembles or updates `{doc_workspace}/<folder name>.md` (Draft ends in `references/draft.md` and skips this file).

1. **Mechanical citation checks:**
   - When the report contains inline `[n]` web citations and `## Source appendix`, run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" citations "{doc_workspace}/<folder name>.md"` and fix every dangling marker, orphaned row, duplicate row or temporary redirect until exit `0`.
   - When the report contains codebase citations, verify `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" anchors "{doc_workspace}/<folder name>.md" --repo <repository> --at <commit>` exits `0`.
2. **Web runs only:** during quick runs check cited sentences against the evidence already verified at landing. Otherwise use one fresh-context verifier for a semantic spot-check. Downgrade unsupported findings and append corrected verdicts to the ledger.
3. **Polish:** Quick runs use one inline pass for structure and prose, skipping the default external review. Apply each remaining `{workflow.doc_standards}` entry (`skill:NAME`, `file:PATH`, or plain-text directive) to `{doc_workspace}/<folder name>.md`, telling each pass that the report is strictly factual with no recommendations and that every section and citation must stay intact. Re-run applicable mechanical checks (`anchors` / `citations`) if polish edited the report.
4. **Ledger integrity:** compare key figures in the report with the saved claims and evidence. Append corrections before marking the report complete.
5. **Update frontmatter deterministically:** run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" frontmatter "{doc_workspace}/<folder name>.md" --set status=complete --set updated="{date}" --claims-from "{doc_workspace}/claims.md"` and log a closing `event` in `claims.md`.
6. **External handoffs:** execute each `{workflow.external_handoffs}` entry and report returned URLs; skip unavailable tools and flag them.
7. **Report to the user:** state the paths of `<folder name>.md` and `claims.md`, the verified/unverified/disputed/overturned claim counts, any open questions, and how to re-check freshness (`recon_kit.py staleness` for web/dated claims, `recon_kit.py anchors` without `--at` for codebase claims, or `Refresh`/`Deepen`). Offer the `bmad` skill for next steps.
8. **Post-run hook:** run `{workflow.on_complete}` if non-empty (a string is one instruction; an array runs in sequence).
