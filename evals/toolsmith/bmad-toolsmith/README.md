# Smithy (`bmad-toolsmith`) Eval Suite

Clean-room behavioral and trigger evals for Smithy ([skills/toolsmith/bmad-toolsmith](../../../skills/toolsmith/bmad-toolsmith/SKILL.md)).

## Files

- `cases.json`: 17 tiered single-turn clean-room scenarios (`11` `regression`, `6` `capability`) combining Tier-0 deterministic `checks[]` (file invariants, `check_skill.py`, `list_templates.py`, `render_skill.py`) with crisp, atomic LLM-as-judge `rubric[]` assertions:
  - **Build & shapes:** `build-plan-approval-gate-doc-template` (`regression`), `build-doc-template-and-agent-handoff` (`capability`, end-to-end single-skill module agent + `bmad-facilitate` document template), `build-plain-skill-inline-shell-anti-slop` (`regression`), `build-agent-persona-concrete-no-buzzwords` (`regression`), `build-memory-agent-modern-templates` (`capability`), `build-rendered-workflow-jinja-hygiene` (`capability`).
  - **Package, logs, migrate, edit:** `package-multi-skill-module` (`capability`), `logs-mine-candidates-and-pitfall-readonly` (`regression`), `migrate-legacy-module-plan-readonly` (`regression`), `edit-scoped-apply-plain-language` (`regression`).
  - **Convert, review, cut, validate:** `convert-cursor-rule-strips-host-and-slop` (`regression`), `review-cringy-multifile-skill` (`regression`, 7-file stacked-defect workflow), `convert-cringy-multifile-to-bmad` (`capability`, in-place rebuild of the 7-file workflow), `review-cringy-bloated-agent` (`capability`, hand-rolled 6-phase ADR interview agent), `review-over-scripted-and-toggle-rules` (`regression`, anti-false-positive precision check), `cut-strips-slop-keeps-rules-and-protected` (`regression`), `validate-broken-skill-readonly` (`regression`).
- `triggers.json`: 48 trigger queries (`23` positive covering every Smithy route and shape, `25` vocabulary-sharing near-miss distractors covering `bmad-eval`, `bmad-customize`, `bmad-facilitate`, `bmad`, `bmad-agent-dev`, `bmad-code-review`, `bmad-retrospective`, and sibling skills).
- `files/`: Compact fixtures staged into each clean room (`config.toml`, `branch-risk-notes.md`, `acme-changelog/`, `acme-release-check/`, `api-review.mdc`, `cringy-workflow-skill/`, `cringy-bloated-agent/`, `over-scripted-skill/`, `wordy-skill/`, `broken-skill/`, `session-logs/`, `legacy-v6-module/`).

## Running

Pass `--project-root "$PWD"` when running from a worktree so fixture resolution targets this suite. Record subject and judge harnesses in gitignored `_bmad/custom/bmad-eval.user.toml` or pass `--harness <file.json>`.

```bash
# 1. Trigger accuracy (--runs-per-query 3 to inspect variance)
uv run skills/toolsmith/bmad-eval/scripts/run_triggers.py \
  --skill-path skills/toolsmith/bmad-toolsmith \
  --queries evals/toolsmith/bmad-toolsmith/triggers.json \
  --project-root "$PWD" \
  --output-dir .eval-results/toolsmith \
  --runs-per-query 3

# 2. Clean-room scenarios (--runs 1 for smoke check, --runs 3 for pass@3 / pass^3)
uv run skills/toolsmith/bmad-eval/scripts/run_evals.py \
  --cases evals/toolsmith/bmad-toolsmith/cases.json \
  --skill-path skills/toolsmith/bmad-toolsmith \
  --project-root "$PWD" \
  --output-dir .eval-results/toolsmith \
  --mode quality --runs 1 --workers 3 --timeout 300

# 3. Grade Tier-0 checks + cross-family LLM-as-judge rubrics
uv run skills/toolsmith/bmad-eval/scripts/grade_evals.py \
  .eval-results/toolsmith/<run-dir> \
  --cases evals/toolsmith/bmad-toolsmith/cases.json \
  --project-root "$PWD" \
  --judge <judge-harness>

# 4. Aggregate scoreboard + static HTML triage viewer
uv run skills/toolsmith/bmad-eval/scripts/aggregate_benchmark.py \
  --runs .eval-results/toolsmith/<run-dir>/skill \
  --cases evals/toolsmith/bmad-toolsmith/cases.json \
  --report-dir .eval-results/toolsmith/<run-dir>/report
```
