# Review Triage, Verification, and Reporting

Wait for every active review lens to finish before starting triage. Track `gap_sweep_ran = false` and `failed_layers = []` at entry. Bare paths resolve from `{skill-root}`; recover `{reports_folder}` via activation steps 1 and 5 in `SKILL.md` if it left context.

## 1. Coverage Gate

Check coverage per member. Check record-only folders separately under `structure`. Compare each lens’s `checked[]` with its required files.

- `cold-consumer`: each member’s `SKILL.md` plus every reachable skill file it loads (excluding intentionally withheld review-standard files when reviewing `bmad-toolsmith`; note unreachable prompt files as findings rather than lens failures).
- `craft`: every `entry`, `prompt`, and model-read asset in `prepass.py`'s `files[]`, plus `customize.toml` for agents.
- `structure`: every `entry`, `prompt`, and model-read asset in `prepass.py`'s `files[]`, plus `customize.toml`, `bmod.toml`, `help/routing.toml`, `roster.toml` and files in `doc-templates/` wherever present in the skill or record.
- `scripts-and-tests`: every file under `{target}/scripts/` and matching files in `tests_dir`.
- `ecosystem-and-evals`: `{target}/SKILL.md`, matching `evals_dir` files (when present), and searched doc/help/sibling paths.

Re-dispatch any lens that silently omitted target files once (asking it to inspect the omitted paths). Record any lens that still omits files, errors, times out, or returns malformed output in `failed_layers`; never treat uninspected files as clean. Empty `findings: []` with a full `checked[]` list is a healthy clean pass.

## 2. Recall-First 3-State Live Verification and Severity Firewall

Treat every lens candidate as an unverified claim. Keep `{target}` and `{project-root}` strictly read-only during triage: inspect files directly rather than executing target scripts or test runners (which can mutate files or write `__pycache__`). Independently open every cited `file:line` (plus referenced sibling, doc, test, or script files) and assign one verdict:

- **`CONFIRMED`:** Live files prove the craft, structure, execution, script, test, doc, or wiring defect.
- **`PLAUSIBLE`:** Realistic behavioral, trigger-routing, bare-model-lift, or prose-cut risk that static reading cannot settle conclusively; attach the exact `bmad-eval` check (baseline, variant, trigger, or matrix) or runtime check that settles it.
- **`REFUTED`:** Live files disprove the claim, or the item is a vague taste complaint backed by no canon rule, standard, or concrete reader/execution harm; quote the exact disproving `file:line`.

Assign severity independently to each surviving (`CONFIRMED` or `PLAUSIBLE`) finding by single-occurrence impact, ignoring any ranking implied by a lens:

- **`critical`:** Blocks installing, loading, or running; corrupts state or memory; leaks secrets; or misleads into destructive action.
- **`high`:** Broken path or render error, script bug or security flaw, unpinned test regression, multi-hop disclosure break, contradictory rule or execution dead end, broken customization wiring, or missing `Use when` / severe trigger collision.
- **`medium`** — evidence that a reader can miss a required action, rely on stale help, lose coverage or duplicate a maintained implementation.
- **`low`:** Localized clarity, wording polish, or minor advisory improvement backed by a specific rule or reader cost.

## 3. Clean-Slate Gap Sweep (`high` only)

When running `high` and `gap_sweep_ran` is `false`, launch one fresh subagent (or run inline when subagents are unavailable) passing `{target}`, `{project-root}`, `prepass.py` JSON, the return contract from `modes/review.md`, and **only** the brief titles and locations of surviving `CONFIRMED` and `PLAUSIBLE` findings (or `None`). Set `gap_sweep_ran = true`.

Its sole job: hunt for material cross-cutting interactions missed across files, rendered branches, scripts, docs, siblings, or evals. Never repeat or pad (`findings: []` is healthy). Verify every returned candidate through Step 2 before routing; append sweep errors to `failed_layers`.

## 4. Deduplicate and Route

Group surviving findings only when the exact same root cause produced them (joining originating lens IDs with `+`), ordered by severity (`critical` → `low`, `CONFIRMED` before `PLAUSIBLE`). Route each root-cause finding into one bucket:

- **`decision-needed`:** `CONFIRMED` finding whose fix changes behavior, persona, public surface, or design intent; include one-line options plus a recommended option and reason.
- **`fix`:** `CONFIRMED` unambiguous defect (broken path, script bug, test gap, stale doc/help, unused config key, read-cue, slop, or structural defect).
- **`measure`:** `PLAUSIBLE` behavioral, trigger, bare-model-lift, or prose-cut hypothesis (preserving `proposed_smallest` and `predicted_delta` on cut proposals) paired with its settling `bmad-eval` check.

Keep every `REFUTED` item in a compact `Rejected` appendix quoting its disproving `file:line` or reason.

## 5. Present and Save

When `failed_layers` is non-empty, lead both chat output and the saved file with `⚠️ Incomplete review — failed or uncovered: <list>.`

Lead chat with the consequential decisions, fixes and uncertainty. Keep lens coverage and rejected items in the saved report at `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill-or-module>-review.md`.

- **Headline:** executed review level (`low`, `medium`, or `high`), target scope, reviewer model (noting any fallback), and counts (`<D> decision-needed, <F> fix, <M> measure, <R> rejected`).
- **Lens verdicts:** one line per active lens (noting any skipped adaptive lens and why).
- **Routed findings:** grouped under `Decision Needed`, `Fix`, and `Measure` (ordered by severity; each entry showing severity, lenses, location, live evidence, and fix or settling check).
- **`Rejected` appendix:** one line per `REFUTED` candidate with its disproving `file:line` or reason.
