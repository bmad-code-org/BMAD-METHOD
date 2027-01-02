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
set -o pipefail
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow.lens_folders --key workflow.lenses | jq -e '
  ."workflow.lens_folders" as $f | ."workflow.lenses" as $l
  | select($f | type == "array" and all(.[]; type == "string"))
  | select($l | type == "array" and all(.[];
      (.code | type == "string" and test("\\S")) and (.instruction | type == "string")))
  | {folders: $f, lenses: [$l[] | {code, name, disabled: (.instruction == "")}]}'
```

Require a successful lookup with both lists present. Empty lists are valid. On failure or missing output, retry with an equivalent local filter or report the lookup unavailable and stop that operation. Never fall back to files on failure.

For browsing, include `when` and `applies_to` in the projection. For a selected, enabled inline lens, pass its code as data in `$code` and rerun with `jq -e --arg code "$code" '.["workflow.lenses"][] | select(.code == $code and .instruction != "")'`.

## Save or revise

Distill the repeatable questions, criteria, evidence, order and exceptions from the user's example and corrections. Refer to maintained standards. Leave out case facts, personal answers and prior verdicts. Keep a preferred artifact preset by name only. Save a separate preset only when asked.

Default to personal. Use the team folder on request. Without setup, agree on a location. State the scope, check for name collisions and verify the destination before writing. Avoid symlinks, including linked ignore files.

In Git, check the target with `git check-ignore` before saving.

- For personal files, create a missing `.gitignore` with `*` only in a dedicated personal library. Preserve existing rules. Verify the file is ignored or stop. Never switch to team storage.
- For ignored team files, warn that Git won’t share them and offer a tracked folder. Never force-add files.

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

Read only the selected files in full. Resolve relative references beside each file. Honor the requested sequence and any inline `after` dependency between selected checks.

Only for structure or prose, resolve `--key workflow.reader_type --key workflow.style_guide`. Read `file:` paths and globs from the project root. If unavailable, name the missing guide, use the default in `customize.toml` and mark any required check against that guide unverified.

Apply the lens to the review. It grants no new permissions. Say which checks ran and which lacked evidence. A lens’s `preset` is a preference for a requested report. The current request wins. Clarify competing preferences only if a report is wanted.
