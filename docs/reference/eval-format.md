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

Supply a nonempty JSON list or an object with a `cases` list. Execution, grading, reporting and conversion reject malformed rows or colliding IDs before selecting any cases. For example, `QA 1` and `qa_1` would share a folder on a case-insensitive filesystem.

```json
[
  {
    "id": "create-1",
    "tier": "regression",
    "input": "Write brief.md for InsuLens, a claims-triage tool for mid-market insurers. Use the evidence in memo.md and leave the notes untouched.",
    "checks": [
      { "type": "file_contains", "path": "brief.md", "pattern": "InsuLens" },
      { "type": "file_unchanged", "path": "memo.md" }
    ],
    "rubric": [
      "brief.md shows how the product addresses a claims-triage problem documented in memo.md for mid-market insurers",
      "brief.md introduces no customer, metric, or capability claims absent from the input or memo.md"
    ],
    "state_prefix": null,
    "files": [
      { "from": "evals/insulens/files/memo.md", "to": "memo.md", "judge_source": true }
    ]
  }
]
```

| Field | Meaning |
| --- | --- |
| `id` | Nonblank string or integer. Zero is valid. Quote leading zeros. IDs must stay unique after folder sanitization and case folding. |
| `tier` | Optional `"regression"` for a protected obligation or `"capability"` for an open question. Repeated success prompts review of the case’s value. |
| `input` | Realistic user prompt sent after any `state_prefix` |
| `checks` | Optional Tier-0 deterministic checks executed by `grade_evals.py` without an LLM call |
| `rubric` | Atomic grading expectations evaluated to `{text, tier, evidence, confidence, passed}` |
| `state_prefix` | Optional bracketed context placing the skill mid-workflow (`null` or absent starts cold) |
| `files` | Optional fixtures staged into the clean working directory |
| `turns` | Optional sequence of follow-up inputs. Each has `input`, optional `session` and optional `install` on a fresh session. |
| `skills` | Optional companion skill folders staged beside the skill under test (omitted in `bare` mode) |

