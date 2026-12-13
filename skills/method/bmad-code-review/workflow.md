{% if workflow.review not in ("quick", "thorough", "cross-model") %}
{{ halt("workflow.review must be quick, thorough, or cross-model, not " ~ workflow.review) }}
{% endif %}
{% if workflow.presentation not in ("interactive", "handoff") %}
{{ halt("workflow.presentation must be interactive or handoff, not " ~ workflow.presentation) }}
{% endif %}
{% if workflow.fixes not in ("prompt", "apply", "handoff", "report") %}
{{ halt("workflow.fixes must be prompt, apply, handoff, or report, not " ~ workflow.fixes) }}
{% endif %}
# Code Review

Review a code change against its ticket, plan, or stated intent and engineering lenses, verify every finding against real callers, and record or act on verified defects.
{% if workflow.fixes in ("handoff", "report") %}

Inspection-only run: leave all repository files (including `{plan_file}`) untouched, and skip builds, tests, and quality gates.
{% endif %}
{% if workflow.presentation == "handoff" %}

Headless run: never pause or ask for user input; take the default at each decision point, or stop and report what is missing.
{% endif %}
{% if workflow.activation_steps_prepend or workflow.persistent_facts or workflow.activation_steps_append %}

## On activation
{% if workflow.activation_steps_prepend %}

Run in order before starting:

{{ workflow.activation_steps_prepend }}
{% endif %}
{% if workflow.persistent_facts %}

Hold as standing context (`file:` entries name paths or globs under `{project-root}` to read):

{{ workflow.persistent_facts }}
{% endif %}
{% if workflow.activation_steps_append %}

Run in order before resolving the target:

{{ workflow.activation_steps_append }}
{% endif %}
{% endif %}

## 1. Resolve target and contract

Act on the triggering request and conversation first: a PR (`gh pr view`), commit, branch, commit range, staged or uncommitted diff, file list, ticket ref, or plan file.
{% if workflow.presentation == "interactive" %}

When no target was named, check in order and stop at the first match:

- Run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" status`. On exit `0` with rows in `review` state, offer those tickets plus another target and wait for the user's pick.
- If `HEAD` is off the default branch, confirm reviewing this branch against the default branch.
- Otherwise ask the user what to review and wait for their answer.
{% else %}

When no target was named, diff the current non-default branch against the default branch; if `HEAD` is on the default branch, stop and report that no review target was identified.
{% endif %}

On every review, read root and touched-directory `AGENTS.md` (or equivalent), plus `REVIEW.md` from the base/default branch (`git show <base>:REVIEW.md`, falling back to the working tree if local-only, else `.github/copilot-instructions.md`), honoring its `Always check` and `Skip` rules. Read `CONTRIBUTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, or `SECURITY.md` when triggered by the changed files.

For a bare ticket ref, run `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" find <ref>`; for a `{plan_file}` with frontmatter `ticket`, pass the plan's parent folder (`find <folder> <ref>`) so plans outside the active initiative resolve in their own tree. Use the result to resolve `{ticket_file}` (story file, else epic file plus entry fields) and `{plan_file}`, then read `{ticket_file}`, any existing `{plan_file}` (do not create one if absent), and any `{plan_file}` frontmatter `context:` files.

Open `{ticket_file}` `sources:` or `companions:` only for cited sections, and keep all ticket files untouched. Assemble the verbatim contract: traced `REQ`, `CAP`, `INV`, and `OKR` IDs (noting any undeclared ID), acceptance criteria or frozen intent block, or the user's stated goal.

Resolve the diff:

- Plan with non-empty `baseline_revision` (other than `NO_VCS`): diff every change since `baseline_revision`, untracked files included.
- Branch diff: diff from the merge-base (`<base>...HEAD`) so newer base commits do not appear reverted.
- Empty diff: stop and report that there is nothing to review.
{% if workflow.presentation == "interactive" %}

If the diff exceeds about 3,000 lines, offer to chunk the review by file group and wait for agreement.
{% endif %}

## 2. Run review
{% if workflow.review == "quick" %}

Read `{{ rendered("references/review-lenses.md") }}` and inspect the diff, named caller files, relevant tests, `AGENTS.md`, base-branch `REVIEW.md` (or `.github/copilot-instructions.md`), and contract inline in one pass without launching subagents.
{% else %}

Stage the diff to a unique temp file outside the repo when needed, then launch one synchronous blind reviewer subagent with pointers only:

