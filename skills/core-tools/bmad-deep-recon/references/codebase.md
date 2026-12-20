# Codebase Recon

Investigate a git repository at one pinned commit and answer each approved factual question from code and git history, with every claim cited to a line or commit and no recommendations.

## Scope

Include test coverage when the request comes from a spec or goal.

## Pre-gate inventory

For the shared inventory run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" inventory "{workflow.research_output_path}" --repo "<repository>" --exclude "{output_folder}" --exclude "_bmad" --exclude "{workflow.research_output_path}"` (adding `--exclude` for other planning material in the repo, because those files reveal the user's goal).

Use the returned repository root, `commit`, `short_commit`, `branch` and repo-relative `excludes`. After approval, choose search areas from the pinned tree. Prior reports and ADRs require authorization.

## Research

Give researchers their role file and relevant questions from the brief, both commit forms, exclusions, `{workflow.file_budget}`, `{workflow.history_budget}` and `{workflow.validation}`. Include the repository path only if needed. Omit ambient project instructions and working-tree state when the harness permits.

- `./codebase-locator.md` finds relevant locations by search.
- `./codebase-analyzer.md` traces behavior and dependencies.
- `./codebase-historian.md` investigates origins and decisions.
- `./codebase-verifier.md` independently checks logged claims.

When `{workflow.subagent_models}` is set, use its first available entry for analysis and history and its last for location and verification.

## Per-question assembly and verification

Write each `## <n>. <question>` section as its digests land, using only digest facts and citations (`path:line (symbol) @ sha`; `sha "subject" #pr`). Keep every cited call site in `what touches X` sections.

1. Log claims in `claims.md` via `recon_kit.py log "{doc_workspace}" --type claim --stdin` using `ref=[n] status=unverified kind=<code|history> — <sentence with citation>` with sequential `n` across the run, selecting claims per `{workflow.validation}` in `./verification.md` (at `normal`, include all claims from locator-only questions alongside key claims).
2. Run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" anchors "{doc_workspace}/<folder name>.md" --repo "<repository>" --at <commit>`. Resolve failed anchors. Treat symbol proximity as a hint and judge support from the code.
3. Dispatch `codebase-verifier` on the question's ledger lines, append verdicts (`--by verifier`), and apply corrections per `./verification.md`. A question closes when `anchors` exits `0` and every `ref` has a verifier verdict.

## Connections and decisions

Explain where answers intersect when it helps the reader trace behavior. Verify consequential historical decisions against commit or PR evidence. In interactive runs, offer to document an uncovered decision as `adr-<decision-slug>.md` beside the code or in `docs/decisions/`. Log the user's decision and write only with approval.

## Calling document

After the shared closeout, link the report under References in any calling file the user named (or offer to link it when `{doc_workspace}` sits inside a parent folder with a `<parent>/<parent>.md` file).
