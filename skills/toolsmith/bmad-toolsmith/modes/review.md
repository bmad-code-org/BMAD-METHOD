# Review

Write only the Markdown report. Inspect target scripts and tests as text. If execution is needed, run trusted code in a disposable copy outside the project so even caches stay out of the original. The user chooses which findings to apply. Bare paths resolve from `{skill-root}`.

## Target Scope

Recover `{reports_folder}`, `{workflow.review}`, and `{workflow.review_model}` via the customization and reports folder instructions in `SKILL.md` if they left context. Set `{target}` to one of:

- **Single skill folder:** a directory holding `SKILL.md`.
- **Module folder:** enumerate the record and its member folders. Run pre-pass on each. For all depths, treat each member folder as `{target}` for cold reading and skill checks. Check the record separately for structure, including on `low`. On `medium` and `high` give structure the record files and their pre-pass alongside member results. On `high` check trigger collisions across the module.
- **Skill diff or PR changes:** applies when Smithy is asked to review skill changes in recent edits, a branch, or a PR (general code PR diffs remain `bmad-code-review`). List touched skill folders from the diff and run pre-pass on each surviving skill. For a deleted skill, inspect and pre-pass its base revision in a disposable tree. Check current callers, registration, docs, help, tests and evals for gaps.

## Pre-pass

On `medium` and subagent `high` reviews, run `uv run "{skill-root}/scripts/prepass.py" "<skill-folder>"` on each target skill folder before launching lenses.

On `low` reviews and inline `high` fallback (when subagents are unavailable), complete the inline cold pass first, then run `prepass.py` (and evaluate adaptive `high` conditions) immediately afterward so cold reading stays unbiased.

For skills that converse or write, check direct activation with Core, a document in a different language and the first sentence back in chat. Flag duplicate lookups and copied fallback instructions. Verify every frontmatter key and machine heading survives translation.

Use a disposable project with only shipped defaults for rendering. Point `--project-root` at that copy. Test permitted local overrides separately and label them. On `high` reviews, whenever a target `SKILL.md` invokes `render_skill.py` and `{project-root}/_bmad/scripts/render_skill.py` exists, run `uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "<scratch-project>" --skill "<skill-folder>" --require-version 4` once as shipped and once per allowed value of each selector via `--set workflow.<key>=<value>`, passing any errors or rendered branch diffs to `lenses/lens-structure.md`.

## Review Levels

Honor the requested depth (`quick` means `low` and `thorough` means `high`), else use `{workflow.review}`, default `medium`. Keep the stated coverage and report gaps. At high depth verify relevant install, override and upgrade interactions.

Trace a representative claim from input through the source, decision and output. Include missing input and side effects. Check a healthy path for false positives. Consider simpler ways to meet each consumer’s obligations. A necessary step on one path may be needless on another. Make repairs conditional on retention.

When a prompt names a reviewer model or `{workflow.review_model}` is non-empty, route subagent lenses through that target if the host supports it, falling back to session-model host subagents with a note when unavailable. Pass absolute file paths and pre-pass JSON to subagents; never paste raw target files inline.

- **`low` (fast inline two-pass, zero subagents):**
  1. **Cold pass:** start at each skill’s `SKILL.md` and read it and every referenced skill file in full as a first-time model handling realistic requests, noting execution traps, dead ends, or rules a bare model already handles.
  2. **Standards pass:** run `prepass.py`, load and read `canon.md` and `lenses/standards.md` in full, combine with the `prepass.py` JSON, and verify every finding against live files before emitting the routed report below.
- **`medium` (default — fresh 2-lens + 3-state verification):**
  - Launch two fresh subagents in parallel (`lenses/lens-craft.md` and `lenses/lens-structure.md`; shard per skill on a module). Pass each the pre-pass JSON, `{target}`, `{project-root}`, the return contract below, and absolute paths to its lens file, `canon.md`, and `lenses/standards.md`.
  - When subagents are unavailable, run both lenses sequentially inline and note the fallback.
- **`high` (deep adaptive multi-angle + cold simulation + gap sweep):**
  - Evaluate each adaptive `Run only when` condition first, announce skipped lenses and reasons, then launch all active fresh subagents synchronously in parallel before reading any reply:
    1. **`cold-consumer`:** pass the member skill paths, the return contract, and the absolute path to `lenses/lens-cold-consumer.md`. **Withhold** `canon.md`, `lenses/standards.md`, and pre-pass JSON so execution reading stays unbiased.
    2. **`craft`:** pass `{target}`, pre-pass JSON, the return contract, and absolute paths to `lenses/lens-craft.md`, `canon.md`, and `lenses/standards.md`.
    3. **`structure`:** pass `{target}`, pre-pass JSON, any `render_skill.py` selector check output, the return contract, and absolute paths to `lenses/lens-structure.md`, `canon.md`, and `lenses/standards.md`.
    4. **`scripts-and-tests`** *(Run only when `has_scripts` is true or `tests_dir` contains test files)*: pass `{target}`, `{project-root}`, pre-pass JSON, the return contract, and absolute paths to `lenses/lens-scripts-tests.md`, `canon.md` and `lenses/standards.md`.
    5. **`ecosystem-and-evals`** *(Run only when `{project-root}` contains `docs/`, `README*`, sibling skills, a module record, or `evals_dir` files)*: pass `{target}`, `{project-root}`, pre-pass JSON, the return contract, and absolute paths to `lenses/lens-ecosystem-evals.md`, `canon.md`, and `lenses/standards.md`.
  - When subagents are unavailable, run `cold-consumer` inline first (before running `prepass.py`, evaluating adaptive conditions, or reading `canon.md` or `lenses/standards.md`), then run `prepass.py`, evaluate adaptive lenses, run remaining active lenses inline, and note the fallback.

## Lens Return Contract

Lenses inspect only, leave every repository file untouched, and emit **no severity, priority, or ranking** (severity is assigned independently during verification). An empty `findings` array with a passing verdict is valid; never pad to hit a count.

Each subagent lens returns only this JSON in-context, never as a file:

```json
{
  "lens": "cold-consumer | craft | structure | scripts-and-tests | ecosystem-and-evals | gap-sweep",
  "verdict": "<one line for this lens>",
  "checked": ["<paths read in full>"],
  "findings": [
    {
      "id": "<lens>-<n>",
      "title": "<short>",
      "location": "<file:line-or-region>",
      "evidence": "<quoted line or observed live behavior>",
      "impact": "<what breaks, drifts, or wastes context>",
      "recommendation": "<minimal fix or settling check>"
    }
  ]
}
```

`lenses/lens-craft.md` also adds `proposed_smallest` and `predicted_delta` on cut proposals.

## Verify, Triage, and Present

- On `medium` and `high`, wait for every active lens to complete, then load and read `lenses/review-triage.md` in full and follow it to enforce the coverage gate, run 3-state live verification, run the single clean-slate gap sweep (`high` only), route findings, and write the report.
- On `low`, verify each finding against live files, sort `CONFIRMED` findings by severity into `decision-needed` and `fix` (plus `measure` for `PLAUSIBLE` behavioral/cut risks), present in chat, and write the same Markdown report to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill-or-module>-review.md`.

Offer `modes/edit.md` for `fix` or `decision-needed` items, `modes/cut.md` for agreed prose cuts, and a `bmad-eval` conversation for `measure` items or trigger/behavioral risks; apply none unasked.
