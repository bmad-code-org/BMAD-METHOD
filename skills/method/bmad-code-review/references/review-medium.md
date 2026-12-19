# Medium Review

Run all active medium lenses as a minimum isolation floor over `{review_root}`, scaling out across clusters and seams when target size or risk calls for it. Keep repository files untouched and tag every returned candidate with its lens `id`.

## Lenses

{{ workflow.medium_lenses }}

## Dispatch and Scale-Out

- Leave `{{ rendered("references/review-two-pass.md") }}` unread in this parent session so reviewer isolation stays intact. Omit author summaries or reassuring phrases from launch prompts.
- Check each lens's `Run only when:` gate first; skip unmet lenses and announce each skipped lens and why before dispatching active ones.
- **Scale beyond one reviewer when needed:** On `focused` changes, one fresh reviewer covers the whole diff. On `sharded` diffs or `slice`/`campaign` audits, fan out parallel reviewers partitioned by `clusters[]` (or the active wave in `campaign-manifest.md`), plus one cross-cluster seam reviewer tracing contracts across cluster boundaries and domain specialists where risk triggers or `{focus_directive}` call for them.
- Substitute absolute paths and VCS refs for `{review_root}`, `{diff_file}`, `{manifest_file}`, `{claims_file}`, `{intent_file}`, `{plan_file}`, `{ticket_file}`, `{pr_threads_file}`, `{focus_directive}`, `{prior_review_file}` (Pass 2 only), `rule_files` (`read_path`s), and `{project-root}` — never paste raw diff bytes inline.
- Launch every active subagent synchronously in parallel (spawning all lenses before reacting to any reply). Run custom CLI/bash lens recipes as written with their `id`.
- **Model routing:** When the selected level sets a `Reviewer target`, route subagent lenses through it if supported (falling back to session-model host subagents with a note). Otherwise keep every subagent lens at the same model capability as the current session.

## Completeness Check, Fallback, and Failures

- **Coverage gate:** Compare every reviewer's `Checked:` footer against assigned `clusters[]` / `{manifest_file}` units before starting triage. Re-dispatch any skipped cluster once, or append uncovered units to `failed_layers` — never count uninspected files as clean.
{% if workflow.interactive %}
- **No subagents available:** Write one standalone `<stem>-<lens-id>.md` prompt beside `{plan_file}` (or inside `{{ initiative_folder }}/` without a plan). Because that chat shares no filesystem with this one, inline every referenced file verbatim while leaving remaining lines unchanged (keeping Pass 1, Pass 2, and claims separated). Halt so the user can run each prompt in a fresh session (ideally a different LLM) and paste findings back.
{% else %}
- **No subagents available:** Stop immediately and report blocking condition `no subagents`.
{% endif %}
- **Lens failure:** When a lens errors, times out, or flags an unreadable input or protocol file, append its name to `failed_layers` and keep going with healthy results. Explicit `No findings.` replies with a valid `Checked:` line are healthy clean passes.
