# Review lenses

## Find

Use the requested name or path. Match filenames first. Accept a unique name in ordinary words. Ask if names are ambiguous. For a list or recommendation, return just names and short descriptions from frontmatter. Keep bodies out of tool results until selected.

Resolve a name in this order, highest first. Check only direct Markdown children of each folder.

1. Existing inline overrides by code, including disabled entries.
2. Personal files in `_bmad/custom/personal/reviews/`.
3. Team files in `_bmad/reviews/` and extra `{workflow.lens_folders}` (project-relative or absolute).
4. Built-ins in this skill’s `references/lens-*.md`.

Report a missing, disabled or invalid selection. Ask about same-level duplicates. Never silently substitute a different lens.

### Existing overrides

In a configured project, query the resolver again with only the library keys. Filter its output **in the same command** with this example or a local equivalent. Never return the unfiltered array to chat.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow.lens_folders --key workflow.lenses | jq '{folders: .["workflow.lens_folders"], lenses: [.["workflow.lenses"][] | {code, name, disabled: (.instruction == "")}]}'
```

For browsing, include `when` and `applies_to` in that projection. For a selected inline code, replace the filter with `jq --arg code "<selected-code>" '.["workflow.lenses"][] | select(.code == $code)'`. If filtering fails, disclose the gap before relying on a lower-priority definition.

## Save or revise

Distill the repeatable questions, criteria, evidence, order and exceptions from the user's example and corrections. Refer to maintained standards. Leave out case facts, personal answers and prior verdicts. Keep a preferred artifact preset by name only. Save a separate preset only when asked.

Default to personal. Use the team folder on request. Without setup, agree on a location. State the scope and check for collisions. Before a personal write, create the library’s own `.gitignore` with `*` if missing. Preserve existing ignores. In Git, verify the destination with `git check-ignore` before writing. If exposed, stop and explain. Never fall back to sharing.

Write one `<name>.md` with a lowercase hyphenated name. Omit `preset` unless chosen.

```markdown
---
name: end-credits
description: Compare final credits with the signed release sheet.
preset: editor-brief
---

Check spelling and order. Use approved screen names. Cite timecodes where available. From a transcript alone, leave timing unverified.
```

Keep team references available to teammates. Preserve unrelated content on revision. Leave installed files untouched. Verify which definition resolves and show the next invocation.

## Apply

Read only the selected files in full. Resolve relative references beside each file. Honor the requested sequence and any inline `after` dependency between selected checks. If structure or prose is selected, resolve `--key workflow.reader_type --key workflow.style_guide` as defaults for those checks only.

Apply the lens to the review. It grants no new permissions. Say which checks ran and which lacked evidence. A lens’s `preset` is a preference for a requested report. The current request wins. Clarify competing preferences only if a report is wanted.
