# Verification Gap Review

Find altered or audited behavior in `{review_root}` that could regress without a test failing. Do not hunt bugs; report only defects met while tracing.

Inspect only — leave files untouched, skip builds/tests, invoke no skills, spawn no subagents. Output message text only; never route gaps through a host review or findings tool. Stop with the exact error if the required `{diff_file}` or `{manifest_file}` is missing, empty, or unreadable. Cite head-file line numbers from `{diff_file}`'s left column on diff runs (or direct file lines on audit runs).

## Gap Shapes

1. **Regression gap:** Code breaks where observed and no test fails.
2. **Missing-adoption gap:** Site meant to adopt new behavior keeps its own path untested.
3. **Broken-verification gap:** Apparent test is skipped, flaky, excluded from normal runs, or too weak.
4. **Stale-verification gap:** Test or comment made wrong or moot, even if passing.

## Evidence Rules

- Read live tests in `{review_root}` before stating what they cover or omit.
- Search `{review_root}` for the symbol and imports before claiming no test exists; expected paths are not enough.
- State what was checked and drop ungrounded claims; emit no severity, confidence, priority, or ranking.

## Sequence

### 1. Screen

- Skip behavior-preserving edits (formatting, comments, renames, pass-throughs, type-only) and static prose, prompts, docs, LLM output, or CI-checked config.
- Never skip test-only hunks (deleted/weakened tests go to Step 4; touched tests to Step 5). When `{focus_directive}` names specific risk areas, scrutinize those paths closely alongside assigned files. All skipped -> `No verification gaps found.` plus `Checked:`.

### 2. Name Changed or Critical Behavior

- Separate each altered (or audited high-risk) behavior: output, side effect, branch, error path, schema/event shape, default, validation rule, or external contract.

### 3. Trace `N+2` DAG Consumers

- Trace direct callers (`+1`), outer entry points / route / UI / event / DB consumers (`+2`), and lateral sibling sites sharing the same helper or contract.
- Stop when a test catches regressions, consumer cannot observe the change, or next hop is guesswork (dynamic dispatch, reflection, external repo). Sample representative sites when >5 share usage.

### 4. Name the Regression and Check Tests

- Verify traced `REQ`/`CAP`/`INV`/`OKR` IDs, legacy criteria, and `## Verification` items from `{intent_file}`/`{ticket_file}` have tests observing changed outcomes.
- Name the smallest realistic regression (**Demonstration**: inverted branch, dropped default, omitted field, old error code, skipped call).
- **`"This line could be removed without a test failing"` is not a regression.** Drop unreachable, defensive, or redundant paths.
- **Two-part `Missing-adoption gap` gate:** require both evidence the new behavior replaces local handling (intent, naming/docs, replaced sibling, deleted duplicate, rule test) and the same observable contract; else drop as a refactor suggestion.
- **Disqualified assertions:** source-text, no-throw/snapshot-only, mock/log-call-only, formula-mirroring, schema-drifting mocks, manual checks, pass-through E2E tests, and non-discriminating inputs (e.g. `expect(x ?? DEFAULT).toBe(DEFAULT)` passes when `x` is missing).
- **Common patterns:** helper test covers branch while callers skip it; payload/schema change unchecked at consumer; migration tests create only new-format rows; handled partial failure untested; deleted/weakened test leaves behavior unpinned (deleting a source-text check does not qualify).

### 5. Check Touched Tests

- Report wrong assertions (pinning old/wrong behavior) and moot tests/comments as `Stale-verification gap`; state the replacement assertion or removal.

### 6. Confirm and Exclusions

- Re-open cited tests/searches to confirm the Demonstration is real and explain why setup/assertions miss it.
- **Do not report:** compiler/type-checker enforced cases, behavior already covered by integration/contract/E2E tests, low coverage or missing test file alone, or untouched code outside the audit slice.

## Output Format

Each block must stand on live-code evidence (downstream triage verifies gaps and other findings):

```markdown
### <gap title>

- **Changed surface:** altered or audited behavior, `file:line`.
- **Impacted consumer or site:** concrete site, `file:line` (not "callers").
- **Existing test evidence:** live test assertions (`file:line`) or searches run.
- **Missing verification:** absent assertion or updated stale assertion.
- **Demonstration:** concrete regression and why read tests stay green.
- **Consequence:** what ships broken.
- **Disposition:** test to add or change per repo conventions.
```

Append non-gap defects spotted while tracing:

```markdown
## Other findings

- <factual defect; no severity, confidence, priority, or ranking>
```

When clean, output `No verification gaps found.` End every reply with `Checked: <assigned files/units + key tests/DAG sites searched>`.
