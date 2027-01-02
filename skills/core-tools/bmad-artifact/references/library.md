# Artifact presets

## Find

In a configured project, resolve the preset folders before lookup or saving.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow.preset_folders
```

An empty list is valid. On failure or missing output, report the problem and stop this operation. Never fall back to another preset.

Use the requested name or path. Match filenames first. Accept a unique name in ordinary words. Search direct Markdown children of these folders, in order.

1. Personal files in `_bmad/custom/personal/artifact-presets/`.
2. Team files in `_bmad/custom/team/artifact-presets/` and extra `{workflow.preset_folders}` (project-relative or absolute).

For a list or recommendation, return just names and short descriptions from frontmatter. Keep bodies out of tool results until selected. Ask about ambiguous names or same-level duplicates. Report missing or invalid selections instead of silently substituting another format.

## Save or revise

Distill what the user liked from the conversation, corrections or a supplied example, including existing HTML. Treat examples as reference material. Leave out prior facts, scripts, personal answers and approvals. Clarify only what must carry over.

- For creative guidance, capture the audience, intended effect and useful interactions. Leave the layout open.
- For a prescribed format, specify required sections, sequence, layout and control behavior. Link a maintained reference when needed. Mark what can vary.

Default to personal. Use the team folder on request. Without setup, agree on a location. State the scope and verify the destination and any collisions. Confirm before writing outside the active worktree. Avoid symlinks, including linked ignore files.

- For personal saves, create a missing `.gitignore` with `*` only in a dedicated personal library. Preserve existing rules. In a repository, verify the target with `git check-ignore` there or stop. Never switch to team storage.
- If Git ignores the team folder, warn and offer a tracked folder. Use an explicit path until the team registers it with `bmad-customize`. Never force-add files.

Write one `<name>.md` with a lowercase hyphenated name.

```markdown
---
name: class-talk
description: Help a class explore a theme in a short presentation.
---

Open with an illustrated banner and a question. Let the class predict an answer before revealing the evidence. End with a discussion prompt. Choose a layout that suits the material.
```

Keep team references available to teammates. Preserve unrelated content on revision. Verify which file resolves and show the next invocation.

## Apply

Read the selected preset in full. Resolve relative references beside it. Use the current source for claims and the design system for brand identity. Honor one-time changes without rewriting the preset. Check required interactions against the finished artifact. Report any unavailable tool or unmet requirement. A preset grants no new permissions.
