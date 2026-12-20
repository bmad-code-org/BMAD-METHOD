---
title: 'Eval Runner'
description: 'Design and run skill evals with bmad-eval: conversational whole-skill case design, baseline, variant, quality, trigger and trigger-matrix runs in clean rooms, tiered grading, blind A/B comparison, and first-run calibration.'
sidebar:
  order: 13
---

`bmad-eval` helps you design human-grounded eval suites, runs a skill through your AI coding CLI in a clean temporary workspace, grades the outputs, and reports what changed. Use it to measure whether a skill beats the bare model, whether an edit or cut holds quality without adding cost, whether outputs meet deterministic checks and rubrics, whether a description triggers accurately, and whether installed skills compete for the same requests.

Smithy offers a `bmad-eval` conversation at the end of builds, edits, reviews, cuts, and conversions — and runs `bmad-eval` through his `EVAL` mode — so you will often reach it through him. Invoke `bmad-eval` directly whenever you want to design evals, run benchmarks, grade transcripts, or compare skill versions.

## The Five Modes

| Mode | Question it answers | Use it when |
| --- | --- | --- |
| Baseline | Does the skill beat the bare model on the same input? | You want to know whether a skill earns its keep, or before a release |
| Variant | Does an edit or cut hold quality while lowering token or step cost? | You revised or trimmed a skill and want measured proof it helped |
| Quality | Does the output pass Tier-0 checks and each case's rubric? | You have clear success criteria and want repeatable automated grading |
| Trigger | Does the description fire when it should and stay quiet otherwise? | A skill is newly built, misses requests, or fires on near misses |
| Matrix | With every skill of an install staged together, does each prompt load the right skill? | Before a release, after editing descriptions, or when skills overlap |

If the bare model matches your skill on real inputs, retire the skill rather than patching it. Re-running baseline evals periodically keeps your catalog lean as base models improve.

## Run an Eval

Ask for a run in plain English, naming the skill and mode:

```text
Run a baseline eval on skills/acme-release-notes with 3 runs per case.
```

`bmad-eval` searches for cases under `evals/` at the repository or project root, mirroring the skill's path under `skills/` (for example `evals/core-tools/bmad-brainstorming/`), keeping fixtures out of installed skills. In non-interactive runs, it halts if cases are missing; in interactive runs, it reads the entire skill folder, runs a short alignment conversation, confirms a compact coverage plan before writing `cases.json` or `triggers.json`, and then executes.

Before starting, `bmad-eval` shows a confirmation summary naming the skill, cases, modes, output folder, and CLI command. If a large run hits transient timeouts or rate limits, re-run with `--resume <existing-run-dir>` to skip completed (`ok`) trials and retry only failed, timed-out, or missing attempts into the same run folder.

:::caution[Runs bypass permission prompts]
Because evals run unattended with nobody at the keyboard, the recorded CLI command turns permission prompts off. Runs are not sandboxed unless your recorded runner command wraps the CLI inside a sandbox.
:::

## Design and Calibrate Cases

Drafting eval cases cold from `SKILL.md` tends to produce easy happy paths mirrored from headings, mechanical format checks, and criteria that share the skill author's blind spots while missing issues that only show up in real outputs. `bmad-eval` builds suites through a short conversation grounded in the full skill and calibrates them against actual runs before you trust scores.

### Whole-skill alignment and coverage plan

1. **Read the entire skill first:** `bmad-eval` inventories and reads `SKILL.md`, all `references/`, `modes/`, `shapes/`, `assets/`, `customize.toml`, `bmod.toml`, linked module templates and help files, script `--help` interfaces, and any existing `evals/` or failing transcripts. When failing traces exist, it starts with open coding and axial coding to group real failure categories.
2. **Hold a short natural conversation:** It opens with a concise plain-English readback of what the skill does and where careless models fail, plus an honest recommendation on whether evals earn their keep and which mode fits (`variant`, `baseline`, `quality`, `trigger`, or `matrix`). Over 2–3 short open-ended turns (without multiple-choice forms or questionnaire walls), it draws out real annoyances, messy inputs, what distinguishes a genuinely useful output from a polished bad one, and which nearby requests should stay quiet.
3. **Confirm a compact coverage plan:** Before writing `cases.json`, `triggers.json`, or fixtures, `bmad-eval` presents a scannable plain-English plan listing the chosen mode(s), 3–6 focused scenarios (one line each on the messy input and what truly matters to grade), near-miss trigger themes if relevant, and what it deliberately left out so you can pull anything back in.

