# Production intent

Write a decision record for the people who will build, test or decline this capability. Work from an explicit request to distill or maintain the matching run. A new experiment alone leaves an existing checkpoint unchanged.

## Save one consistent record

Save `production-intent.md` beside the mission unless the user chose another destination. If resuming, recover the actual checkpoint and mission paths first. Resolve any ambiguous run or conflicting file before writing.

Read the existing pair before an update. Merge new evidence and hardening gaps in place. Preserve decisions and limits, mark superseded claims, and refresh the date. Keep a follow-up provisional until the user chooses to record it. Check the mission and checkpoint agree on the outcome, evidence and reviewed revision. If either write fails, report which record is incomplete before handoff.

Use this frontmatter. Omit the initiative field when unset. For a withheld verdict use YAML null and explain the outstanding check in the body.

```yaml
---
title: "<short capability or decision>"
status: intent
initiative: "<active initiative>"
moonshot_outcome: "<BREAKTHROUGH | PARTIAL LANDING | HIT WALL>"
updated: "<YYYY-MM-DD>"
sources:
  - "<relative path from this checkpoint to the actual mission record>"
---
```

Derive sources from the files actually kept, including a custom mission filename or relocated checkpoint. Add retained prototypes and checks when useful. Verify that each relative path resolves to its intended file. Describe unavailable or temporary evidence in the text without making a durable link to it.

## What the team needs

Use each subsection title below as a level-two heading in the checkpoint. Distinguish fresh measurements from prior reports and label unverified production assumptions `[ASSUMPTION: ...]`.

### Intent & Target Capability

Who needs what outcome, the original claim, the observed result and the decision it supports. For a wholly refuted attempt, say “No mechanism survived.” Record the disproved claim and evidence, and recommend against proceeding on that basis.

### Carry Forward vs. Throw Away

Separate reusable mechanisms, tests and evidence from mocks, hardcoded behavior and shortcuts. An empty carry-forward list is valid.

### Production Hardening Gaps

Identify the specific unresolved defects, operational risks and checks required before real use.

### Hard Walls & Locked Invariants

Preserve non-negotiable constraints and demonstrated limits. Make the scope of any impossibility claim explicit.

### Validation Gates & Next Path

Name the next decision, its evidence threshold and any real-world test. For a blocked or failed approach, say what new evidence or changed condition would justify reopening it.

Confirm the saved paths and report any inconsistencies. If a follow-up is already requested, continue it. Otherwise offer the relevant choices to push further, hand off or wrap up, including what to do with remaining scratch work.
