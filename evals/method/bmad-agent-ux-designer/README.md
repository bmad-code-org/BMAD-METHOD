# Sally (`bmad-agent-ux-designer`) Eval Suite

Fast, clean-room single-turn behavioral and trigger evals for Sally (`skills/method/bmad-agent-ux-designer`).

## Files

- `cases.json`: 14 fast single-turn cases (`state_prefix` + staged fixtures) covering greeting/onboarding, conversational advice, out-of-lane redirect, human menu labels, Trigger Map pushback on features, Design Direction comp dissection, Brand Identity broken-`DESIGN.md` triage, Website Design Golden Circle + SEO lane split, System UX Coupling Test, Epic UX read-only inheritance + edge states, UX Audit defect triage, Stitch inbound Missing-States pass, prototype element IDs and measurable QA self-verification, and 3-tier tokens with design-system postures.
- `triggers.json`: 22 trigger queries (`12` positive, `10` near-miss distractors).
- `files/`: Compact fixtures staged into each sandbox (`base.toml`, `with-initiative.toml`, `broken-DESIGN.md`, founder brainstorm dump, parent `ux-system` + epic ticket, React checkout snippet, Stitch HTML export).

## Running

Pass `--project-root "$PWD"` when running from a worktree so fixture resolution targets this suite.

`run_evals.py` only captures clean-room transcripts and workspace artifacts. Grade each captured case against its rubric in a separate pass following `skills/toolsmith/bmad-eval/references/grader.md` (writing `grading.json` per case), and compare multi-run arms using `aggregate_benchmark.py`.

For trigger runs on Claude Code, place execution-tool restrictions such as `--disallowedTools Bash,Write,Edit,Read,Glob,Grep,WebFetch,WebSearch,Agent` inside the recorded harness `command` array (`_bmad/custom/bmad-eval.user.toml` or `--harness` JSON) — not on the `run_triggers.py` command line, which rejects unrecognized options — so triggered queries print the canary and exit immediately instead of building artifacts in an empty sandbox.

```bash
# 1. Capture baseline runs (--runs 3 for settled comparison)
uv run skills/toolsmith/bmad-eval/scripts/run_evals.py \
  --cases evals/method/bmad-agent-ux-designer/cases.json \
  --skill-path skills/method/bmad-agent-ux-designer \
  --project-root "$PWD" \
  --mode quality --runs 1

# 2. Or capture an A/B comparison against a variant skill, then aggregate graded runs
uv run skills/toolsmith/bmad-eval/scripts/run_evals.py \
  --cases evals/method/bmad-agent-ux-designer/cases.json \
  --skill-path skills/method/bmad-agent-ux-designer \
  --project-root "$PWD" \
  --mode variant --variant-path <prior-skill-dir> --runs 3

uv run skills/toolsmith/bmad-eval/scripts/aggregate_benchmark.py \
  --baseline <run-dir>/<baseline-config> \
  --variant <run-dir>/<variant-config>

# 3. Trigger accuracy (uses the harness command array as recorded)
uv run skills/toolsmith/bmad-eval/scripts/run_triggers.py \
  --skill-path skills/method/bmad-agent-ux-designer \
  --queries evals/method/bmad-agent-ux-designer/triggers.json \
  --runs-per-query 3
```
