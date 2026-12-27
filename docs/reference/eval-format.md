---
title: Eval Format
description: 'Versioned JSON definitions, rubrics, frozen run manifests and evidence records for BMad Eval.'
sidebar:
  order: 5
---

[BMad Eval](../toolsmith/bmad-eval.md) uses JSON for portable test definitions and results. TOML holds preferences for the environment. Markdown can hold longer briefs and the report you read.

A conversational run needs no JSON files. Use these formats to save reusable definitions or export a run for tools that consume detailed records. The manifest and results requirements below apply to those exports.

## Files and versions

For `skills/acme/interview`, keep definitions in `evals/acme/interview/`. Use the skill name alone for an installed target. Put a shared routing matrix under `evals/suites/<install>/`. Keep private runs outside the skill and the subject workspaces.

The installed `bmad-eval` folder includes JSON Schema Draft 2020-12 files in `schemas/` and matching examples in `assets/`. A consumer can load all nine schemas locally, registering each by its relative `$id`. Keep the schemas together so references resolve offline.

| Schema | Document |
| --- | --- |
| `suite.schema.json` | Named selections across test definitions |
| `access.schema.json` | Optional restrictions for scenarios that need them |
| `cases.schema.json` | Fixed requests, fixtures and criteria |
| `gauntlet.schema.json` | Ghosts, scenarios, builds and selected combinations |
| `triggers.schema.json` | Isolated queries |
| `matrix.schema.json` | Expected routing across installed skills |
| `rubric.schema.json` | Criteria shared across tests |
| `manifest.schema.json` | Frozen plan of a run |
| `results.schema.json` | Trial status, ratings and evidence |

The format version is `1.0`. Use `schema_version` on mixed suites, gauntlets, manifests and results. Existing lists use the v1 row format. A breaking change needs a new major version. Preserve the original inputs with each run.

Check references as well as document shape. IDs must be unique within their collection. Each selected ghost, scenario, profile and variant must exist. Resolve relative brief and rubric paths from the definition. Restrict fixture sources to agreed inputs and destinations to the trial workspace.

## Project settings

Use the request first, then suite entry overrides, the selected definition, personal settings, team settings and shipped defaults. Keep machine-specific values out of shared definitions. Use profile names in a gauntlet and freeze their effective values in the private run.

| Setting under `[workflow]` | Meaning |
| --- | --- |
| `workspace` | Where to stage the build under test |
| `session_harnesses` | How to open, drive and revisit live sessions |
| `profiles` | Named harness, model and optional effort combinations |
| `subject_models` | Preferred subject profiles |
| `driver`, `evaluator` | Profiles for playing the ghost and judging evidence |
| `concurrency` | Parallelism preference for this environment |
| `isolation` | How to preserve intended project context or set up a cleanroom on this host |
| `selection`, `reporting`, `retention` | Suggested subset, report style and private evidence lifecycle |
| `reports_folder` | Run location, defaulting to `{output_folder}/eval-reports`. Choose a private override if that folder is tracked or shared |
| `icon` | Chat prefix, empty to hide |

```toml
[workflow]
driver = "default"
evaluator = "reviewer"
concurrency = "Two subject sessions at a time"

[workflow.profiles.default]
harness = "Interactive session"
model = "Team driver model"

[workflow.profiles.reviewer]
harness = "Fresh review session"
model = "Team review model"
```

## Mixed suites

Point a `suite.json` at existing files. Choose entries by ID or tag. Use `select` for case IDs, gauntlet suite IDs or one-based query row numbers, always as strings. Omit it to include the entire definition.

```json
{
  "schema_version": "1.0",
  "id": "interview",
  "subject": "interview-coach",
  "decision": "Can beginners find the coach and complete an interview?",
  "entries": [
    {"id": "find", "technique": "trigger", "file": "triggers.json", "tags": ["smoke"]},
    {"id": "memo", "technique": "single", "file": "cases.json", "select": ["brief"]},
    {"id": "coach", "technique": "ghost", "file": "gauntlet.json", "select": ["comparison"]}
  ]
}
```

Resolve each file relative to its owner. The installed Trigger Eval scope uses `matrix`. Keep a separate manifest and results per entry and link them from a common report. `suite_file` and `entry` in the manifest connect the run to the selection.

