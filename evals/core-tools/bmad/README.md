# BMad Help Eval Suite (`evals/core-tools/bmad`)

Single-turn, clean-room evals testing `bmad` routing, state inspection, module boundary honesty, direct agent `knowledge.py` lookup, and zero-jargon user questions across five sandbox setups.

## The Five Sandbox Suites

Defined in `suites.toml` and authored in `suites/*.csv`:

- `full-install`: all 5 bundled modules (`core`, `method`, `toolsmith`, `founder`, `creative`).
- `core-only`: `core-tools` only (verifies missing domain modules are never hallucinated).
- `partial-modules`: `core` + one domain module (`founder`, `creative`, or `toolsmith`).
- `extensions-and-custom`: third-party `[[slots]]`, custom templates, custom knowledge (`_bmad/custom/knowledge/`), external `[core.knowledge_sources.<id>]`, legacy `help.md`, and 10-module scale.
- `agent-direct-help`: first-message prompts sent straight to installed agents (`Sally`, `John`, `Winston`, `Sofia`, `Nadia`, `Clio`).

## Compiling Cases

After editing `suites/*.csv` or `compile_cases.py`:

```bash
uv run evals/core-tools/bmad/compile_cases.py
uv run evals/core-tools/bmad/compile_cases.py --check
```

## Local Harness Setup (Outside Git)

Record subject and judge harnesses in your gitignored `_bmad/custom/bmad-eval.user.toml`:

```toml
[workflow.harnesses.<subject-name>]
command = ["<cli>", "-p", "{prompt}", "--model", "<model>", "--output-format", "stream-json"]
skill_dir = ".agents/skills"  # or ".claude/skills"
env = { USER = "", BROWSER = "/usr/bin/false", NO_BROWSER = "1" }
home_files = ["Library/Keychains"]  # only if the CLI reads host keychain auth

[workflow.harnesses.<judge-name>]
command = ["<cli>", "-p", "{prompt}", "--model", "<judge-model>", "--output-format", "text"]
skill_dir = ".claude/skills"
env = { USER = "", BROWSER = "/usr/bin/false", NO_BROWSER = "1" }
home_files = []
```

Notes:
- Keep `workers` at `3–4` for CLIs reading macOS `Library/Keychains` concurrently.
- Pass `--project-root "$PWD"` when invoking `run_evals.py` from a linked worktree so fixture resolution targets the worktree's `evals/` folder.

## Running (`--read-only`)

Because help Q&A does not mutate project files, always pass `--read-only` to reuse warm worker `HOME`s, shared `UV_CACHE_DIR`, and cached sandbox checkouts per `(modules, workspace)`:

```bash
uv run skills/toolsmith/bmad-eval/scripts/run_evals.py \
  --cases evals/core-tools/bmad/cases.json \
  --skill-path skills/core-tools/bmad \
  --project-root "$PWD" \
  --output-dir ../_bmad-output/evals/help-evals/runs \
  --mode quality \
  --harness-name <subject-name> \
  --read-only \
  --runs 3 --workers 4 --timeout 180 --label <subject-name>
```

Use `--runs 1` for fast smoke/sanity checks and `--runs 3` for settled comparisons.

## Grading (Tier-0 + Cross-Family Cascade)

`grade_runs.py` checks tool counts, `--digest` usage, recursive searches and unnecessary skill switches in Python. The retrieval budget allows one extra call for a targeted `knowledge.py --guidance --module` lookup. A judge evaluates the semantic assertions, including whether the handoff fits the request and uses the conversation language.

- **Harness mode:**
  ```bash
  uv run evals/core-tools/bmad/grade_runs.py \
    --run-dir <run-dir> \
    --harness-name <judge-name> \
    --workers 4
  ```
- **Tier-1 fast judge -> Tier-2 frontier escalation (confidence < 0.85 or failure):**
  ```bash
  uv run evals/core-tools/bmad/grade_runs.py \
    --run-dir <run-dir> \
    --tier1-harness-name <fast-judge> \
    --harness-name <frontier-judge> \
    --escalate-below 0.85 \
    --escalate-on-fail
  ```
- **Direct HTTP API mode** (fastest, no CLI boot, reads `GEMINI_API_KEY` or `ANTHROPIC_API_KEY`):
  Pass `--api-provider gemini|anthropic --api-model <model>` (and `--tier1-api-provider` / `--tier1-api-model` for Tier 1) with `--workers 16`.

Use cross-family judging whenever possible (Gemini runs judged by Claude, Claude runs judged by Gemini).

## Generating the Review Report

```bash
uv run evals/core-tools/bmad/summarize_evals.py \
  --run-dir <model-a>=<dir-a> \
  --run-dir <model-b>=<dir-b> \
  --report-dir ../_bmad-output/evals/help-evals/report
```

Outputs `index.html` (interactive filterable viewer), `scoreboard.md`, `report-all.md`, and per-suite `report-<suite>.md`.
