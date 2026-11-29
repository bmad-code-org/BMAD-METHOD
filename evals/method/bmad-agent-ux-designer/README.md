# Sally (`bmad-agent-ux-designer`) Eval Suite

Fast, clean-room single-turn behavioral and trigger evals for Sally (`skills/method/bmad-agent-ux-designer`).

## Files

- `cases.json`: 12 fast single-turn cases (`state_prefix` + staged fixtures) covering greeting/onboarding, conversational advice, out-of-lane redirect, human menu labels, Trigger Map pushback on features, Design Direction comp dissection, Brand Identity broken-`DESIGN.md` triage, Website Design Golden Circle + SEO lane split, System UX Coupling Test, Epic UX read-only inheritance + edge states, UX Audit defect triage, and Stitch inbound Missing-States pass.
- `triggers.json`: 22 trigger queries (`12` positive, `10` near-miss distractors).
- `files/`: Compact fixtures staged into each sandbox (`base.toml`, `with-initiative.toml`, `broken-DESIGN.md`, founder brainstorm dump, parent `ux-system` + epic ticket, React checkout snippet, Stitch HTML export).

## Running

Pass `--project-root "$PWD"` when running from a worktree so fixture resolution targets this suite. For trigger runs on Claude Code, restrict execution tools (for example `--disallowedTools Bash,Write,Edit,Read,Glob,Grep,Agent`) so triggered queries print the canary and exit immediately instead of building full artifacts in an empty sandbox:

```bash
# Quality pass across the 12 fast cases (--runs 3 for settled comparison)
uv run skills/toolsmith/bmad-eval/scripts/run_evals.py \
  --cases evals/method/bmad-agent-ux-designer/cases.json \
  --skill-path skills/method/bmad-agent-ux-designer \
  --project-root "$PWD" \
  --mode quality --runs 1

# A/B comparison against a variant skill
uv run skills/toolsmith/bmad-eval/scripts/run_evals.py \
  --cases evals/method/bmad-agent-ux-designer/cases.json \
  --skill-path skills/method/bmad-agent-ux-designer \
  --project-root "$PWD" \
  --mode variant --variant-path <prior-skill-dir> --runs 3

# Trigger accuracy
uv run skills/toolsmith/bmad-eval/scripts/run_triggers.py \
  --skill-path skills/method/bmad-agent-ux-designer \
  --queries evals/method/bmad-agent-ux-designer/triggers.json \
  --runs-per-query 3
```
