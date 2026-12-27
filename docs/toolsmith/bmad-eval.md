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

Before approval, BMad can show the selected command without running it. To inspect it yourself, run `uv run <bmad-eval>/scripts/eval_common.py --project-root .`. Add `--harness-name <name>` for a named configuration or `--harness <file>` for an explicit file. The preview omits the environment and home files.

Ask for a run in plain English, naming the skill and mode:

```text
Run a baseline eval on skills/acme-release-notes with 3 runs per case.
```

Give `bmad-eval` a suite path or use `evals/` at the project root, mirroring the target under `skills/`. Keep fixtures outside shipped skills. If the suite is missing, a non-interactive run stops. In conversation, agree on coverage before writing cases or triggers. A design request ends with the files. Grading an existing capture skips subject setup.

Before a live run, confirm the skill, cases, modes, repetitions, destination, command and permissions. A fresh workspace alone provides no sandbox. Grading or comparing even a single attempt locks the whole run. Wait for the active writer to finish before resuming. If a large run hits transient timeouts or rate limits, re-run with `--resume <existing-run-dir>` to skip completed (`ok`) trials and retry only failed, timed-out, or missing attempts into the same run folder.

:::caution[Runs bypass permission prompts]
Because evals run unattended with nobody at the keyboard, the recorded CLI command turns permission prompts off. Runs are not sandboxed unless your recorded runner command wraps the CLI inside a sandbox.
:::

## Design and Calibrate Cases

Drafting eval cases cold from `SKILL.md` tends to produce easy happy paths mirrored from headings, mechanical format checks, and criteria that share the skill author's blind spots while missing issues that only show up in real outputs. `bmad-eval` builds suites through a short conversation grounded in the full skill and calibrates them against actual runs before you trust scores.

### Agree on coverage

For a broad evaluation, `bmad-eval` reads the whole skill. For a focused change, it follows the affected paths and shared contracts. It checks existing cases and traces for failures and for good answers that an old rubric might reject.

Tell it the decision you need to make. It recommends whether testing will help and asks about gaps that could change coverage. Before writing files, it confirms the proposed scenarios, what matters to the consumer, any routing boundaries and what it plans to leave out.

### Fixtures, tiers, and checks

Give each case a stable ID that stays unique when converted to a folder name, ignoring case. Each test case in `cases.json` holds an input prompt, optional `tier`, optional deterministic `checks`, criterion-anchored `rubric` items, an optional `state_prefix` to enter mid-conversation, and optional staged fixtures. Fixtures are copied once per run for all arms. To show an unchanged note to judges, mark it `judge_source` before the run. Older captures without a matching source record need a fresh run for these previews. See [Eval Format](../reference/eval-format.md) for the complete schema.

- Include messy, realistic, and adversarial fixtures (typos, noisy files, conflicting constraints, buried rules that must survive edits) so cases test real judgment.
- Use `capability` for an open question and `regression` for an important obligation. If a case always passes, decide whether to keep it, combine it with another or retire it. A harder case needs a real user need.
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

`grade_evals.py` sends each judge only the assigned criteria, guidance and captured evidence. A missing deliverable fails when its absence is established. An incomplete preview can leave the verdict undecided.

- **Tiered cross-family judging** starts with deterministic checks in Tier 0. A no-tools Tier 1 judge grades the rubric, ideally from a different model family. An optional Tier 2 judge rechecks failed, undecided or low-confidence rubric items and takes over the rubric if Tier 1 returns invalid output. Both judges use `judge.md` beside the cases or an explicit `--judge-guidance` file. Tier 0 decisions stand. If a judge omits optional confidence, the recorded value is `null`.
- **Blind position-swapped pairwise A/B:** For `baseline`, `variant`, and subjective craft quality, `--compare` anonymizes both arms, auto-loads `judge.md` when present, and judges every case twice in swapped order (`A/B` and `B/A`). Swapped disagreements are marked `inconsistent` to cancel position bias, followed by an unblinded post-hoc diagnosis of why the winner won (workflow integrity, clarity, failure awareness, and token/step cost).
- **First-run calibration and mutation testing:** Walk representative first-run graded outputs and judge `rubric_feedback` with a human to cut weak checks before freezing `cases.json`, plant defects in passing outputs to confirm checks catch real bugs, and run `--calibrate` against human labels to verify judge TPR, TNR, and mismatches.

A case passes only when all its criteria pass. Separate the answer a person needs from any handoff an integration requires. If a verified fix fails a quota for three suggestions, keep the frozen score and correct the rubric in a new comparison. Reward good alternatives that meet the requirements.

Try one change at a time, including removing a constraint. Check affected cases and all protected regressions outside the transfer set each round. Evaluate the selected candidate against the untouched transfer set once before adopting it. The Pareto summary compares case pass rate and `pass^k` with tokens and elapsed time. Check timing noise, tool calls, user effort and maintenance separately. Keep the original if evidence is weak. Avoid unattended iteration on subjective suites or fewer than 15 cases.

## Trigger Evals

Because `description` is the only text the model reads before loading a skill, a trigger eval sends labeled queries (`should_trigger: true` or `false`) through your real tool and records whether the skill loaded.

Balance realistic requests with near misses that share vocabulary but belong elsewhere. Check missing inputs and the transcript before blaming a description for a missed activation.

When queries fail, sharpen the decision boundary and try new phrasings. Keep related requests together in the split. Reserve a final set that did not influence candidate selection. A synthetic canary tests visible routing behavior. Verify actual dispatch with a real task.

Because single-skill trigger evals stage only one skill, run **matrix** mode to stage every skill in an install together; its report flags failing queries, `missed` skills, and a `confusion` table showing which skills steal each other's requests.

## Test a Customization

Ask “My reviews got shorter. Is my personal override masking the team rule? Test the smallest fix without editing the skill.”

Start with an inspection. Inspection executes Core helpers installed alongside Eval. To select another trusted copy, pass `--core-scripts <folder>` and use the same copy on resume. A team rule setting `workflow.review` to `high` can lose to a personal `low`. A repeated instruction in `persistent_facts` can appear twice because ordinary lists append. Neither result shows whether your reviews are better.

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

Verification includes executable permissions. An older capture containing executable files may fail verification even if the contents are unchanged. Keep the original and inspect a copy with the Eval version that recorded it. Start a fresh run for current verification.

Read the verified count alongside planned, executed and fully graded counts. For example, two passing trials and a missing third trial give two verified passes out of three planned, with reliability unresolved. A Tier-0-only pass leaves rubric criteria open. For comparisons, review matched pairs and unexpected writes before costs. Generate a local viewer and Markdown scoreboard with `--report-dir <dir>`.

Token averages exclude trials where `tokens_reported` is `false`, so a token mean may rest on fewer trials than elapsed time. Inspect transcripts alongside aggregate numbers:

| What you see in transcripts | What it usually means |
| --- | --- |
| Multiple false starts before one path works | An instruction is too vague |
| An instruction followed where it does not apply | A rule's scope is too broad |
| Stalling between two reasonable choices | No default behavior was named |
| Rewriting the same small helper script on every run | Bundle a tested script with the skill |

Smithy can feed these results straight into his refinement cycle; see [The Eval Loop](approaches.md#the-eval-loop).
