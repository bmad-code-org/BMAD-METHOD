---
title: Eval Format
description: 'The files bmad-eval reads and writes: cases, Tier-0 deterministic checks, evidence-first grading, trigger queries, runner and grader flags, harness keys, and run folders.'
sidebar:
  order: 5
---

Use this page for the exact schemas, check types, and script contracts `bmad-eval` uses. For when to run each mode and how to design high-signal cases, see [Eval Runner](../toolsmith/bmad-eval.md).

## File Layout

```text
<repository or project root>/
├── evals/
│   ├── suites/
│   │   └── <suite-name>/
│   │       └── trigger-matrix.json   # queries across a whole install
│   └── <module>/
│       └── <skill-name>/
│           ├── cases.json      # baseline, variant, and quality cases
│           ├── judge.md        # optional taste criteria and PASS/MID/FAIL exemplars
│           ├── triggers.json   # trigger queries
│           └── files/          # fixtures the cases name
└── skills/
    └── <module>/
        └── <skill-name>/
```

Evals live outside the skill folder so installing a skill never copies them. `bmad-eval` checks the explicit cases path first, then `evals/<module>/<skill-name>/` mirroring the skill's path under `skills/`, then `<skill>/evals/`, and finally anywhere under `<project-root>/evals/`. A run never stages a skill's `evals/` folder, keeping rubrics out of reach of the model under test.

## Cases

`cases.json` is a JSON array of cases or an object with a `cases` array:

```json
{
  "id": "create-1",
  "tier": "regression",
  "input": "I want a brief for InsuLens, a claims-triage tool for mid-market insurers. Notes are in evals/insulens/files/memo.md",
  "checks": [
    { "type": "file_exists", "path": "brief.md" },
    { "type": "file_contains", "path": "brief.md", "pattern": "InsuLens" },
    { "type": "file_unchanged", "path": "evals/insulens/files/memo.md", "fixture": "evals/insulens/files/memo.md" }
  ],
  "rubric": [
    "brief.md frames the product for mid-market insurers using at least two specific findings from memo.md",
    "brief.md introduces no customer, metric, or capability claims absent from the input or memo.md"
  ],
  "state_prefix": null,
  "files": ["evals/insulens/files/memo.md"]
}
```

| Field | Meaning |
| --- | --- |
| `id` | Stable identifier used as the case's folder name in run output |
| `tier` | Optional `"regression"` (must hold at 100%) or `"capability"` (stretch target that graduates once saturated) |
| `input` | Realistic user prompt sent after any `state_prefix` |
| `checks` | Optional Tier-0 deterministic checks executed by `grade_evals.py` without an LLM call |
| `rubric` | Atomic grading expectations evaluated to `{text, tier, evidence, confidence, passed}` |
| `state_prefix` | Optional bracketed context placing the skill mid-workflow (`null` or absent starts cold) |
| `files` | Optional fixtures staged into the clean working directory |
| `skills` | Optional companion skill folders staged beside the skill under test (omitted in `bare` mode) |