{% if workflow.review == "cross-model" %}
- Target model: dispatch on a second model family when the host supports model selection (otherwise use the default model and note the fallback).
{% endif %}
- Instructions: `{{ rendered("references/review-lenses.md") }}`
- Pointers: the diff path (or exact `git diff` range), named caller files, verbatim ticket or plan contract, `AGENTS.md`, and base-branch `REVIEW.md` (or `.github/copilot-instructions.md`) when present.
- Constraints: omit your own hypotheses or author rationale; inspection only (no file edits, skills, or nested subagents).

If subagents are unavailable, read `{{ rendered("references/review-lenses.md") }}` inline and note that isolated review was unavailable.
{% endif %}

## 3. Verify and triage

Verify each candidate finding independently against surrounding code, callers, and upstream guards; a guard or throw on an unreachable state is defensive code, not a defect. Drop false positives and low-value churn that adds complexity without clear gain.

Keep **Spec** defects ahead of **Standards** defects, ordered by impact (`high`: data loss, security exposure, silently wrong result, or broken requirement without workaround; `medium`: broken path with workaround or missing regression coverage; `low`: simple localized fix). Route each survivor:

- **`decision-needed`:** ambiguous intent or public-surface trade-off needing human choice; state options and a recommendation, and never guess a patch.
- **`patch`:** unambiguous in-scope defect or missing test introduced by this change.
- **`follow-up`:** genuine pre-existing bug outside this change's scope, or an unverified medium or high concern (noting what would settle it); verified defects caused by this change stay `patch` or `decision-needed`.

## 4. Record and present

Keep ticket and plan `status` unchanged; only the user or orchestrator marks a ticket `done`.
{% if workflow.fixes == "apply" or (workflow.fixes == "prompt" and workflow.presentation == "interactive") %}

When `{plan_file}` is set and already exists on disk (never create a new plan file), append a dated `### YYYY-MM-DD` block under `## Code Review` (creating the section at the end if absent) before applying fixes:

- Summary line (`Clean review — no defects found.` or counts by bucket)
- Unchecked `- [ ] [Review][Decision]` and `- [ ] [Review][Patch]` bullets (Spec first, then Standards) with `[file:line]` and traced IDs
- One-line `Follow-ups:` bullets inside the same block when genuine out-of-scope issues exist

Present the summary in chat with clickable file links (keeping `[file:line]` inside `{plan_file}`), listing Spec before Standards, or stating plainly that no defects were found.
{% else %}

Leave `{plan_file}` and all repository files untouched. Present the summary in chat with clickable file links, listing Spec before Standards, or stating plainly that no defects were found.
{% endif %}
{% if workflow.presentation == "handoff" %}

Include every `decision-needed` item (with options and recommendation), `patch` item (with location and fix), and `Follow-ups:` bullet directly in the response text so readers without file access have the full deliverable.
{% else %}

If `decision-needed` items exist, walk through them with their options and wait for the user's call so each resolves to `patch`, `follow-up`, or dropped.
{% endif %}

## 5. Handle patches
{% if workflow.fixes == "handoff" %}

Write one self-contained Markdown handoff block for a coding agent naming the base and head SHAs (or uncommitted state on base). For each `patch` finding, state the defect, evidence, touched files or symbols, expected outcome, and verification check; list unresolved `decision-needed` items and `Follow-ups:` separately as out of scope. Because no checks ran, do not claim a fix works or a test passed.
{% elif workflow.fixes == "report" %}

Leave repository files (including `{plan_file}`) untouched and end after presenting the report.
{% elif workflow.fixes == "apply" %}

Apply every verified `patch` finding without touching `decision-needed` or `Follow-ups:` items. Run relevant scoped checks and tests after editing, check off applied patch bullets in `{plan_file}` when it exists on disk, and summarize what changed and what ran.
{% elif workflow.presentation == "interactive" %}

When verified `patch` findings exist, ask whether to (1) apply all patches and re-verify, (2) walk through each patch individually, or (3) leave them recorded as-is, and wait for the user's choice. When applying, check off completed patch bullets in `{plan_file}` when it exists on disk and report verification results.
{% else %}

Because no human is present to confirm patches, leave all repository files (including `{plan_file}`) untouched and keep each verified `patch` finding in the report with its exact location and concrete fix.
{% endif %}

To change persistent review defaults (`workflow.review`, `workflow.presentation`, `workflow.fixes`, `workflow.extra_review_lenses`), invoke the `bmad-customize` skill.
{% if workflow.on_complete %}

## On complete

{{ workflow.on_complete }}
{% endif %}