### Fixtures, tiers, and checks

Each test case in `cases.json` holds an input prompt, optional `tier`, optional deterministic `checks`, criterion-anchored `rubric` items, an optional `state_prefix` to enter mid-conversation, and optional staged fixtures. See [Eval Format](../reference/eval-format.md) for the complete schema.

- Include messy, realistic, and adversarial fixtures (typos, noisy files, conflicting constraints, buried rules that must survive edits) so cases test real judgment.
- Tag stretch cases as `capability` and settled invariants as `regression`; when a capability case passes every repeat reliably (`pass^k == 1.0`), graduate it to `regression` and add harder cases.
- Put machine-verifiable invariants in Tier-0 `checks` (file existence, content patterns, unchanged fixtures, workspace mutation checks, validation commands) and put craft, grounding, and judgment in atomic `rubric` assertions without word-count or line-count proxies.
- Grade final outcomes rather than tool trajectories; reserve transcript checks strictly for hard safety invariants such as read-only protection, approval gates before writes, or required delegation.

Subjective skills such as coaching, facilitation, and prose craft are evaluated rather than skipped: pair `state_prefix` mid-flow snapshots with criterion-anchored LLM-as-judge rubrics and blind position-swapped pairwise A/B comparisons.

### First-run calibration

Treat the first run of a new or substantially revised suite as calibrating the eval rather than scoring the skill. `bmad-eval` grades the initial outputs with an independent cross-family judge (or blind `--compare`), walks through 2–3 representative outputs alongside judge `evidence` and `rubric_feedback` (`weak` checks and `uncovered` defects), drops checks the bare model already passes cleanly, and asks what passed that should fail, what failed that should pass, and what newly noticed criteria belong in the rubric.

For subjective, coaching, creative, or craft skills, mechanical checklists miss true quality and cold judges inherit a bias toward safe, slightly polished defaults. Have the user label contrasting anonymized outputs (`PASS`, `MID`, or `FAIL` with a one-line reason) and distill those examples into a skill-local `judge.md` beside `cases.json`. `grade_evals.py` loads `judge.md` automatically (or an explicit `--judge-guidance <file>`) for both rubric grading and blind `--compare`, keeping `rubric[]` short and atomic while calibrating judge taste.

After cutting weak checks and adding newly surfaced criteria, plant defects in passing outputs or run `--calibrate` against human labels to verify judge TPR and TNR before freezing `cases.json` and `judge.md` as your baseline.

## How Many Runs

Skill loading and model outputs vary across trials, so one run proves very little. Use `--runs 1` only as a quick smoke check.

Running `--runs 3` (or more) measures variance and reliability — distinguishing `pass@3` (can the skill succeed at least once?) from `pass^3` (does it succeed on every repeat?) — rather than delivering statistical proof on a small case set. Read paired per-case outcomes and Wilson 95% confidence intervals alongside aggregate pass rates to see which specific cases moved.

## Grade and Compare

`bmad-eval` separates deterministic verification from model-based judging through `grade_evals.py` so grading stays reproducible, calibrated, and resistant to judge bias.

- **Tiered cross-family judging:** Tier-0 runs `checks` in code first; Tier-1 runs a configured no-tools judge harness (ideally from a different model family than the skill run) over `rubric`; Tier-2 escalates any failure, low-confidence verdict, or malformed JSON to a frontier judge. Both tiers automatically load any skill-local `judge.md` beside `--cases` (or `--judge-guidance <file>`) for domain taste and contrastive exemplars. Every judge records concrete `evidence` and `confidence` before setting `passed`, with zero partial credit.
- **Blind position-swapped pairwise A/B:** For `baseline`, `variant`, and subjective craft quality, `--compare` anonymizes both arms, auto-loads `judge.md` when present, and judges every case twice in swapped order (`A/B` and `B/A`). Swapped disagreements are marked `inconsistent` to cancel position bias, followed by an unblinded post-hoc diagnosis of why the winner won (workflow integrity, clarity, failure awareness, and token/step cost).
- **First-run calibration and mutation testing:** Walk representative first-run graded outputs and judge `rubric_feedback` with a human to cut weak checks before freezing `cases.json`, plant defects in passing outputs to confirm checks catch real bugs, and run `--calibrate` against human labels to verify judge TPR, TNR, and mismatches.

