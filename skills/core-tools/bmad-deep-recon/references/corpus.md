# Local Corpus Recon

Answer factual questions from local evidence. Keep large inputs out of the lead’s context.

## Planning

Use `recon_kit.py corpus-index <paths...>` on the named sources for paths, sizes and access errors. Disclose any gaps or truncation (`--max-files`). Identify extraction needs in the plan. Stop if nothing is readable.

## After plan approval

Choose a read-only inspection method suited to the question and scale. Keep temporary extractions outside the corpus and preserve original page or section references. Flag malformed or unreadable sources and any resulting limits under `## Open questions`.

For imported reports, log the author or tool and date via `recon_kit.py log "{doc_workspace}" --type source`. Ask about missing provenance interactively. Count each report as one publisher regardless of embedded links.

## Roles and budgets

- `./corpus-locator.md` — maps which files, chapters, headings, shards, or tables bear on each question without reading full files into context.
- `./corpus-analyzer.md` — answers one question within `{workflow.file_budget}` files across rounds.
- `./corpus-verifier.md` — independently re-reads cited passages or re-runs dataset queries against raw source files to verify logged claims.

## Brief and dispatch

Give each researcher its role file and the relevant slice of `brief.md` with factual questions, assigned paths, exclusions, `{workflow.file_budget}`, `{workflow.validation}` and external boundary (closed or approved one hop). Pair extractions with original paths. When `{workflow.subagent_models}` is set, assign analyzers its first available entry and locators/verifiers its last.

Cite paths from `corpus_paths` or their descendants. Use `path:line-line (heading)` for text, `path (lines N–M, heading)` for spaced or Git-tracked paths, `path (p. N / section)` for documents and `path [query/filter]` for data.

## Per-question assembly and verification

Write each `## <n>. <question>` section from digest evidence. Quote exact wording where it matters, redact personal identifiers and cite both sides of disagreements.

1. Log claims in `claims.md` via `recon_kit.py log "{doc_workspace}" --type claim --stdin` using `ref=[n] status=unverified kind=<text|data> — <sentence with citation>` (adding `class=<class> pub=<YYYY-MM>` for dated reports), selecting claims per `{workflow.validation}` in `./verification.md` (at `normal`, include all claims from locator-only questions alongside key claims).
2. Dispatch `corpus-verifier` on the question's ledger lines, append verdicts (`--by verifier`), and apply corrections per `./verification.md`. A question closes when every logged `ref` has a verifier verdict.
3. If authorized, independently check the public primary sources cited for key claims. Stop at one hop and keep confidential text local.
