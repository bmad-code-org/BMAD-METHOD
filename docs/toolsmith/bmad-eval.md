---
title: 'Eval Runner'
description: 'Design and run skill evals with bmad-eval: conversational whole-skill case design, baseline, variant, customization, quality, trigger and trigger-matrix runs in clean rooms, tiered grading, blind A/B comparison, and first-run calibration.'
sidebar:
  order: 13
---

`bmad-eval` helps you design human-grounded eval suites, runs a skill through your AI coding CLI in a clean temporary workspace, grades the outputs, and reports what changed. Use it to measure whether a skill beats the bare model, whether an edit or cut holds quality without adding cost, whether outputs meet deterministic checks and rubrics, whether a description triggers accurately, and whether installed skills compete for the same requests.

Smithy offers a `bmad-eval` conversation at the end of builds, edits, reviews, cuts, and conversions — and runs `bmad-eval` through his `EVAL` mode — so you will often reach it through him. Invoke `bmad-eval` directly whenever you want to design evals, run benchmarks, grade transcripts, or compare skill versions.

## The Six Modes

| Mode | Question it answers | Use it when |
| --- | --- | --- |
| Baseline | Does the skill beat the bare model on the same input? | You want to know whether a skill earns its keep, or before a release |
| Variant | Does an edit or cut hold quality while lowering token or step cost? | You revised or trimmed a skill and want measured proof it helped |
| Customization | Does an override improve the same skill? | Inspect a masked rule, compare your settings with the team, or test one edit before applying it |
| Quality | Does the output pass Tier-0 checks and each case's rubric? | You have clear success criteria and want repeatable automated grading |
| Trigger | Does the description fire when it should and stay quiet otherwise? | A skill is newly built, misses requests, or fires on near misses |
| Matrix | With every skill of an install staged together, does each prompt load the right skill? | Before a release, after editing descriptions, or when skills overlap |

A baseline tie calls for a closer look at saved user effort, rare failure modes and integrations. Keep easy, important regression checks.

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

For coaching, test a full brief, a correction and a user who stops. Use `turns` for actual follow-ups, `session: fresh` to test recall and `state_prefix` only to simulate a starting point. Review the interaction as well as the final artifact.

### First-run calibration

Use the first outputs to calibrate criteria. Inspect a pass, a failure and a borderline result alongside the judge’s evidence. Keep easily passed requirements as regressions when the consequences matter. Add a material variation to distinguish the candidates.

For subjective, coaching, creative, or craft skills, mechanical checklists miss true quality and cold judges inherit a bias toward safe, slightly polished defaults. Have the user label contrasting anonymized outputs (`PASS`, `MID`, or `FAIL` with a one-line reason) and distill those examples into a skill-local `judge.md` beside `cases.json`. `grade_evals.py` loads `judge.md` automatically (or an explicit `--judge-guidance <file>`) for both rubric grading and blind `--compare`, keeping `rubric[]` short and atomic while calibrating judge taste.

After cutting weak checks and adding newly surfaced criteria, plant defects in passing outputs or run `--calibrate` against human labels to verify judge TPR and TNR before freezing `cases.json` and `judge.md` as your baseline.

## How Many Runs

Skill loading and model outputs vary across trials, so one run proves very little. Use `--runs 1` only as a quick smoke check.

Running `--runs 3` (or more) measures variance and reliability — distinguishing `pass@3` (can the skill succeed at least once?) from `pass^3` (does it succeed on every repeat?) — rather than delivering statistical proof on a small case set. Read paired per-case outcomes and Wilson 95% confidence intervals alongside aggregate pass rates to see which specific cases moved.

## Grade and Compare

`bmad-eval` separates deterministic verification from model-based judging through `grade_evals.py` so grading stays reproducible, calibrated, and resistant to judge bias.

- **Tiered cross-family judging** starts with deterministic checks in Tier 0. A no-tools Tier 1 judge grades the rubric, ideally from a different model family. An optional Tier 2 judge rechecks failed, undecided or low-confidence rubric items and takes over the rubric if Tier 1 returns invalid output. Both judges use `judge.md` beside the cases or an explicit `--judge-guidance` file. Tier 0 decisions stand. If a judge omits optional confidence, the recorded value is `null`.
- **Blind position-swapped pairwise A/B:** For `baseline`, `variant`, and subjective craft quality, `--compare` anonymizes both arms, auto-loads `judge.md` when present, and judges every case twice in swapped order (`A/B` and `B/A`). Swapped disagreements are marked `inconsistent` to cancel position bias, followed by an unblinded post-hoc diagnosis of why the winner won (workflow integrity, clarity, failure awareness, and token/step cost).
- **First-run calibration and mutation testing:** Walk representative first-run graded outputs and judge `rubric_feedback` with a human to cut weak checks before freezing `cases.json`, plant defects in passing outputs to confirm checks catch real bugs, and run `--calibrate` against human labels to verify judge TPR, TNR, and mismatches.

