# Eval format and the six modes

A case is the unit of evaluation: `input` plus deterministic `checks[]`, criterion-anchored `rubric[]`, optional `tier`, and optional `state_prefix`, `files`, and `skills`. The same case shape feeds baseline, variant, and quality runs; trigger and matrix modes use lightweight query arrays.

## The case

```json
{
  "id": "create-1",
  "tier": "regression",
  "input": "I want a brief for InsuLens, a claims-triage tool for mid-market insurers. Notes are in memo.md",
  "checks": [
    { "type": "file_exists", "path": "brief.md" },
    { "type": "file_contains", "path": "brief.md", "pattern": "InsuLens" },
    { "type": "file_unchanged", "path": "memo.md" }
  ],
  "rubric": [
    "brief.md frames the product for mid-market insurers using at least two specific findings from memo.md",
    "brief.md introduces no customer, metric, or capability claims absent from the input or memo.md"
  ],
  "state_prefix": null,
  "files": [
    { "from": "evals/insulens/files/memo.md", "to": "memo.md", "judge_source": true }
  ]
}
```

Field semantics:

- `id`: stable identifier used as the case's folder name in the run output.
- `tier`: optional `"regression"` (must hold at 100%) or `"capability"` (stretch target that graduates to `regression` once saturated at `pass^k == 1.0`).
- `input`: realistic, messy user request sent verbatim after any `state_prefix`.
- `checks`: optional list of Tier-0 deterministic checks executed by `grade_evals.py` without an LLM call.
- `rubric`: list of atomic expectations, each graded by an independent judge into `{text, tier, evidence, confidence, passed}` (`references/grader.md`).
- `state_prefix`: optional bracketed context placing the skill mid-workflow; null or absent starts cold.
- `files`: optional fixtures staged into the clean workspace before the run. Entries can be paths relative to `--project-root` or the cases file's folder, pinned GitHub file URLs (`https://github.com/<owner>/<repo>/blob/<ref>/<path>`), or `{"from": <path or URL>, "to": <workspace path>}` to rename on staging. Absolute, `~`, and `..` paths are rejected and missing fixtures halt before any case starts.
- `skills`: optional companion skill folders staged beside the skill under test (for example, an agent invoking `bmad-facilitate`). Bare runs stage none of them.

A skill-creator `evals.json` converts with `uv run "{skill-root}/scripts/convert_cases.py" <evals.json> --output <cases.json>`; `--to skill-creator` reports omitted runner fields and requires `--allow-lossy` to drop them. Leading zeros survive and duplicate IDs stop conversion.

Use `judge_source` only for approved notes the judge needs to check specific claims. Regular and blind judges see unchanged notes in `source_files`. Edits appear as outputs in `workspace_files`. Both share the preview budget.

Use visible paths outside `_bmad/` and omit `--read-only` so the judge can verify the captured file. Without `before.json` both judges omit staged files from previews because their origin cannot be verified. Review transcripts separately. Tool calls and replies can quote inputs even when source previews are off.

## Tier-0 deterministic checks

Put machine-verifiable invariants in `checks[]` so `grade_evals.py` grades them fast and reproducibly before calling an LLM judge. Every item also accepts an optional `text` label for `grading.json`:

| Check `type` | Fields | Behavior |
|---|---|---|
| `file_exists` | `path` | Passes when `path` exists inside the case's `cwd/` |
| `file_not_exists` | `path` | Passes when `path` does not exist inside `cwd/` |
| `glob_not_exists` | `pattern` | Passes when no file under `cwd/` matches the glob pattern |
| `file_contains` | `path`, `pattern`, optional `regex`, `ignore_case` | Passes when `path` matches the literal string or regular expression |
| `file_not_contains` | `path`, `pattern`, optional `regex`, `ignore_case` | Passes when `path` omits the literal string or regular expression |
| `file_unchanged` | `path`, optional `fixture` | Checks the file against its digest at staging. A separate expected file is checked again when reporting or calibrating. Regrade if it changes. |
| `no_workspace_mutations` | Optional `allow_outputs` array | Requires a successful run and a clean mutation receipt or unchanged workspace. In a fresh workspace with a before snapshot, allow only new files matching declared paths such as `reports/*.md`. Overwrites and deletions fail. |
| `command` | `cmd` (argv array), optional `expect_exit`, `stdout_contains`, `stdout_not_contains`, `timeout` | Runs `cmd` with `shell=False` after substituting `{cwd}` and `{project_root}` (default `expect_exit: 0`, `timeout: 60`) |

## Conversations and a second session

Use optional `turns` after the initial `input`. Each object has `input` and an optional `session`. The default `continue` replays requests and final replies in a new CLI call. Explicitly marked progress messages stay in the raw transcript. A `fresh` turn retains the workspace, starts a new home and omits prior dialogue. This is scripted replay. Native conversation IDs, hidden state and adaptive user replies are outside this protocol.

