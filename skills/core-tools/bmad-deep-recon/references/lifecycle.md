# Refresh and Deepen

## Refresh

Use the report, brief and `claims.md` to identify what needs rechecking since the latest verdict for each claim.

- For web and local sources, run `recon_kit.py staleness "{doc_workspace}/claims.md"`. Include stale and undated claims. Include changed local evidence by comparing cited passages or results with the saved findings. Disclose changes in freshness policy.
- For Git, pin HEAD once. Run `recon_kit.py anchors "{doc_workspace}/<folder name>.md" --repo "<repository>" --at <refresh-commit>` to find changed or missing citations. Give researchers and verifiers the same commit in a dated brief amendment.

Confirm scope in interactive runs before investigating. Recheck only those claims through the relevant tracks and `./verification.md`. Preserve the original snapshot and prior findings. Append a dated `## Refresh delta (<date>)` with verdicts, citations and any new commit. Flag overturned findings prominently and log verdicts against their original refs.

## Deepen

Agree on the additional questions and sources. Investigate and verify that slice with the relevant tracks, preserving settled sections.

Merge the new or updated question section(s) into `<folder name>.md` and update `## Cross-question findings` and `## Open questions` only where the new evidence changes them (if nothing changed, state that explicitly).