When iterating on a skill from eval findings, `bmad-eval` enforces safe hill-climbing guardrails: calibrate the rubric on first-run outputs before freezing it for round 1, hold out a fixed validation split, reject edits flagged as Pareto-dominated (higher cost without held-out quality lift), and avoid unsupervised multi-round loops on small (`n < 15`) or subjective suites.

## Trigger Evals

Because `description` is the only text the model reads before loading a skill, a trigger eval sends labeled queries (`should_trigger: true` or `false`) through your real tool and records whether the skill loaded.

The most valuable negative queries are near misses: prompts sharing domain vocabulary with your skill that belong elsewhere (such as debugging a workflow when the skill builds one). When `triggers.json` does not exist yet, `bmad-eval` grounds positive phrasings and near-miss boundaries through its alignment conversation before seeding 20 or more varied queries split evenly between positives and negatives.

When queries fail, sharpen the decision boundary and try new phrasings. Keep related requests together in the split. Reserve a final set that did not influence candidate selection. A synthetic canary tests visible routing behavior. Verify actual dispatch with a real task.

Because single-skill trigger evals stage only one skill, run **matrix** mode to stage every skill in an install together; its report flags failing queries, `missed` skills, and a `confusion` table showing which skills steal each other's requests.

## Test a Customization

Ask “My reviews got shorter. Is my personal override masking the team rule? Test the smallest fix without editing the skill.”

Start with an inspection. If the project lacks the required customization helpers, update BMad core and rerun `bmad setup`. A team rule setting `workflow.review` to `high` can lose to a personal `low`. A repeated instruction in `persistent_facts` can appear twice because ordinary lists append. Neither result shows whether your reviews are better.

Compare the effective settings with one source entry removed in a private copy. Use the same skill and examples on each side. Try a real defect, a clean example and an explicit request for a quick review. Compare missed defects, false alarms, time and unintended writes. If no decision improves, keeping the settings is a valid result. If an edit helps, ask `bmad-customize` to apply it and repeat the check after updating the module. See the [plan and commands](../reference/eval-format.md#customization-plans).

## What Keeps a Run Clean

A fresh workspace and home reduce carryover. The CLI can still reach files, services and forwarded settings available to its account. Use synthetic memory, approved fixtures and a suitable sandbox. For independent single-turn questions, `--read-only` can reuse warm workspaces and home directories. It checks for writes after execution. An unrelated write can fail `no_workspace_mutations` while an untouched input still passes `file_unchanged`. A rename counts as removing the original path and creating the new one. Use fresh runs for comparing overrides and multi-turn sessions.

## Which Tool Runs It

Evals execute through the coding CLI you already use, such as Claude Code or Codex. On your first run, `bmad-eval` works out the non-interactive command for your CLI, verifies it on one case, and saves it through `bmad-customize` so you can inspect or edit it later.

To compare tools or models side by side — or to register a dedicated no-tools judge harness — add named entries under `[workflow.harnesses.<name>]`. Repeating `--harness-name` runs each configuration into its own folder and highlights where tools disagree.

:::caution[Use non-interactive auth inside isolated clean rooms]
Clean-room runners and `grade_evals.py` automatically inject `BROWSER="/usr/bin/false"`, `NO_BROWSER="1"`, POSIX `open`/`xdg-open` blocker shims, and a serial 1-call judge preflight with a circuit breaker that aborts queued workers on backend or timeout failures. Even so, OS-native launcher APIs and interactive keychain dialogs can bypass `PATH` and `BROWSER`, so prefer CLIs with file- or token-based auth for clean-room runners and judges; if no second non-interactive CLI is available for cross-family grading, run grading through fresh-context subagents in your active session instead of wiring up an interactive-OAuth CLI.
:::

## Read the Results

Each run has a timestamped folder. Matrix and customization runs default to `<project>/.eval-results/`, other skill runs to `<skill>/.eval-results/`. Keep transcripts and copied workspaces private. Agree on retention before using personal settings. The default results directory ignores itself in Git.

Read the verified count alongside planned, executed and fully graded counts. For example, two passing trials and a missing third trial give two verified passes out of three planned, with reliability unresolved. A Tier-0-only pass leaves rubric criteria open. For comparisons, review matched pairs and unexpected writes before costs. Generate a local viewer and Markdown scoreboard with `--report-dir <dir>`.

Token averages exclude trials where `tokens_reported` is `false`, so a token mean may rest on fewer trials than elapsed time. Inspect transcripts alongside aggregate numbers:

| What you see in transcripts | What it usually means |
| --- | --- |
| Multiple false starts before one path works | An instruction is too vague |
| An instruction followed where it does not apply | A rule's scope is too broad |
| Stalling between two reasonable choices | No default behavior was named |
| Rewriting the same small helper script on every run | Bundle a tested script with the skill |

Smithy can feed these results straight into his refinement cycle; see [The Eval Loop](approaches.md#the-eval-loop).