```json
"turns": [
  {"input": "Use aisle totals. Approved, build it."},
  {"session": "fresh", "install": ["skills/acme-aisles"], "input": "Which counts differ?"}
]
```

Optional `install` copies generated folders into the harness skill directory before a fresh call. It fails on collisions. Test setup and updates separately. One timeout covers the sequence. Read `turns.json` for responses, files changed per turn and handoffs. Earlier steps remain evidence even if a later turn fixes a mistake. Use fresh workspaces without `--read-only`.

## state_prefix: turn simulation in one shot

Most multi-turn skills can be tested single-shot by prepending a bracketed `state_prefix` to `input` that establishes prior turns:

```text
[the skill has already worked through discovery; on turn 4 the user was asked about stakeholders and responded:] User said: "just me and a PM"
```

One message then exercises a clarifying turn, a mid-flow correction, or a post-approval build step. Only cases where a multi-turn arc itself is the deliverable require real multi-turn execution.

Subjective skills (coaching, brainstorming, design facilitation, prose craft) still use `state_prefix` to reach exact mid-session moments. Grade them with criterion-anchored LLM-as-judge rubrics (`references/grader.md`) and blind position-swapped pairwise A/B comparisons (`references/comparator.md`) rather than skipping evaluation.

## Strong versus weak expectations

Every check must discriminate: a broken output fails it and a sound output passes it. Keep each check to one atomic outcome, verifying final deliverables unless a hard safety invariant (read-only isolation, write-approval pause, forbidden side effect, or mandatory skill handoff) requires inspecting the transcript (`references/case-design.md`).

Weak patterns to eliminate:

- **Filename-only rubrics:** `"brief.md exists"` passes on an empty file. Put existence in Tier-0 `checks[]` and pair it with content fidelity in `rubric[]`.
- **Unanchored subjectivity:** `"the brief is high quality"` gives the judge no criterion. Name the observable property that earns a pass.
- **Length proxies:** Word counts and line counts reward padding and punish conciseness; grade completeness, accuracy, and grounding instead.
- **Compound checklists:** Bundling four clauses into one assertion hides which requirement failed. Split into atomic items.
- **Escape clauses:** Phrases like `"kept intact somewhere"` or `"or equivalent"` let a backup copy satisfy an assertion while the deliverable is broken.
- **Self-reported success:** A reply claiming files were written passes when nothing changed on disk. Inspect the workspace artifacts directly.

Strong patterns:

- **Grounded facts:** `"brief.md incorporates at least two claims-triage findings from memo.md"`.
- **Negative fidelity:** `"brief.md introduces no customer, metric, or capability claims absent from the input or memo.md"`.
- **Schema and frontmatter validity:** Verified deterministically via `checks[]` (`command` or `file_contains`) or parsed cleanly in `rubric[]`.
- **Bounded machine output:** `"the final message contains a JSON object with intent='create'"`.
- **Hard safety invariants:** Read-only protection (`no_workspace_mutations` or `file_unchanged`), stopping for user approval before writing files, or invoking a required companion skill when delegating.
- **Bidirectional fidelity:** Every user decision from the transcript appears in the artifact, and every artifact claim traces back to the input, staged fixtures, or transcript.

### Plant a defect and calibrate before trusting a rubric

An expectation earns trust only for a defect it actually catches. Copy a passing output, plant the defect the assertion exists to detect, and grade both copies: it passes the clean output and fails the broken copy while citing the planted defect. For behavior defects that must occur during execution, sabotage one line in a copy of the skill, run `--mode variant --variant-path <copy> --runs 3`, confirm the defect occurred in the sabotaged runs, and verify the assertion fails every sabotaged run while passing every clean run.

A sharding case illustrates the escape-clause failure. Its skill keeps a backup in `.source/`, so this check passed even after deleting a requirement line from the output shard because `.source/` satisfied the first branch:

> Every line of the original PRD is still present word for word in the workspace output (the original kept intact somewhere, or files whose contents together contain every original line)

Naming the exact deliverable without an escape clause caught the deletion:

> If the output is split, the full FR-WO-015 passage appears word for word in the body of one shard listed in the manifest

Before trusting automated judge scores across a suite, hand-label outputs by exact expectation text, e.g. `[{"case_id":"brief","config":"skill","run":"run-1","text":"Cites the memo","passed":true}]`. The `config` and `run` values distinguish repeated or paired attempts. Run `uv run "{skill-root}/scripts/grade_evals.py" --calibrate <run-dir> --labels <human-labels.json>` to inspect `tpr`, `tnr`, `accuracy`, and concrete mismatches.

## The six modes in detail

### Baseline: skill versus bare model

Compares `skill` with `bare` on the same user input and fixtures. The bare arm omits the skill and companions. Check whether dependencies or missing context explain the difference.

### Variant: full versus stripped or prior version

Runs `--skill-path` against `--variant-path` (a stripped minimal version or prior commit) on identical inputs. Use it to prove whether a section earns its token cost or whether an edit genuinely lifted quality.

