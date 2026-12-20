---
name: bmad-deep-recon
description: 'Investigates factual questions and cites the evidence. Use when the user says "deep recon", "research this codebase", "trace the Git history", "what touches this code", "investigate a book or PDF", "analyze data across CSV and SQLite", "reconcile conflicting reports", "market research", "technical research", "competitor research", "literature review", "compare options in a cited matrix", or "draft a research prompt". Not for quick lookups, whole-source notes (bmad-distill), architecture design, or retrospectives.'
---

# BMad Deep Recon

Investigate bounded factual questions for a reader checking the evidence and a downstream agent working without this conversation. Produce one cited Markdown report and an append-only `claims.md` ledger. Report contradictions and frame gaps as unanswered factual questions. Keep advice and next steps out of every report section.

## Evidence and isolation

Give every researcher these two rules:

- Ground every conclusion in evidence inspected this run. Use prior knowledge only to propose searches. Mark unsupported claims unverified or omit them.
- Work only from the assigned factual questions and authorized sources. The user's goal, calling documents and `{workflow.persistent_facts}` frame the questions and can bias the answers.

Start each researcher in a fresh context with only its brief, never a fork, run folder, or sibling digests. When fresh contexts are unavailable or concurrency is `none`, run the roles sequentially inline and disclose the loss of isolation under `## Questions`. Keep large inputs out of the lead's context. Save digests and completed sections immediately for recovery.

## Commands and paths

Bare paths resolve from `{skill-root}`. `{project-root}` is the nearest ancestor of the working directory containing `_bmad/` (in a linked worktree also search from the parent of `git rev-parse --path-format=absolute --git-common-dir`). Resolved config paths already include the root.

Run each `recon_kit.py` command as `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" <command>`. Use the script for all ledger and frontmatter changes. Send literal entries through `--stdin`, one per line, using a file or quoted delimiter so the shell preserves currency, quotes and backticks.

```bash
uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" log "{doc_workspace}" --type claim --stdin <<'CLAIMS'
ref=[1] status=unverified kind=text — The filing threshold is $50,000 (policy.md:42).
CLAIMS
```

## Activation

1. Honor forwarded settings. Resolve remaining `{workflow.*}` values with `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`. Run `{workflow.activation_steps_prepend}`.
2. Run `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key core.active_initiative`. Omit `/{active_initiative}` when unset. Use today's date for `{date}` (YYYY-MM-DD). For missing scripts or output folder, offer setup via `bmad` and retry. Report other resolution errors.
3. For unattended runs read `references/headless.md` in full. Its defaults replace all questions, offers and approval pauses below and in the selected routes.
4. Inspect before asking. Load the relevant routes below in full, including their pre-plan checks. Read any named calling document for context. Run `recon_kit.py inventory "{workflow.research_output_path}"` with the codebase options when applicable. Offer to resume, Refresh or Deepen matching runs.
5. When the user wants whole-source notes or a lossless split, offer `bmad-distill` or `bmad-shard-pro`. For an unspecified web research mode, offer running here or drafting an external prompt. Without search access offer Draft or local sources.
6. Run `{workflow.activation_steps_append}`. To persist defaults, tell the user to invoke `bmad-customize` with the workflow key.

## Scope and approval

Resolve budgets once for all tracks. `{workflow.preset}` sets parallel workers, distinct web sources per question per round, and acquisition rounds per question for web and corpus.

| Preset | Workers | Sources | Rounds |
| --- | --- | --- | --- |
| quick | low (2) | 5 | 1 |
| standard | normal (3) | 8 | 2 |
| deep | high (6) | 12 | 3 |

Nonempty `{workflow.subagents}` and positive `{workflow.max_sources_per_round}` and `{workflow.max_depth}` override the preset. Explicit requests take precedence within ceilings of 10 workers, 25 sources and 5 rounds. Divide these budgets across assistants working on the same question, including verification.

1. For interactive runs ask about unresolved scope in one numbered round with a recommended default per question. For unbounded asks propose narrower questions and stop. For a simple single-file lookup answer with citations in chat unless a report is requested.
2. Present a compact plan and in interactive runs wait for approval before investigating or writing files. Include the neutral slug, numbered factual questions, comparison criteria, pinned repository and commit, corpus paths and extraction needs, search surfaces, resolved budgets (including `{workflow.file_budget}` and `{workflow.history_budget}`), and `{workflow.validation}` level as applicable.
3. Default to the named targets. Trace internal calls, history, references and joins within budget. List outside leads in `## Open questions`. Offer one hop to public primary sources cited by key claims only with explicit approval. Keep private code and confidential text out of public searches. Open prior reports and ADRs only when authorized.

## One workspace per plan

Draft follows its own route. For a new report, the lead alone:

1. Bind `{doc_workspace}` under `{workflow.research_output_path}` with `recon_kit.py slug "<neutral-subject>" --pattern "{workflow.run_folder_pattern}"`. Use a dated suffix for an unrelated collision.
2. Open `recon_kit.py ledger "{doc_workspace}" --field topic="<subject>" --field sources="<codebase|corpus|web|mixed>"`. Log the approved questions as a decision and write one neutral `brief.md` with all track requirements.
3. Seed `<folder name>.md` once from `{skill-root}/{workflow.report_template}`. Use `recon_kit.py frontmatter` to set title, topic, ask, created, updated, validation and `sources` (a JSON array of active track names, e.g. `--set 'sources=["codebase","corpus"]'`). Include `corpus_paths` (a JSON array of approved paths) for local files and `repository`, `branch`, `commit` for Git.

For resume or updates, reuse the workspace. Before appending, use `recon_kit.py frontmatter` to record the union of existing and approved tracks and their locations. For older reports derive missing `sources` from the brief and evidence. Stop if the tracks are ambiguous. Resume at the first unfinished question and preserve settled sections and claim IDs.

Assign each track only its questions. Write each returned digest under `digests/` with the track, role and question in its name. Merge answers in question order, with one section per question. Allocate unique claim refs across the run, independent of web source numbers. After all tracks finish, reconcile cross-question findings and run `references/finalize.md` once.

## Routes

Read each matching reference in full when its work begins.

| Track or service | When to load | Load |
| --- | --- | --- |
| Codebase recon | Subject is a git repository | `references/codebase.md` |
| Local corpus recon | Subject is local files, books, datasets, reports, or folders | `references/corpus.md` |
| Web recon | Subject requires live web or search-MCP investigation | `references/web.md` |
| Verification | Loaded when verifying landing claims or running red-team checks | `references/verification.md` |
| Comparison matrix | Ask compares candidates (`choose between`, `compare A vs B`) | `references/selection.md` |
| Draft prompt | Export the approved question plan for an external deep-research tool | `references/draft.md` |
| Refresh / Deepen | Update stale claims or extend an existing run folder | `references/lifecycle.md` |
| Closeout | Shared final checks, frontmatter tally, polish, and handoffs | `references/finalize.md` |
| Headless | Unattended execution with no interactive user | `references/headless.md` |