### Optional access restrictions

For a normal run, omit `access`. Describe the environment in the manifest’s `setup`. A cleanroom keeps the complete installation and normal host capabilities. Exclude unrelated rules, history, skills and inherited connectors. Include external connectors only when explicitly in scope.

For a constrained scenario such as an offline exercise, see `assets/access.json`. Declare `access` on a suite, entry, gauntlet or case collection. An entry replaces the inherited declaration. Specify `subject` and any other roles used. Ghost Evals use all three. Each role lists `tools`, `connectors`, `context` and `network`. Empty arrays mean none.

Record explicit restrictions in the manifest. Check them on the host using capability names or synthetic data. Record the check in `isolation.evidence`. Exclude compromised trials and dependent judgments. If a required boundary cannot be verified, record the gap and leave the verdict unknown. An omitted isolation record makes no claim of verified isolation.

## Cases

A single eval supplies one natural request. Use a list or an object with a `cases` list. An object can also name the subject, variants, subject profiles, repetitions, evaluator and access requirements.

```json
[
  {
    "id": "brief",
    "input": "Summarize notes.md for the next shift.",
    "files": [{"from": "notes.md", "to": "notes.md", "judge_source": true}],
    "rubric": ["Preserves the outstanding decision", "Names the owner"],
    "checks": [{"type": "file_unchanged", "path": "notes.md"}]
  }
]
```

Use a fixture path or an object with `from` and `to`. Look in the approved project root first, then beside the case file. Keep distinct destinations inside the trial. Give the judge only frozen originals marked `judge_source: true` as source material, separately from deliverables. List companion skills in `skills` and put any starting state in `state_prefix`. A `bare` trial gets the same inputs without the skill or its companions.

Freeze the completed workspace and transcript before grading. Run each trusted `command` from its own disposable copy of the workspace with a copy of `../transcript.jsonl` beside it. Pass `cmd` as arguments without a shell. Substitute the read-only trusted checkout for `{project_root}` and the disposable workspace for `{cwd}`. The defaults are `expect_exit: 0` and `timeout: 60` seconds. Apply `stdout_contains` and `stdout_not_contains` when supplied. Separate a broken or skipped check from a failed expectation.

For a scripted replay, Eval sends each saved `turns[].input` after the previous reply. The session continues by default. Set `session` to `fresh` to start a new conversation in the same workspace. List generated skill paths in `install` to stage them before that turn. Use a gauntlet for adaptive follow-ups.

## Gauntlets

The scenario describes the situation, opening, finish and optional fixtures and turn limit. The ghost brief describes private knowledge and behavior. Use `brief` for inline text or `brief_file` for a Markdown path. Keep future replies open.

```json
{
  "schema_version": "1.0",
  "id": "intake",
  "subject": "interview-coach",
  "ghosts": {
    "rushed": {"brief": "You have $600. Mention it only if asked. Leave if the interviewer repeatedly asks the same thing."}
  },
  "scenarios": {
    "party": {
      "situation": "You are organizing a small neighborhood event.",
      "opening": "Can you help plan a neighborhood party?",
      "finish": "A practical plan or the organizer gives up.",
      "max_turns": 8
    }
  },
  "variants": {"baseline": "git:dev", "candidate": "working-copy"},
  "suites": [{
    "id": "comparison",
    "scenarios": ["party"],
    "ghosts": ["rushed"],
    "variants": ["baseline", "candidate"],
    "subject_profiles": ["default"],
    "rubric": ["Asks about budget before committing to purchases"]
  }]
}
```

Each suite's `subject_profiles` lists names from `workflow.profiles`. Omit it to use the defaults from `workflow.subject_models`. You can also name a `driver` and an `evaluator` for the suite.

Within a selected suite, multiply scenarios × ghosts × variants × subject profiles × repetitions. Repetitions default to one. Use separate suites to specify combinations that shouldn't be crossed. Record the actual pinned build for each variant before launching.

## Shared rubrics

Use a list of short binary expectations, richer criterion objects, or a mix. Reference a reusable list with `"rubric": {"file": "rubric.json"}`. A criterion object has an `id`, a `criterion` and a `type`.

