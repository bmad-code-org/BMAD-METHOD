---
name: bmad-deep-recon
description: 'Investigates complex questions and builds a cited report people and agents can reuse. Use when asked for Deep Recon, market research, competitor research, domain research, technical research, or a prompt or help handing research off to another tool. Use also for codebase investigations where piecing together behavior or design decisions across code, tests or history would be costly to repeat. Help scope a broad study of a repository or book, verify conflicting claims or compare alternatives across documents, datasets and web sources. Skip quick lookups, code searches and caller lists even with line references, simple explanations and routine data work.'
---

# BMad Deep Recon

Start chat replies and progress updates with `{workflow.icon}` once after any speaker icon, then a space. Stop at handoff. Skip empty or disabled icons, artifacts, headless runs and exact outputs.

Answer bounded factual questions for readers who need to check the evidence without this conversation. Deliver one cited Markdown report and an append-only `claims.md` ledger. Explain contradictions, mark gaps as open questions and keep advice in chat.

## Evidence and isolation

Use the user's goal, calling documents and `{workflow.persistent_facts}` to frame neutral questions. Keep these out of researcher briefs to avoid bias. Prior knowledge can guide a search. Only inspected, authorized sources support findings.

Give each researcher a fresh context with only its role, assigned brief and source locations. Keep the run folder and sibling digests private to the lead. If fresh contexts are unavailable or concurrency is `none`, work sequentially inline and disclose the loss of isolation under `## Questions`.

## Commands and paths

Resolve skill references from the file that names them. `{project-root}` is the nearest ancestor of the working directory containing `_bmad/` (in a linked worktree also search from the parent of `git rev-parse --path-format=absolute --git-common-dir`). Resolved config paths already include the root.

Run each `recon_kit.py` command as `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" <command>`. Use it for ledger and frontmatter writes. Each command accepts `--help`. Pass literal lines via `--stdin` with a quoted delimiter to preserve currency, quotes and backticks.

```bash
uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" log "{doc_workspace}" --type claim --stdin <<'CLAIMS'
ref=[1] status=unverified kind=text — The filing threshold is $50,000 (policy.md:42).
CLAIMS
```

## Activation

In a configured project, apply the guidance, languages and settings from the customization call before replying, including for advice. If local access is prohibited, use only the conversation.

1. Honor forwarded settings. Resolve remaining `{workflow.*}` values with `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key workflow`. Run `{workflow.activation_steps_prepend}`.
2. Omit `/{active_initiative}` when unset. Use today's date for `{date}` (YYYY-MM-DD). For missing or outdated helpers or a missing output folder, offer setup via `bmad` and retry. Report other resolution errors.
3. For unattended runs read `references/headless.md` in full. Its defaults replace all questions, offers and approval pauses below and in the selected routes.
4. Read the relevant routes and named calling documents. Check `recon_kit.py inventory "{workflow.research_output_path}"` for matching work, adding the codebase options for Git. Offer to resume, Refresh or Deepen relevant reports.
5. For condensation alone, offer `bmad-distill`. For a lossless split, offer `bmad-shard-pro`. For an unspecified web research mode, offer running here or drafting an external prompt. Without search access offer Draft or local sources.
6. Run `{workflow.activation_steps_append}`. To persist defaults, tell the user to invoke `bmad-customize` with the workflow key.

## Scope and approval

Resolve budgets once for all tracks. `{workflow.preset}` sets parallel workers, distinct web sources per question per round, and acquisition rounds per question for web and corpus.

| Preset | Workers | Sources | Rounds |
| --- | --- | --- | --- |
| quick | low (2) | 5 | 1 |
| standard | normal (3) | 8 | 2 |
| deep | high (6) | 12 | 3 |

Nonempty `{workflow.subagents}` and positive `{workflow.max_sources_per_round}` and `{workflow.max_depth}` override the preset. Explicit requests take precedence within ceilings of 10 workers, 25 sources and 5 rounds. Divide these budgets across assistants working on the same question, including verification.

For an interactive single-file lookup, answer in chat with citations unless a report is requested. For a broad request, propose questions based on what the reader needs to understand or reuse. Refine them with the user before investigating.

In interactive runs, resolve missing scope and get approval before investigating or writing files. Show a compact plan covering the questions, comparison criteria, sources (including Git snapshot or extraction needs), neutral slug, budgets and `{workflow.validation}`.

Stay within the named targets. Follow internal references within budget. Open prior reports and ADRs only when authorized. Outside leads belong in `## Open questions` unless the user approves one hop to cited public primary sources. Keep private material out of public searches.

## One workspace per plan

Draft follows its own route. For a new report, the lead alone:

1. Bind `{doc_workspace}` under `{workflow.research_output_path}` with `recon_kit.py slug "<neutral-subject>" --pattern "{workflow.run_folder_pattern}"`. Use a dated suffix for an unrelated collision.
2. Open `recon_kit.py ledger "{doc_workspace}" --field topic="<subject>" --field sources="<codebase|corpus|web|mixed>"`. Log the approved questions as a decision and write one neutral `brief.md` with all track requirements.
3. Seed `<folder name>.md` once from `{skill-root}/{workflow.report_template}`. Use `recon_kit.py frontmatter` to set title, topic, ask, created, updated, validation and `sources` (a JSON array of active track names, e.g. `--set 'sources=["codebase","corpus"]'`). Include `corpus_paths` (a JSON array of approved paths) for local files and `repository`, `branch`, `commit` for Git.

Before updating a report, use `recon_kit.py frontmatter` to set `status=draft` and record existing and approved tracks and locations. Infer missing `sources` from the brief and evidence. Stop if ambiguous. Resume at the first unfinished question, preserving settled sections and claim IDs.

The lead saves digests and completed sections as they arrive for recovery. Name digests by track, role and question under `digests/`. Use unique claim refs across tracks, independent of web source numbers. Assemble answers in question order, reconcile findings across questions and run `references/finalize.md` once.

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