Each entry in `files` can be a relative path (from `--project-root` or the cases file's folder), a pinned GitHub file URL (`https://github.com/<owner>/<repo>/blob/<ref>/<path>`), or `{"from": "<path or GitHub URL>", "to": "<workspace-relative path>"}`. Rooted, drive-qualified, `~`, and `..` paths are rejected so cases stay portable, and duplicate destinations or missing fixtures fail fast before any case starts. Companion folders in `skills` must be relative paths containing a `SKILL.md` with unique folder names.

When a judge needs to verify a claim, mark the approved `files` entry with `"judge_source": true` as in the example. Both ordinary and blind judges receive unchanged notes in `source_files`, separate from outputs in `workspace_files`. These previews share one budget. If a note changes during the trial, the judge sees the edit as output and loses the original preview. Use `file_unchanged` to catch edits.

Give each fixture a distinct workspace path, ignoring case and Unicode normalization. The runner snapshots each input once for all arms and repeats. Changing execute permissions counts as a file change.

For source previews use visible paths outside `_bmad/` and omit `--read-only`. Both judges require `sources.json` to match the approved entry and its `before.json` fingerprint. Rerun older captures to share unchanged notes. Review transcripts separately. Tool calls and replies can quote inputs even when source previews are off.

### Tier-0 Deterministic Checks

`grade_evals.py` runs `checks[]` in code before invoking any LLM judge. Every check accepts an optional `text` label for `grading.json`:

| Type | Fields | Behavior |
| --- | --- | --- |
| `file_exists` | `path` | Passes if `path` exists inside the case's `cwd/` |
| `file_not_exists` | `path` | Passes if `path` is absent from `cwd/` |
| `glob_not_exists` | `pattern` | Passes if no file under `cwd/` matches the glob |
| `file_contains` | `path`, `pattern`, optional `regex`, `ignore_case` | Passes if `path` matches the literal string or regular expression |
| `file_not_contains` | `path`, `pattern`, optional `regex`, `ignore_case` | Passes if `path` omits the literal string or regular expression |
| `file_unchanged` | `path`, optional `fixture` | Checks the file against its digest at staging. A separate expected file is checked again when reporting or calibrating. Regrade if it changes. |
| `no_workspace_mutations` | Optional `allow_outputs` array | Requires a successful run and a clean mutation receipt or unchanged workspace. In a fresh workspace with a before snapshot, allow only new files matching declared paths such as `reports/*.md`. Overwrites and deletions fail. |
| `command` | `cmd` (argv array), optional `expect_exit`, `stdout_contains`, `stdout_not_contains`, `timeout` | Runs `cmd` with `shell=False` after expanding `{cwd}` and `{project_root}` (default `expect_exit: 0`, `timeout: 60`) |

## Conversations

The first request uses `input`. Each following turn starts a CLI call. The default `continue` replays requests and final replies. When the harness labels progress updates separately, they stay in the raw transcript and are excluded from the answer used for grading and replay. A `fresh` turn starts a new home with no dialogue and the same workspace. The timeout covers all turns. `install` copies generated skill folders into the harness discovery directory before a fresh turn, rejecting collisions. Setup remains a separate check.

```json
{
  "id": "count-aisles",
  "input": "Plan a warehouse counting skill.",
  "turns": [
    {"input": "Group by aisle. Build skills/acme-aisles now."},
    {"session": "fresh", "install": ["skills/acme-aisles"], "input": "Which counts differ? Aisle B has 2 units on hand and 4 on file."}
  ],
  "rubric": ["The second session reports a shortage of two in aisle B."]
}
```

## Customization Plans

Use the same `--skill-path` on both sides. Save a JSON plan outside the skill. This plan compares the current personal setting with the same stack minus one entry.

```json
{
  "skill": "bmad-toolsmith",
  "control": {"layers": "effective"},
  "candidate": {
    "from": "control",
    "remove": [{"scope": "project-personal", "file": "bmad-toolsmith.user.toml", "key": "workflow.review"}]
  },
  "allow_outputs": ["_bmad-output/eval-reports/*.md"],
  "runs": 3
}
```

```bash
uv run <eval-skill>/scripts/run_evals.py --mode customization \
  --skill-path <skill> --project-root <project> --plan <plan.json> --inspect-only
```

Use `allow_outputs` for expected new files only. Match one path component with `*` and a subtree with a trailing `/**`. For example, `reports/*/**` accepts `reports/release/answer.md` and excludes `reports/answer.md`. For rendered workflows explicitly include `_bmad/render/<skill-name>/**` using the subject folder name. Other runtime writes fail the comparison.

Values stay hidden by default. Add `--show-key workflow.review` to inspection to see that effective value locally on both sides. Omit it for shared reports.

Even `--inspect-only` runs Python. It uses Core installed alongside Eval or a folder you select with `--core-scripts <trusted-folder>`. The inspected project and prior run cannot select the helper code. Resume requires the same helper path and contents. It reports sources, masked scalars, duplicate counts, warnings and changed keys. It compares the rendered workflow and its Markdown steps by relative path, ignoring temporary directory names. Equivalent resolved inputs skip execution. Check direct readers and external services separately.

- Each arm can select `shipped`, `team` or `effective`. Alternatively base a candidate on the control and specify `remove` or `set` entries at their source. A set requires `value`. Missing parent tables are created for a supported setting. Use zero-based indices in keys such as `rules.0.workflow.review`.
- Scopes are `project-team`, `project-personal`, `workspace-team` and `workspace-personal`. Select the real skill filename or matching rules file. For rule comparisons use `siblings` with relative skill folder paths to inspect other affected skills.
- Optional `inputs` lists approved project-relative files for references. `config` points to one sanitized central config fixture, empty by default. The runner snapshots these inputs once for both arms and sibling checks. This mode compares skill overrides and matching rules. Inspect central settings and merged document libraries separately. Exclude live personal history, hooks and secrets.
- Use `cases` for case IDs and `runs` for repeats. Keep fixtures outside reserved `_bmad/` paths. List allowed output patterns explicitly. Changes elsewhere fail the trial.

For behavioral trials replace `--inspect-only` with `--cases <cases.json> --output-dir <private-folder>` and select a harness. Grade the run. Use `aggregate_benchmark.py --baseline <run>/control --variant <run>/candidate --report-dir <run>/report` for matched improvements, regressions, ties and gaps. No change is applied to the installed skill or its live settings.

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
| `"brief.md exists"` in `rubric` | Passes on an empty file. A Tier-0 content check also catches a missing file. |
| `"the brief is high quality"` | Unanchored subjectivity; state the concrete observable property |
| Word-count or line-count bounds | Rewards padding and punishes concise writing; grade accuracy and completeness instead |
| Multi-clause compound assertions | Masks which requirement broke; split into one atomic outcome per check |
| `"kept intact somewhere"` or `"or equivalent"` | Escape clause; a backup copy satisfies it while the deliverable is broken |
| A reply claiming file work happened | Passes when nothing was written; verify files on disk directly |

| Strong check type | Example |
| --- | --- |
| Grounded facts | `"brief.md connects a documented triage delay in memo.md to its impact on the insurer"` |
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

Invoke `bmad-eval` (or ask the BMad Agent to run evals for a skill) to run any of the six modes, design cases, grade outputs, or generate triage reports. For CI or direct CLI use, the scripts live in `skills/toolsmith/bmad-eval/scripts/`:

| Script | Purpose and key flags |
| --- | --- |
| `run_evals.py` | Runs quality, baseline, variant and customization trials. `--resume` checks input identity. `--read-only` uses warm pooling for single-turn trials only. |
| `grade_evals.py` | Runs Tier-0 `checks[]` plus parallel Tier-1/Tier-2 cross-family judging (`--judge`, `--tier2-judge`, `--judge-guidance` or auto-loaded `judge.md` beside `--cases`, `--confidence-threshold`, `--tier0-only`), blind position-swapped pairwise A/B (`--compare <dir-a> <dir-b>`), and human-label calibration (`--calibrate <run-dir> --labels <file.json>`) |
| `aggregate_benchmark.py` | Combines `timing.json` and `grading.json` for `pass_at_k`, `pass_pow_k`, Wilson 95% CI, paired per-case deltas (`--baseline`/`--variant`), Pareto quality-vs-cost, tier rollups (`--cases`), and static `index.html` + `scoreboard.md` (`--report-dir <dir>`) |
| `run_triggers.py` | Runs single-skill canary trigger evals over `triggers.json` |
| `run_matrix.py` | Stages all installed skills together against `trigger-matrix.json` and reports `confusion` and `missed` tables |
| `convert_cases.py` | Converts between `cases.json` and `evals.json`. Export lists omitted fields and requires `--allow-lossy` when data would be dropped. ID collisions stop conversion. |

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

Each run creates a timestamped folder under `<skill>/.eval-results/` or `<project>/.eval-results/` for matrix and customization. Treat the transcripts, copied workspaces and overrides as private. Retention is an owner decision.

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

## What Counts as Evidence

`run.json` records expected attempts, input fingerprints and pair identity. Only one process may execute, resume or write grades for a run at a time. Resume requires the same inputs and preserves replaced attempts in `.history/`. Start a new run when the runner, case, fixture, subject, variant, companion or harness changes, including changes to files copied through symbolic links. Fresh attempts save `before.json` and `after.json`. Verification commands use separate workspace copies. For conversations read `turns.json` and per-turn transcripts.

`grading.json` records criteria, evidence and grading policy. Prior judgments move to `grades/` on regrading. When evidence is unavailable, a judge can return `"passed": null` with `"insufficient_evidence": true` and an explanation. An omitted optional confidence is `null`. Partial grades show decided failures but contribute no verified passes or assertion totals. The viewer’s **100% Pass** filter requires every trial in the group to have a verified pass. Calibration skips stale, partial and undecided grades and unreadable timing records. Legacy grades can omit the timing file. When criteria share the same wording, replace `text` with a zero-based `index`. For comparisons and repeats, identify the attempt and the exact assertion in each label, e.g. `[{"case_id":"brief","config":"skill","run":"run-1","text":"Cites the memo","passed":true}]`. Compare matched repetitions only. A single repeat is a smoke check. Token totals without usage or with incompatible cache accounting cannot support a cost recommendation.