When iterating on a skill from eval findings, `bmad-eval` enforces safe hill-climbing guardrails: calibrate the rubric on first-run outputs before freezing it for round 1, hold out a fixed validation split, reject edits flagged as Pareto-dominated (higher cost without held-out quality lift), and avoid unsupervised multi-round loops on small (`n < 15`) or subjective suites.

## Trigger Evals

Because `description` is the only text the model reads before loading a skill, a trigger eval sends labeled queries (`should_trigger: true` or `false`) through your real tool and records whether the skill loaded.

The most valuable negative queries are near misses: prompts sharing domain vocabulary with your skill that belong elsewhere (such as debugging a workflow when the skill builds one). When `triggers.json` does not exist yet, `bmad-eval` grounds positive phrasings and near-miss boundaries through its alignment conversation before seeding 20 or more varied queries split evenly between positives and negatives.

When queries fail, revise the description's situations and boundaries rather than pasting failed wording verbatim. `bmad-eval` also provides a blinded optimization loop that scores candidates on a fixed held-out split so rewrites generalize.

Because single-skill trigger evals stage only one skill, run **matrix** mode to stage every skill in an install together; its report flags failing queries, `missed` skills, and a `confusion` table showing which skills steal each other's requests.

## What Keeps a Run Clean

Every mutating trial runs inside a fresh temporary workspace with a fresh home directory and a clean staged copy of the skill, preventing host settings, memory files, project instructions, and local installs from leaking into results unless explicitly forwarded through `workflow.harness` (`env` and `home_files`; see [Eval Format](../reference/eval-format.md)). For non-mutating Q&A or routing suites, passing `--read-only` reuses pooled warm clean rooms and flags any unexpected writes in `workspace_mutations`.

## Which Tool Runs It

Evals execute through the coding CLI you already use, such as Claude Code or Codex. On your first run, `bmad-eval` works out the non-interactive command for your CLI, verifies it on one case, and saves it through `bmad-customize` so you can inspect or edit it later.

To compare tools or models side by side — or to register a dedicated no-tools judge harness — add named entries under `[workflow.harnesses.<name>]`. Repeating `--harness-name` runs each configuration into its own folder and highlights where tools disagree.

:::caution[Use non-interactive auth inside isolated clean rooms]
Clean-room runners and `grade_evals.py` automatically inject `BROWSER="/usr/bin/false"`, `NO_BROWSER="1"`, POSIX `open`/`xdg-open` blocker shims, and a serial 1-call judge preflight with a circuit breaker that aborts queued workers on backend or timeout failures. Even so, OS-native launcher APIs and interactive keychain dialogs can bypass `PATH` and `BROWSER`, so prefer CLIs with file- or token-based auth for clean-room runners and judges; if no second non-interactive CLI is available for cross-family grading, run grading through fresh-context subagents in your active session instead of wiring up an interactive-OAuth CLI.
:::

## Read the Results

Every run writes to a permanent timestamped folder under `<skill>/.eval-results/<run>/` (matrix runs use `<project>/.eval-results/`), with one subfolder per case holding the prompt, transcript, workspace snapshot, `timing.json`, and `grading.json`. `.eval-results/` creates its own `.gitignore` so runs never dirty `git status`, and prior runs are never staged into subsequent clean rooms. Override `workflow.reports_folder` with `bmad-customize` to store runs elsewhere.

`aggregate_benchmark.py` combines `timing.json` and `grading.json` across trials to report `pass_at_k`, `pass_pow_k`, Wilson 95% confidence intervals, paired per-case deltas, optional `regression`/`capability` tier rollups (`--cases`), and a Pareto quality-vs-cost summary flagging edits that increase tokens or latency without lifting quality. Pass `--report-dir <dir>` to generate a self-contained static `index.html` triage viewer (sorting failures and disagreements first) alongside `scoreboard.md`.

Token averages exclude trials where `tokens_reported` is `false`, so a token mean may rest on fewer trials than elapsed time. Inspect transcripts alongside aggregate numbers:

| What you see in transcripts | What it usually means |
| --- | --- |
| Multiple false starts before one path works | An instruction is too vague |
| An instruction followed where it does not apply | A rule's scope is too broad |
| Stalling between two reasonable choices | No default behavior was named |
| Rewriting the same small helper script on every run | Bundle a tested script with the skill |

Smithy can feed these results straight into his refinement cycle; see [The Eval Loop](approaches.md#the-eval-loop).