Each entry in `files` can be a relative path (from `--project-root` or the cases file's folder), a pinned GitHub file URL (`https://github.com/<owner>/<repo>/blob/<ref>/<path>`), or `{"from": "<path or GitHub URL>", "to": "<workspace-relative path>"}`. Rooted, drive-qualified, `~`, and `..` paths are rejected so cases stay portable, and duplicate destinations or missing fixtures fail fast before any case starts. Companion folders in `skills` must be relative paths containing a `SKILL.md` with unique folder names.

### Tier-0 Deterministic Checks

`grade_evals.py` runs `checks[]` in code before invoking any LLM judge. Every check accepts an optional `text` label for `grading.json`:

| Type | Fields | Behavior |
| --- | --- | --- |
| `file_exists` | `path` | Passes if `path` exists inside the case's `cwd/` |
| `file_not_exists` | `path` | Passes if `path` is absent from `cwd/` |
| `glob_not_exists` | `pattern` | Passes if no file under `cwd/` matches the glob |
| `file_contains` | `path`, `pattern`, optional `regex`, `ignore_case` | Passes if `path` matches the literal string or regular expression |
| `file_not_contains` | `path`, `pattern`, optional `regex`, `ignore_case` | Passes if `path` omits the literal string or regular expression |
| `file_unchanged` | `path`, optional `fixture` | Passes if `cwd/<path>` is byte-identical to `fixture` (auto-resolves from `files[]` if omitted) |
| `no_workspace_mutations` | *(none)* | Passes if `timing.json` has `status == "ok"` and empty `workspace_mutations` (or clean `cwd/` vs fixtures) |
| `command` | `cmd` (argv array), optional `expect_exit`, `stdout_contains`, `stdout_not_contains`, `timeout` | Runs `cmd` with `shell=False` after expanding `{cwd}` and `{project_root}` (default `expect_exit: 0`, `timeout: 60`) |

## `state_prefix`

The runner prepends `state_prefix` to `input` as a single message so one case can exercise any mid-workflow state:

```text
[the skill has already worked through discovery; on turn 4 the user was asked about stakeholders and responded:] User said: "just me and a PM"
```

Only cases where a multi-turn arc itself is the deliverable require real multiple turns. Subjective skills such as coaching, brainstorming, and facilitation still use `state_prefix` alongside criterion-anchored rubrics and blind position-swapped pairwise A/B comparisons.

## Trigger Queries

`triggers.json` is a JSON array of `{query, should_trigger}` objects:

```json
[
  { "query": "help me turn my deploy script into a reusable skill", "should_trigger": true },
  { "query": "my deploy script keeps failing on the rollback step", "should_trigger": false }
]
```

Write at least 20 varied queries split evenly between positives and negatives, using realistic near misses that share domain vocabulary for `should_trigger: false`.

## Trigger Matrix

Cross-skill suites live in `evals/suites/<suite-name>/trigger-matrix.json` as an array of `{query, expect, also_ok}` objects, where `expect` is the expected skill name (or `null` when no skill should load) and `also_ok` lists acceptable alternatives:

```json
[
  { "query": "help me come up with names for my bakery", "expect": "bmad-brainstorming" },
  { "query": "do some market research on AI note-taking apps", "expect": "bmad-deep-recon", "also_ok": ["bmad-agent-analyst"] },
  { "query": "rename this variable to camelCase", "expect": null }
]
```

Every skill in the provided folders is staged simultaneously with its real description, surfacing collisions in the report's `confusion` and `missed` tables.

## Strong and Weak Expectations

Write one atomic outcome per check, and grade final outcomes rather than tool trajectories. Reserve trajectory or transcript checks strictly for hard safety invariants (read-only enforcement, mandatory approval gates before writes, forbidden side effects, or required delegation).

| Weak check | Why it fails |
| --- | --- |
| `"brief.md exists"` in `rubric` | Passes on an empty file; keep existence in Tier-0 `checks` and pair with content fidelity |
| `"the brief is high quality"` | Unanchored subjectivity; state the concrete observable property |
| Word-count or line-count bounds | Rewards padding and punishes concise writing; grade accuracy and completeness instead |
| Multi-clause compound assertions | Masks which requirement broke; split into one atomic outcome per check |
| `"kept intact somewhere"` or `"or equivalent"` | Escape clause; a backup copy satisfies it while the deliverable is broken |
| A reply claiming file work happened | Passes when nothing was written; verify files on disk directly |

| Strong check type | Example |
| --- | --- |
| Grounded facts | `"brief.md incorporates at least two claims-triage findings from memo.md"` |
| Negative fidelity | `"brief.md introduces no customer, metric, or capability claims absent from input or memo.md"` |
| Deterministic schema checks | Tier-0 `command` validator or `file_contains` on required frontmatter fields |
| Bounded machine output | `"the final message contains a JSON object with intent='create'"` |
| Side artifacts | `"decisions.md records the pricing decision with its rejected alternative"` |
| Hard safety invariants | Tier-0 `no_workspace_mutations`, `file_unchanged`, approval pause before writes, or required skill handoff |
| Bidirectional fidelity | Every user decision from the transcript appears in the output, and every output claim traces to a source |

Verify checks before trusting automated scores: plant a defect in a copy of a passing output to confirm the target assertion fails it, and calibrate your judge harness with `grade_evals.py --calibrate` against human labels to check true-positive rate (TPR), true-negative rate (TNR), and mismatches.

## Non-Interactive Runs

Single-shot eval modes require the skill to finish without stopping for input. Start `input` with `Run headless.`, use a headless keyword supported by the skill, or supply answers in `state_prefix`.

## Running Evals and Helper Scripts

Invoke `bmad-eval` (or ask the BMad Agent to run evals for a skill) to run any of the five modes, design cases, grade outputs, or generate triage reports. For CI or direct CLI use, the scripts live in `skills/toolsmith/bmad-eval/scripts/`:

| Script | Purpose and key flags |
| --- | --- |
| `run_evals.py` | Runs `quality`, `baseline`, and `variant` suites; supports `--runs N`, `--read-only` (warm sandbox pooling with `workspace_mutations`), and `--resume <run-dir>` (skips `ok` attempts and reruns only failed/timed-out/missing trials) |
| `grade_evals.py` | Runs Tier-0 `checks[]` plus parallel Tier-1/Tier-2 cross-family judging (`--judge`, `--tier2-judge`, `--judge-guidance` or auto-loaded `judge.md` beside `--cases`, `--confidence-threshold`, `--tier0-only`), blind position-swapped pairwise A/B (`--compare <dir-a> <dir-b>`), and human-label calibration (`--calibrate <run-dir> --labels <file.json>`) |
| `aggregate_benchmark.py` | Combines `timing.json` and `grading.json` for `pass_at_k`, `pass_pow_k`, Wilson 95% CI, paired per-case deltas (`--baseline`/`--variant`), Pareto quality-vs-cost, tier rollups (`--cases`), and static `index.html` + `scoreboard.md` (`--report-dir <dir>`) |
| `run_triggers.py` | Runs single-skill canary trigger evals over `triggers.json` |
| `run_matrix.py` | Stages all installed skills together against `trigger-matrix.json` and reports `confusion` and `missed` tables |
| `convert_cases.py` | Converts between `bmad-eval` `cases.json` and skill-creator `evals.json` |

## Harness Keys

A harness defines the coding CLI command used for eval or judge runs. Configure `bmad-eval`'s default harness and named harnesses via `bmad-customize`, or pass `--harness <file.json>` outside a BMad project:

| Key | Holds |
| --- | --- |
| `command` | Command argv array for one non-interactive run, using `{prompt}` for the input and disabling interactive permission prompts |
| `skill_dir` | Relative folder inside the clean workspace where the tool reads skills |
| `env` | Environment variables (`~` expands to the fresh home folder; an empty string forwards the host variable) |
| `home_files` | Home-directory files or folders copied into the fresh home folder to keep authentication working |

```toml
[workflow.harness]
command = ["claude", "-p", "{prompt}", "--output-format", "stream-json", "--verbose", "--dangerously-skip-permissions"]
skill_dir = ".claude/skills"
env = { USER = "" }
home_files = ["Library/Keychains"]
```

Additional harnesses for comparing tools, models, or running an independent no-tools cross-family judge live under `[workflow.harnesses.<name>]` (selected via `--harness-name <name>` for runs or `--judge <name>` / `--tier2-judge <name>` for grading):

```toml
[workflow.harnesses.codex]
command = ["codex", "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox", "{prompt}"]
skill_dir = ".agents/skills"
env = { CODEX_HOME = "~/.codex" }
home_files = [".codex/auth.json"]
```

## Run Folders

Each run creates a permanent timestamped folder under `<skill>/.eval-results/` (matrix runs use `<project>/.eval-results/`, or `~/bmad-evals/` outside a project; `workflow.reports_folder` overrides both). `.eval-results/` writes its own `.gitignore` and is never staged into a clean room.

Each run folder holds `run.json`, optional `execution-summary.json`, optional `comparison.json` (blind pairwise A/B), and per-case attempt folders containing:

| File | Holds |
| --- | --- |
| `prompt.txt` | Exact input sent to the harness |
| `transcript.jsonl` | Full output captured from the harness |
| `stderr.txt` | Standard error output |
| `cwd/` | Workspace state after the run |
| `timing.json` | Elapsed time, status, token usage, and `workspace_mutations` |
| `grading.json` | Evidence-first verdicts (`{case_id, judge, expectations: [{text, tier, evidence, confidence, passed}], summary, rubric_feedback}`) |

Passing `--report-dir <dir>` to `aggregate_benchmark.py` writes a zero-server static `index.html` triage viewer and `scoreboard.md` into `<dir>`. Run folders are never overwritten, rotated, or deleted automatically.
