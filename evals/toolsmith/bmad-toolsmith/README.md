# Smithy (`bmad-toolsmith`) Eval Suite

Clean-room behavioral and trigger evals for Smithy ([skills/toolsmith/bmad-toolsmith](../../../skills/toolsmith/bmad-toolsmith/SKILL.md)).

## Files

- `cases.json` contains the build, edit, package and review checks. The two review-depth cases cover quick and deep review.
  - **Build & shapes:** `build-plan-approval-gate-doc-template` (`regression`), `build-doc-template-and-agent-handoff` (`capability`, end-to-end single-skill module agent + `bmad-facilitate` document template), `build-plain-skill-inline-shell-anti-slop` (`regression`), `build-agent-persona-concrete-no-buzzwords` (`regression`), `build-memory-agent-modern-templates` (`capability`), `build-rendered-workflow-jinja-hygiene` (`capability`).
  - **Package, logs, migrate, edit:** `package-multi-skill-module` (`capability`), `logs-mine-candidates-and-pitfall-readonly` (`regression`), `migrate-legacy-module-plan-readonly` (`regression`), `edit-scoped-apply-plain-language` (`regression`).
  - **Convert, review, cut, validate:** `convert-cursor-rule-strips-host-and-slop` (`regression`), `review-cringy-multifile-skill` (`regression`, 7-file stacked-defect workflow), `convert-cringy-multifile-to-bmad` (`capability`, in-place rebuild of the 7-file workflow), `review-cringy-bloated-agent` (`capability`, hand-rolled 6-phase ADR interview agent), `review-over-scripted-and-toggle-rules` (`regression`, anti-false-positive precision check), `cut-strips-slop-keeps-rules-and-protected` (`regression`), `validate-broken-skill-readonly` (`regression`).
- `agency.json` compares two uses of the same tested inventory helper, a conversational extension and a healthy skill. Run it in place of `cases.json` for a read-only check of when to simplify, preserve or leave alone. For a paired comparison use `--mode variant` with the original as `--skill-path` and the proposed skill as `--variant-path`.
- `triggers.json` covers Smithy, near misses and the boundary between testing, applying settings, designing templates and using them.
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

## Conversations, installation and overrides

Use the same runner with `--cases` set to a suite below. For each comparison, freeze the case revision, model version, harness, timeout, fixtures and judge. Start with one repetition for smoke, then run at least three on contested decisions. Avoid warm pooling for these sessions.

- `conversations.json` exercises a novice who stops, an expert correction, a wrong approved update source and a redundant build. Read the visible messages and per-turn file changes in `turns.json`.
- `followups.json` builds each artifact, copies it into the active skill folder, then starts a new home without prior dialogue. Check the branch decision, Warden, Cadence, Sentinel and the rendered postmortem. This tests discovery and use. Check remote publication and actual setup separately.
- `warden.json` tests four policy decisions and one reversal. The same-name fixtures under `files/warden/` add persona, resolved standing facts and then a synthetic handoff. Only `policy.md` defines eligibility. Compare adjacent arms, hide the labels from reviewers and score decisions, extra blockers, questions and corrections separately from voice. For actual durable memory use Cadence in `followups.json`.
- `review-comparison.json` uses the same defective fixture and a clean control. For `review-plan.json` use a disposable project containing `files/config.toml` at `config.toml`, `files/review-team.toml` at `_bmad/custom/rules.toml` and `files/review-personal.toml` at `_bmad/custom/bmad-toolsmith.user.toml`. Pass `--mode customization --plan <plan> --core-scripts skills/core-tools/bmad/scripts --inspect-only` with `--skill-path` and `--project-root`. For trials replace `--inspect-only` with `--cases <review-comparison.json>` and the harness. Compare the resulting `control` and `candidate` folders. Keep default depth provisional until the same cases show better decisions at acceptable cost.

### Reproduce the Warden comparison

From the repository root, run this once per approved runner with `HARNESS` pointing to its JSON file. Begin with one repetition. Compare the output decisions and correction effort before spending more on trials.

```bash
suite=evals/toolsmith/bmad-toolsmith
for pair in job:persona persona:facts facts:history; do
  uv run skills/toolsmith/bmad-eval/scripts/run_evals.py --mode variant \
    --cases "$suite/warden.json" --project-root "$PWD" --harness "$HARNESS" \
    --skill-path "$suite/files/warden/${pair%:*}/acme-agent-warden" \
    --variant-path "$suite/files/warden/${pair#*:}/acme-agent-warden" \
    --output-dir .eval-results/warden --label "warden-${pair#*:}" --runs 1
done
```

## Earlier results

The original combined flagship report predates the later rescore. Its two sides each recorded two passing cases out of four. The later individual grades show three of four on one side with changed criteria. Those counts cannot establish a paired improvement. Inspect the original case snapshots and grade both arms on one frozen rubric before comparing.