Use distinct named IDs within a rubric, including when it lives in a separate file. The schema reserves `rubric-N` and `check-N` for generated ratings, where N is a positive integer starting at 1. Rename any conflicting criteria before starting a new run. Keep existing run records intact.

| Type | Rating |
| --- | --- |
| `binary` | True or false |
| `numeric` | A number between `minimum` and `maximum`, interpreted using `anchors` |
| `ordinal` | One of the declared `levels`, ordered from low to high |
| `comparative` | Matched `trial_ids` and the winning trial ID, with a null winner for a tie |
| `observational` | An observation in words |

Two trials can test the same build on different models. Attach the same comparison to each matched trial. For example, `{"trial_ids":["current-a","current-b"],"winner":"current-b"}` picks the second model. Use `"winner": null` for an observed tie and `"value": null` when evidence is missing. Include every side once and check that any winner belongs to the group.

A numeric `pass_at` sets a minimum acceptable score. Define what must pass with `required`. Use optional positive weights for an agreed aggregate. Keep a hard failure visible regardless of the aggregate. Missing evidence produces a null rating and an explanation. Confidence and simulation fidelity are separate from quality.

## Trigger queries

```json
[
  {"query": "Help me draft release notes", "should_trigger": true},
  {"query": "Edit the blog post", "should_trigger": false}
]
```

## Trigger matrix

```json
[
  {"query": "Send in the ghosts", "expect": "bmad-eval"},
  {"query": "What is 3 + 4?", "expect": null}
]
```

Use `also_ok` for acceptable alternatives. A null expectation permits no load or only listed alternatives. Keep unmeasured probes separate from completed misses. Report selection rates and unexpected competitors.

Use `loaded` for native selection events, or for emitted markers as a proxy. Name the signal in the run setup. A marker alone cannot prove which other files the host opened. In `inspected`, list the IDs of skills whose instructions the agent read, including skills it then declined.

An empty `loaded` array requires a verified native no-match or an explicit no-match reply under the agreed probe rules. If selection could not be measured, record the probe as `failed` or `blocked`, explain why and omit `loaded`.

## Run folders

Run trials in parallel with one coordinator writing `results.json`. To resume, confirm the previous writer has stopped, reread the latest file and reconcile it with all sessions and trial folders. If ownership is uncertain, keep the run read-only. Once every planned trial has a status, retain that snapshot for grading. Keep later attempts and assessments traceable to the snapshot they used.

- `manifest.json` freezes the input definition, technical setup, profiles and trial list. The `builds` map links each variant to an exact revision or retained snapshot, for example `{"current":"snapshots/current/","bare":"bare"}`. Every trial has an ID, input ID, variant, subject profile and repetition. Ghost trials also identify their suite, ghost, driver and evaluator.
- `results.json` records status by trial ID, the session or transcript, artifacts and reasons for stopping. Each rating carries its criterion ID, value, reason and evidence. Copy an object’s `id` exactly. A plain string takes its one-based position in the full rubric. For example, a named `accuracy` criterion followed by a string yields `accuracy` and `rubric-2`. Mechanical checks use `check-1`, `check-2` and so on. Ghost trials assess fidelity separately. Routing trials list loaded skills.
- `trials/<id>/` retains the available transcript, actions, created files and driver notes. Preserve the original sessions for review.
- `report.md` explains the decision, matched comparisons, exclusions, evidence and recommended follow-up.

Use `regrade_of` to refer to earlier results when reassessing saved evidence. Keep the original ratings. A Single or Ghost pass needs at least one non-null rating. Check all required criteria, evidence, bounds, thresholds, reference IDs and matched coverage against the frozen inputs. For a required 1–3 score with a minimum passing grade of 2, a supported 3 passes. A pass without ratings fails schema validation. A 5 is structurally valid but outside the agreed scale. Treat both unsupported verdicts as unknown.

Join on `run_id` and planned trial `id`. A retry has a fresh ID and `retry_of` pointing to the previous attempt. Follow that chain to the original planned ID. Retain every outcome, including blocked and failed trials, and count the planned trial once. A changed definition starts a new run. Never overwrite a prior assessment when regrading.

## Customization plans

Inspect the effective settings and their sources before choosing a behavioral test. Look for higher-precedence values masking team choices and for repeated list items. Compare the resulting workflow or rendered branch on identical examples. Keep edits isolated from the user's installed settings.
