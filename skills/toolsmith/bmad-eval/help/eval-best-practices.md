---
title: "Eval Design and Execution Best Practices"
when: "Clean-room isolation, rubrics, pooling, tiered grading"
tags: [evals, clean-room, rubrics, grading, read-only, pooling, confidence, best-practices]
related: [bmad-eval/evals, toolsmith/craft]
---

# Eval Design and Execution Best Practices

## Isolation & speed

- **Clean-room workspaces:** Run every trial inside an isolated temp project and fresh `HOME` so host settings, memory files, and stale repo state cannot bleed into results.
- **Warm pooling for Q&A suites:** Pass `--read-only` on routing or help suites so each worker reuses a warm `HOME`, a shared `UV_CACHE_DIR`, and cached sandbox checkouts guarded by `git status`.
- **Statistical run floor:** Use `--runs 1` for quick smoke checks only; run `--runs 3` (or more) before treating findings as settled.

## Outcome-driven rubrics & grading

- **One atomic outcome per check:** Grade factual correctness, sound judgment, and safety rather than rigid line counts or incidental wording. Split multi-part checks so partial credit is visible.
- **Separate accuracy from retrieval:** Track whether the final answer is right separately from tool-budget or retrieval-path checks so minor search verbosity never hides real accuracy bugs.
- **Tiered cross-family judging:** Check verifiable mechanics deterministically in code (Tier 0), escalate uncertain or failing fast-judge verdicts to a frontier judge via confidence threshold, and prefer a different model family than the subject when possible.
