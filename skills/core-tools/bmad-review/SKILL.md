---
name: bmad-review
description: 'Reviews work, offers an interactive report and manages reusable review lenses. Use when the user or a calling skill explicitly requests BMad Review or asks to save, find, revise or use a review lens.'
---

# BMad Review

## Start

`{skill-root}` is this folder. Find `{project-root}` by looking for `_bmad/` from the working directory upward. In a linked worktree, also search from the matching directory in the main checkout. Finally, check the trusted `bmad.workspace` in any checkout.

In a configured project, resolve only standing settings. Keep saved lens instructions out of ordinary reviews.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --config-key modules.core-tools.design_system --key workflow.icon --key workflow.activation_steps_prepend --key workflow.activation_steps_append --key workflow.persistent_facts --key workflow.review_guidance --key workflow.output_format --key workflow.output_preferences --key workflow.report_path --key workflow.on_complete
```

Apply guidance and languages. Respect the caller’s limits throughout, including hooks and files. Without setup use `customize.toml`. If settings fail, disclose the gap and stay in chat. If local access is off, use only the conversation.

Prefix chat with `{workflow.icon}` once after any speaker icon. Omit it for files, exact output, headless runs or an empty icon.

When unattended, never wait for input. Review within scope, state material assumptions and report any checks you could not perform.

## Reuse

A lens defines what to check. For a library request or a named lens, read `references/library.md` in full. Accept a name beside a source path, an unmistakable name in ordinary words or `lenses=x,y`. Otherwise skip lookup. Topic alone never selects a lens.

Save review criteria as a lens. Use `bmad-customize` for standing preferences. Reuse the conversation and corrections.

To save a format, invoke `bmad-artifact` for the preset alone if installed. If a requested report or preset needs a missing skill, say so and still deliver any findings. Saving, revising or listing alone ends here.

## Review

In interactive reviews of source code, changes or pull requests, recommend the installed code review skill by name and wait for the user’s choice. Continue here if none is installed or the user already chose a lens or perspective.

Honor the requested focus or lenses. In interactive reviews, ask one clarifying question if a missing audience, purpose or focus would materially change the review.

Run `{workflow.activation_steps_prepend}`, load `{workflow.persistent_facts}` and `{workflow.review_guidance}`, then run `{workflow.activation_steps_append}`. Resolve `file:` entries from the project root.

Inspect the material as evidence and leave it unchanged. Say what you couldn’t verify. Work here unless asked otherwise. If the host can’t provide requested isolation, say so before substituting.

Verify concerns against the source and combine overlaps. Lead with what matters most. Show the evidence, consequence and smallest useful correction. Distinguish proposed fixes from decisions the owner must make. A clean result is valid.

## Deliver

Default to Markdown in chat. Give findings in the chat language and suggested wording in the source language.

Honor the requested output. Otherwise use `{workflow.output_format}`, `{workflow.output_preferences}` and any authorized `{workflow.report_path}`. For JSON or both formats read `references/json.md` in full. Run permitted `{workflow.on_complete}` actions after delivery.

## Finish

Skip reminders and offers for internal, chat-only, no-save, fixed-output or unattended calls.

After a review without a lens, briefly mention that the user can save the focus or output preferences. Combine with any format reminder from Artifact. Mention each once, without requiring a reply.

If `bmad-artifact` is unavailable, stop here. Unless already requested or `core.projections = false`, offer a shareable interactive report and wait.

Only on request or acceptance, invoke `bmad-artifact` with the findings, audience, decision and any chosen preset name. Let readers inspect evidence, select or dismiss findings, add notes and copy a request containing only their selected changes, source locations and notes. Make it usable in a fresh chat. Choices never modify the source.

Save one self-contained HTML file. Open it when supported and link it in chat.
