# Codebase Recon

Investigate a git repository at one pinned commit and answer each approved factual question from code and git history, with every claim cited to a line or commit and no recommendations.

## Question shapes and roles

- **Four shapes:** `how does X work`, `why is X this way`, `where does X live`, `what touches X`.
- **Test coverage:** when the ask came from a ticket, spec, or goal, include one question on how that area is tested.
- **Role briefs:**
  - `references/codebase-locator.md` — search-only, one per repository area, run first over all questions.
  - `references/codebase-analyzer.md` — answers one question within `{workflow.file_budget}` files.
  - `references/codebase-historian.md` — follows a `why` question's cited lines through git history within `{workflow.history_budget}` commits, or dates two parallel patterns found by an analyzer.
  - `references/codebase-verifier.md` — re-checks logged claims independently against git.

## Pre-gate inventory

For the shared inventory run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" inventory "{workflow.research_output_path}" --repo <repository> --exclude "{output_folder}" --exclude "_bmad" --exclude "{workflow.research_output_path}"` (adding `--exclude` for any other folder of plans, specs, or tickets in the repo, because those files reveal the user's goal).

The command returns the pinned `commit`, `short_commit`, `branch`, top-level `areas` (derived from repository layout, never the ask), repo-relative `excludes`, and tracked `adrs` by title. Open a prior recon report or ADR only when the ask names or continues it, because prior documents in context get repeated even when stale.

## Post-gate brief and dispatch

1. Include in the codebase slice of the shared brief:
   - The numbered factual questions with their shapes (never the ask or goal).
   - Full and short `commit`, `{workflow.file_budget}`, `{workflow.history_budget}`, and `{workflow.validation}`.
   - The inventory’s `excludes` list.
   - Repository path only when it differs from the working directory, because a worktree folder name often reveals the task.
2. Spawn every subagent directly in a **fresh context window (never a forked parent conversation, and never through a workflow harness that relays the triggering ask)**, using a subagent type that omits project instruction files and git status when the harness offers one.
3. Give each subagent one message containing:
   - Read in full: `{skill-root}/references/codebase-<role>.md`.
   - Codebase slice of `brief.md` (only its assigned question for an analyzer, historian, or verifier).
   - Its assignment: one area from `inventory`, or specific paths, symbols, and ledger lines copied from digests.
   - Omit `{doc_workspace}` from every prompt so subagents cannot infer the initiative from parent paths or read sibling digests and `claims.md`.
4. When `{workflow.subagent_models}` is set, assign analyzers and historians its first available entry and locators and verifiers its last at the lowest reasoning effort the harness offers.
5. Write every returned digest immediately to `{doc_workspace}/digests/<role>-<question-or-area>[-<n>].md`. Never send a second turn; record unresolved gaps in `## Open questions` as a bounded next ask.

## Per-question assembly and verification

Write each `## <n>. <question>` section as its digests land, using only digest facts and citations (`path:line (symbol) @ sha`; `sha "subject" #pr`). Keep every cited call site in `what touches X` sections.

1. Log claims in `claims.md` via `recon_kit.py log "{doc_workspace}" --type claim --stdin` using `ref=[n] status=unverified kind=<code|history> — <sentence with citation>` with sequential `n` across the run, selecting claims per `{workflow.validation}` in `references/verification.md` (at `normal`, include all claims from locator-only questions alongside key claims).
2. Run `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" anchors "{doc_workspace}/<folder name>.md" --repo <repository> --at <commit>`. Log any failed citation or `symbol_found: false` entry regardless of validation level.
3. Dispatch `codebase-verifier` on the question's ledger lines, append verdicts (`--by verifier`), and apply corrections per `references/verification.md`. A question closes when `anchors` exits `0` and every `ref` has a verifier verdict.

## Optional codebase sections

- **`## Where the answers meet`** (only when two question answers pass through the same method): list each shared method, the questions reaching it, and the checks there that reject a value or throw, reusing the question sections' citations.
- **`## Decisions found`** (only when historians find a commit or PR decision not covered by any listed ADR that is hard to reverse, surprising without context, and the result of a real trade-off):
  - Verify each proposed decision like any other claim.
  - Interactively ask the user whether to write `adr-<decision-slug>.md` (title plus one concise paragraph of context, decision, and why naming the commit, placed beside the code or in `docs/decisions/`), and log each user answer as a `decision`.

## Calling document

After the shared closeout, link the report under References in any calling file the user named (or offer to link it when `{doc_workspace}` sits inside a parent folder with a `<parent>/<parent>.md` file).
