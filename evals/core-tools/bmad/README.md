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

## Run with bmad-eval

> Run Single Evals for `skills/core-tools/bmad` using `evals/core-tools/bmad/suites/core-only.json`. Run each case once, keep the workspace read-only and capture all tool calls and responses. Grade answer accuracy separately from retrieval efficiency.

Choose another suite by filename or use `evals/core-tools/bmad/cases.json` for all five. Stage only the target, companion skills and files specified by each case from the active checkout. For comparisons, pin the builds, use an independent judge and repeat matched cases three times. Ask for a second review of failures or uncertain verdicts.

## Check recorded evidence offline

For transcripts with tool events, inspect the digest, tool budget, disallowed hops and closing line where the case requires them.

```bash
uv run evals/core-tools/bmad/check_transcript.py alt-trivial-typo path/to/transcript.jsonl
```

Use `--cases` with the frozen case list when reviewing an older run. A null entry leaves that criterion to the judge. If a capture omits tool traces, review the original session and flag any missing evidence. Eval records the final ratings in `results.json` and writes `report.md`.

## Review archived grades

For earlier trial folders containing `case.json`, `grading.json` and `transcript.jsonl`, the offline viewer still creates an interactive `index.html`, a scoreboard and per-suite reports.

```bash
uv run evals/core-tools/bmad/summarize_evals.py \
  --run-dir baseline=path/to/baseline --run-dir candidate=path/to/candidate \
  --report-dir ../_bmad-output/evals/help-evals/report
```
