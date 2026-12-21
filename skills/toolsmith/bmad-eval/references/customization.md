# Test an override

Keep the shipped skill fixed. Ask which decision should improve and which behavior must survive. Identify the installed skill path and its `customize.toml`. Inspect the effective setting and the place the skill actually reads it. Use synthetic examples or inputs the user approved. A private project copy can contain personal settings. Agree on what can be staged, sent to the harness or judge, and retained.

## Inspect without a harness

Create a comparison plan outside the skill. For example, isolate the personal setting masking a team review rule.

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
uv run "{skill-root}/scripts/run_evals.py" --mode customization \
  --project-root "{project-root}" --skill-path "<skill>" --plan "<plan.json>" --inspect-only
```

Use `allow_outputs` for expected new files only. Match one path component with `*` and a subtree with a trailing `/**`. For rendered workflows explicitly include `_bmad/render/<skill-name>/**` using the subject folder name. Other runtime writes fail the comparison.

Values stay hidden by default. Add `--show-key workflow.review` to inspection to see that effective value locally on both sides. Omit it for shared reports.

Even inspection runs Python. Use Core installed alongside Eval or select a trusted `--core-scripts <folder>` explicitly. Resume with the same path and contents. Review any project harness command before live use. Choose `shipped`, `team` or `effective` independently for either arm. A bundle comparison cannot attribute a difference to a single rule.

To isolate one change use `from: control` with `remove` or `set` entries. A set also needs `value`. Missing tables can be added by setting a supported key. Use project or workspace scope suffixed by `-team` or `-personal`, the actual filename, and a dotted key. Use zero-based indices for rule or list entries, for example `rules.0.agent.persistent_facts.1`. Apply removals from the highest index first.

Core resolves each staged stack in precedence order. The inspection lists contributing files and rule names or indices, masked scalars, duplicate counts, warnings, changed keys and rendered workflow changes. Check the last source for a scalar. Ordinary lists append. A matching `id` or `code` replaces a whole entry. Inspect replacements for missing fields. A key change alone does not prove different behavior. If resolved inputs match, the runner skips paid trials. Check direct source readers separately.

Use `siblings` with project-relative skill folders to inspect rule effects on another skill and an unaffected control. These comparisons cover the selected skill overrides and matching rules only. Hold central settings constant with an approved `config` fixture and use `inputs` for relative files under the project. Both arms and siblings use the same snapshot. An omitted config starts empty. Avoid live memory, external paths and unreviewed globs.

Test central config and template libraries separately in two disposable projects. Compare `resolve_config.py --check` and resolved keys for config changes. For template changes, compare the outputs of `list_templates.py --libraries-of <skill-path> --template <id> --merge <output>` from each project root.

## Compare behavior

Use common cases, including a problem case, a healthy control and an explicit user request taking precedence. Return to the normal harness confirmation. Run the same command without `--inspect-only`, adding `--cases <cases.json> --output-dir "<private-folder>"` and the selected harness. Omit `--read-only`. The plan can select `cases` by ID. Keep fixture destinations separate from `_bmad/`. Allow only expected deliverables. Undeclared writes fail the attempt. Each side uses a fresh home and workspace. Matched pairs alternate submission order.

Read `references/grading.md` in full to grade the run and compare subjective results blind. Check that no personal values or arm labels occur in answers or transcripts before sharing or sending them for judging.

```bash
uv run "{skill-root}/scripts/aggregate_benchmark.py" --baseline "<run>/control" \
  --variant "<run>/candidate" --report-dir "<run>/report"
```

Report improvements, regressions, ties, gaps, cost and side effects separately. Treat a single pair as a smoke check. For upgrades repeat the same comparison within each release. Recommend keeping the control if evidence is weak. Show the smallest winning source edit and how to undo it. Hand only an approved change to `bmad-customize` and verify the effective result. Refer to Smithy when the shipped skill fails without overrides or the extension point is missing.
