# Eval format

Use a nonempty JSON list or `{"cases": [...]}`. Keep cases and fixtures in the project's `evals/` tree outside the shipped skill. Use `references/case-design.md` for coverage and `references/grading.md` for verdicts.

## The case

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

Field semantics:

- `id` must be a nonblank string or integer. Zero is valid. Preserve leading zeros with a string. IDs must remain distinct after folder sanitization and case folding.
- `tier` optionally marks a protected obligation (`regression`) or a behavior under investigation (`capability`). Saturation reports repeated success. It never changes a tier automatically.
- `input`: realistic, messy user request sent verbatim after any `state_prefix`.
- `checks`: optional list of Tier-0 deterministic checks executed by `grade_evals.py` without an LLM call.
- `rubric`: list of atomic expectations, each graded by an independent judge into `{text, tier, evidence, confidence, passed}`.
- `state_prefix`: optional bracketed context placing the skill mid-workflow; null or absent starts cold.
- `files`: optional fixtures staged into the clean workspace before the run. Entries can be paths relative to `--project-root` or the cases file's folder, pinned GitHub file URLs (`https://github.com/<owner>/<repo>/blob/<ref>/<path>`), or `{"from": <path or URL>, "to": <workspace path>}` to rename on staging. Absolute, `~`, and `..` paths are rejected and missing fixtures halt before any case starts.
- `skills`: optional companion skill folders staged beside the skill under test (for example, an agent invoking `bmad-facilitate`). Bare runs stage none of them.

A skill-creator `evals.json` converts with `uv run "{skill-root}/scripts/convert_cases.py" <evals.json> --output <cases.json>`; `--to skill-creator` reports omitted runner fields and requires `--allow-lossy` to drop them. Leading zeros survive and duplicate IDs stop conversion.

Use `judge_source` only for approved notes the judge needs to check specific claims. Regular and blind judges see unchanged notes in `source_files`. Edits appear as outputs in `workspace_files`. Both share the preview budget.

Give each fixture a distinct workspace path, ignoring case and Unicode normalization. The runner snapshots each input once for all arms and repeats. Changing execute permissions counts as a file change.

For source previews use visible paths outside `_bmad/` and omit `--read-only`. Both judges require `sources.json` to match the approved entry and its `before.json` fingerprint. Rerun older captures to share unchanged notes. Review transcripts separately. Tool calls and replies can quote inputs even when source previews are off.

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
| `no_workspace_mutations` | Optional `allow_outputs` array | Requires a successful run and a clean mutation receipt or unchanged workspace. In a fresh workspace with a before snapshot, allow only new files matching declared paths such as `reports/*.md` or `reports/*/**` for files under each report folder. Overwrites and deletions fail. |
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

## Simulate prior context

Use `state_prefix` for a single decision after a known event, such as `[The user approved the plan and chose a weekly report.]`. For a headless build, supply the skill's headless keyword and required answers in the request. To test whether a skill actually pauses, corrects itself or resumes after installation, use real turns or a human participant.
