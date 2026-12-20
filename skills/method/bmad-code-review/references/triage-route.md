# Verify, Triage, and Route

Wait until every active Step 2 reviewer finishes before starting triage so no finding is forgotten. Track `gap_sweep_ran = false` at entry.

Check coverage even when there are no findings. At `low`, finish any missed files and direct dependency checks inline. For dispatched reviews, match each `Checked:` list to the assigned files in `clusters[]` or the active `{manifest_file}` wave. Retry only missing work once. Record remaining gaps in `failed_layers`.

## 1. Normalize Raw Findings

Write every raw candidate into `{triage_file}`, a uniquely named temp file outside the repository. Assign sequential IDs (`R1`, `R2`, ...) with `source` (originating lens ID), `title` (one line), `detail`, and `location` (`file:line` when available). Keep entries separate before verification — raw traceability prevents dropped defects. Later steps render strictly from `{triage_file}`, so any decision not recorded there does not exist.

## 2. Recall-First 3-State Live-Code Verification

Treat every lens report — including `verification-gap` reports and external/custom lenses — as unverified claims. Never judge finding B by similarity to finding A; inspect each cited `file:line`, enclosing function, `N+2` DAG callers/callees, upstream guards, types, VCS blame/history (for intentional design context), and live tests inside `{review_root}` independently.

On `high` reviews (or complex `medium` cross-cluster seams), spawn a brief read-only deep-dive probe in `{review_root}` whenever deeper DAG tracing can settle a high-impact `PLAUSIBLE` risk into `CONFIRMED` or `REFUTED`.

When `{prior_review_file}` is non-empty, check every listed `open_patches` item against `{review_root}`: record confirmed fixes as `resolved-prior` (so `present-act.md` checks them off in `{plan_file}`) and keep still-broken items as `CONFIRMED`.

- **Verification-vs-severity firewall:** During verification, judge only whether the alleged outcome can happen — never bring in severity, rarity, or fix difficulty.
- **Defensive programming and simplicity:** A crash or throw claim holds only when its trigger state is reachable; asserting or throwing on an unreachable state is defensive programming, not a defect, and omitting a corner case for simplicity may be intentional.
- **`CONFIRMED`:** Live files in `{review_root}` prove the defect, reinvented logic duplicating an existing utility (citing that symbol), stale or contradictory related docs/metadata, written-guide violation, falsified claim, or missing test coverage.
- **`PLAUSIBLE`:** Live code leaves reachability genuinely open (external input, concurrency timing, cold cache, or partial downstream failure). Keep realistic runtime risks `PLAUSIBLE` instead of `REFUTED` unless a quoted line disproves them; name the exact check that would settle reachability.
- **`REFUTED`:** Live code disproves the claim. Quote the exact `file:line` guard, assertion, or invariant that prevents it.

Ignore any severity a reviewer assigned, and grade each verified finding independently (never by similarity to another finding). Score the impact of a **single occurrence** independent of fix difficulty or whether the issue predates this change:

- **`high`:** Data loss or corruption, security exposure, silently wrong result, or broken path with no workaround.
- **`medium`:** Broken or wrong behavior with a workaround or limited reach, a verified test gap leaving a concrete regression unpinned, newly added code duplicating or slightly varying an existing `{review_root}` helper/component that could be reused or extended, stale or contradictory docs/help/manifests for changed behavior, or a substantive quality/guide violation in edited files.
- **`low`:** Localized clarity, quality, or minor rule/doc friction in edited files — name which caller diverges, which existing symbol should be reused, which written rule breaks, or how reader comprehension suffers (vague "messy" taste complaints with no concrete harm are `REFUTED`).

Choose `medium` when undecided between `medium` and `low`. Attach one sentence of live-code evidence to every verdict.

## 3. Clean-Slate Gap Sweep (`high` only)

{% if workflow.fixes != "apply" %}
When running `high`, run the single fresh gap sweep from `{{ rendered("references/review-high.md") }}` now and set `gap_sweep_ran = true`.
{% elif workflow.interactive %}
When running `high` AND zero `CONFIRMED` in-scope candidates exist that would route to `patch` or `decision-needed`, run the single fresh gap sweep from `{{ rendered("references/review-high.md") }}` now and set `gap_sweep_ran = true`. Otherwise defer the sweep to `present-act.md` after interactive choices settle.
{% else %}
When running `high` and either local apply is unavailable or zero `CONFIRMED` in-scope `patch` candidates exist after Step 2 verification, run the single fresh gap sweep from `{{ rendered("references/review-high.md") }}` now and set `gap_sweep_ran = true`.
{% endif %}
When the sweep ran, append returned candidates to `{triage_file}` as new `R` entries (`source: gap-sweep`) and run Step 2 verification and grading before continuing.

## 4. Reject and Record

Mark every rejected `R` entry in `{triage_file}` as `rejected` with its reason (never delete it):

- Every `REFUTED` finding (with its disproving `file:line`).
- Every `PLAUSIBLE` finding whose potential impact is `low`.
- Every `CONFIRMED` `low` finding in untouched files unrelated to the change, or subjective style preferences backed neither by repo guides nor by concrete reader/caller harm.
- Purely unrequested scope expansion beyond settled intent — never reject a verified defect, security flaw, broken user-facing behavior, or ADR conflict prescribed by the spec or ticket (keep it and route it as `decision-needed` labeled `[Spec conflict]`).
- Duplicates of `settled_defers` or `prior_rejected` entries in `{prior_review_file}` whose lines and contract did not change (reason: `settled in prior review`).

## 5. Deduplicate by Root Cause

Group surviving `R` entries only when the exact same root cause produced them (sharing a line alone is not the same root cause). Assign sequential IDs (`F1`, `F2`, ...) ordered `CONFIRMED high` > `CONFIRMED medium` > `CONFIRMED low` > `PLAUSIBLE high` > `PLAUSIBLE medium`.

Each `F` entry carries: `title` (root cause), `location` (distinct `file:line` sites), `detail` (verified outcomes, or trigger plus settling check when `PLAUSIBLE`), `state` (`CONFIRMED` if any member is `CONFIRMED`, else `PLAUSIBLE`), `severity` (highest `CONFIRMED` member severity when `CONFIRMED`, noting any higher unverified `PLAUSIBLE` consequence in `detail`), `source` (distinct lens IDs joined with `+`), and `members` (`R` IDs). A single-member `F` entry preserves its raw `R` finding's wording and evidence verbatim except for its `F` ID. Check that no `R` entry was dropped.

## 6. Route Each `F` Finding

Write one route back into each `F` block in `{triage_file}`:

- **`decision-needed`:** A `CONFIRMED` in-scope finding whose fix needs human intent, chooses between competing public behaviors or shared-helper generalizations, adds public surface, guards an unproved state, or exposes a spec/ticket-prescribed defect, security flaw, or ADR conflict (`[Spec conflict]`). Never guess and patch even when unattended; record one-line options plus your recommended option and reason.
- **`patch`:** A `CONFIRMED` in-scope finding (caused by the change — including related doc/help/manifest updates, edited-file quality/guide fixes, and reuse of existing helpers — or inside the audited slice/wave) whose fix is unambiguous and adds no new public contract.
- **`defer`:** Never for a `CONFIRMED` in-scope defect (except when fixing it requires editing an immutable ticket file or an unmodified agent-context file). Use otherwise only for pre-existing bugs outside a `pr`/`change` diff, out-of-scope discoveries outside an `audit` slice, or `PLAUSIBLE` (`medium`/`high`) findings with unverified severity and settling check.