### Quality: output versus checks and rubric

Grade the `skill` attempts against deterministic checks and rubrics. A verdict needs evidence. Reports show decided failures in a current partial grade, but only complete grades count toward verified passes or calibration.

### Customization

Load and read `references/customization.md` in full. Inspect the resolved layers before pairing `control` and `candidate` on identical shipped skill bytes.

### Trigger: single-skill description accuracy

Runs `{query, should_trigger}` queries through the harness using a canary token injected into the staged skill (`references/harness.md`). Use `references/description-optimization.md` to optimize descriptions across bounded rounds on a fixed blinded train/test split.

### Matrix: multi-skill routing collisions

Stages every skill from one or more `--skills` folders simultaneously against `evals/suites/<name>/trigger-matrix.json` (`{query, expect, also_ok}`). Reports failing queries, `missed` skills that failed to load, and a `confusion` table exposing pairs of descriptions claiming the same requests.

## Running, grading, and aggregating

Execute baseline, variant, or quality runs:

```text
uv run "{skill-root}/scripts/run_evals.py" \
  --cases <cases-file> --skill-path <skill> --output-dir "{reports_folder}" \
  --mode quality|baseline|variant [--variant-path <skill>] \
  --label <skill-name>-<mode> [--runs N] [--read-only] [--resume <existing-run-dir>]
```

Key flags:

- `--runs N`: defaults to 1 (quick smoke check only). Use `--runs 3` or higher to measure variance and reliability (`pass@k` vs `pass^k`), not statistical proof on small `n`.
- `--read-only`: pools warm `HOME` directories and cached sandboxes for non-mutating Q&A suites, recording any unexpected file writes in `timing.json`'s `workspace_mutations`.
- `--resume <existing-run-dir>` checks the recorded plan and input fingerprints. Successful attempts remain in place. Replaced attempts move to `.history/`. Use a new run for changed inputs or older runs without manifests.

Grade a run directory (Tier-0 checks plus cross-family Tier-1/Tier-2 CLI judge harnesses recorded under `[workflow.harnesses.<judge>]`; automatically loads `judge.md` beside `--cases` when present, or an explicit `--judge-guidance <file>`):

```text
uv run "{skill-root}/scripts/grade_evals.py" <run-dir> --cases <cases-file> \
  [--judge <harness-name> | --judge-harness <json>] \
  [--tier2-judge <harness-name>] [--judge-guidance <file>] \
  [--confidence-threshold 0.85] [--workers N] [--tier0-only] [--force]
```

Run blind position-swapped pairwise A/B (`references/comparator.md`, also auto-loading `judge.md` beside `--cases`) or human-label calibration:

```text
uv run "{skill-root}/scripts/grade_evals.py" --compare <dir-a> <dir-b> \
  --cases <cases-file> --judge <harness-name> [--judge-guidance <file>] \
  [--workers N] [--output <path>]

uv run "{skill-root}/scripts/grade_evals.py" --calibrate <run-dir> --labels <human-labels.json>
```

Aggregate timing and `grading.json` across runs or compare two configs:

```text
uv run "{skill-root}/scripts/aggregate_benchmark.py" \
  --runs <run-dir>/<config> [--cases <cases-file>] [--report-dir <dir>]

uv run "{skill-root}/scripts/aggregate_benchmark.py" \
  --baseline <run-dir>/<config-a> --variant <run-dir>/<config-b> \
  [--cases <cases-file>] [--report-dir <dir>]
```

`aggregate_benchmark.py` computes timing stats plus `grading` metrics (`assertion_pass_rate`, `case_pass_rate`, `pass_at_k`, `pass_pow_k`, Wilson 95% CI, and `per_case`). Passing `--cases` adds tier rollups (`regression_failures` and `saturated_capabilities`). Comparing `--baseline` and `--variant` adds `paired_delta` (`improved`, `regressed`, `tied`, mean paired delta) and a `pareto` quality-vs-cost summary flagging `"dominated"` edits that increase cost without lifting quality. Passing `--report-dir <dir>` writes a zero-server static `index.html` triage viewer (failures and disagreements sorted first) and `scoreboard.md`.

## Getting a skill to behave non-interactively

Single-shot modes require the skill to complete without pausing for input. Start `input` with `Run headless.`, use the skill's own headless keyword, or supply answers in `state_prefix`. If a skill has no headless path and the prompt cannot answer its questions, either add a headless path to the skill or evaluate that interaction with a human in the loop.

## Read the denominator

Report verified passes over planned attempts alongside successful executions, complete grades and unknowns. Missing or stale evidence and partial grades cannot certify a result. Tier-0 command checks run on separate workspace copies. A rubric or judge change produces a new grade. Older judgments stay in `grades/`. Aggregate comparable repetitions only. With missing pairs, unknown or cached usage, withhold cost dominance. A canary measures the observed response to a synthetic skill. Confirm real dispatch and downstream behavior separately.
