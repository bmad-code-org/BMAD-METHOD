# Local Corpus Recon

Investigate large local sources — massive books, manuals, datasets, research reports, or document folders — and answer each approved factual question from inspected evidence without loading raw inputs whole into parent context.

## Pre-gate indexing and extraction

1. Run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" corpus-index <paths...>` before drafting questions or asking the user anything. The index returns file kinds, byte sizes, line counts, markdown headings, `bmad-shard-pro` index flags (skipping `.source/`), CSV/TSV columns and row counts, JSON/JSONL keys, SQLite table schemas, and `needs_extraction` flags.
2. For files flagged `needs_extraction: true` (PDF, DOCX, EPUB, HTML, Parquet):
   - Extract plain text preserving page numbers or chapter/section headings into a temporary working directory outside the corpus (or inspect Parquet via read-only Python/DuckDB/pyarrow when available).
   - If a file cannot be extracted faithfully, stop and report the unreadable file (in multi-file corpora, exclude it from the plan gate and list it under `## Open questions`).
   - Pass the extracted text path beside the original path in subagent assignments, and keep temporary paths out of citations and frontmatter.

After binding the workspace, for imported external research reports (such as output from a `Draft` prompt): record provenance (producing tool or author and date, asking if missing) in `claims.md` via `recon_kit.py log "{doc_workspace}" --type source`, and treat one report as a single publisher regardless of how many links it cites internally.

## Roles and budgets

- `references/corpus-locator.md` — maps which files, chapters, headings, shards, or tables bear on each question without reading full files into context.
- `references/corpus-analyzer.md` — answers one question within `{workflow.file_budget}` files across the resolved rounds, running read-only scripts or SQL on structured datasets rather than eyeballing rows.
- `references/corpus-verifier.md` — independently re-reads cited passages or re-runs dataset queries against raw source files to verify logged claims.

## Post-gate brief and dispatch

1. Include in the corpus slice of the shared brief:
   - The numbered factual questions (never the user's goal or decision).
   - Corpus scope (root paths, file count, `{workflow.file_budget}`, `{workflow.validation}`, any excluded files, and the approved external-reference boundary: `closed` or `1-hop on key claims`).
   - Citation formats for this corpus: `path:line-line (heading)` for text/markdown, `path (p. N / section)` for extracted documents, and `path [query/filter]` for structured datasets.
2. Spawn every subagent directly in a **fresh context window (never a forked parent conversation)** with one message containing:
   - Read in full: `{skill-root}/references/corpus-<role>.md`.
   - Corpus slice of `brief.md` (only its assigned question for an analyzer or verifier).
   - Relevant slice of `corpus-index` JSON plus assigned file paths (and any extracted-text temp path paired with its original path).
   - Omit `{doc_workspace}` from every prompt so subagents cannot read sibling digests or `claims.md`.
3. When `{workflow.subagent_models}` is set, assign analyzers its first available entry and locators/verifiers its last.
4. Write every returned digest immediately to `{doc_workspace}/digests/<role>-<question-or-slice>[-<n>].md`. Never send a second turn; record budget stops or newly opened questions in `## Open questions`.

## Per-question assembly and verification

Write each `## <n>. <question>` section as its digests land, using only digest facts and citations. Keep verbatim quotes where exact wording carries weight (redacting personal handles, emails, or identifying links from user/community sources). Report contradictions across documents or datasets with both sides cited; never average conflicting figures.

1. Log claims in `claims.md` via `recon_kit.py log "{doc_workspace}" --type claim --stdin` using `ref=[n] status=unverified kind=<text|data> — <sentence with citation>` (adding `class=<class> pub=<YYYY-MM>` for dated reports), selecting claims per `{workflow.validation}` in `references/verification.md` (at `normal`, include all claims from locator-only questions alongside key claims).
2. Dispatch `corpus-verifier` on the question's ledger lines, append verdicts (`--by verifier`), and apply corrections per `references/verification.md`. A question closes when every logged `ref` has a verifier verdict.
3. If an analyzer surfaced external references behind a key claim: when `1-hop` was approved at the plan gate, dispatch one fresh-context check on those cited public primary sources (never chaining past 1 hop, and never sending confidential corpus text to public web search); otherwise record them in `## Open questions`.
