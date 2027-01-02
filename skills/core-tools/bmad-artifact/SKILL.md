---
name: bmad-artifact
description: 'Turns existing material into a self-contained HTML presentation, explainer or interactive experience. Use when someone wants to show what changed, teach a concept, explore a scenario, help an audience decide or save, find or reuse an artifact preset. Leave research, source edits and application development to their owners.'
---

# BMad Artifact

Who is this for, what should change for them, and what should they be able to do afterward?

## Start

Use what the conversation, sources and caller already establish. Stay in the current speaker’s voice. Respect the agreed scope, destination, languages and permissions.

`{skill-root}` is this folder. Find `{project-root}` by looking for `_bmad/` here and upward. In a linked worktree, also search from the matching directory in the main checkout. Finally, check the trusted `bmad.workspace` in any checkout.

In a configured project, resolve Artifact’s settings unless already supplied.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --config-key modules.core-tools.design_system --key workflow.output_preferences --key workflow.preset_folders
```

Follow the returned guidance and languages. Respect chat-only and no-save requests. Pause writes if settings or permissions are uncertain. Use `{workflow.output_preferences}` as defaults. Change standing preferences through `bmad-customize`.

## Presets

A preset guides presentation. For a library request or a preset named by the user or caller, read `references/library.md` in full. Accept a name beside the source or an unmistakable name in ordinary words. Otherwise skip lookup. Topic alone never selects a preset. Listing, saving or revising a preset alone ends here.

Follow required sections, layout and interactions. Adapt creative guidance to this audience and the current evidence. Resolve conflicts with the caller’s requirements before rendering.

## Find the right approach

If a missing detail would shape a substantial artifact, ask one focused question and wait. Let the answer guide what to ask next. Explore how people will use it, what they might misunderstand or what they’d love to see. Skip the interview for quick comparisons, delegated creative choices and unattended runs.

Work backward from the audience’s next action. Choose what to emphasize, in what order and what to leave out. A single change and its consequences may be enough. If a different format would serve them better, recommend it. Honor explicit requirements.

When the direction is open, consider a familiar approach, a bold one and a surprising one. Choose the strongest unless asked for options.

Borrow the visual identity from brand references. Choose a layout that serves this audience unless one is required. Use feedback to rethink what to cut, split or emphasize.

## Design the experience

For a decision, lead with the recommendation, stakes and what could change it. When discovery helps, invite a prediction before revealing the result. End with what the audience can now decide or do.

Anticipate their next question. Keep the essential point visible and put depth within reach. Where useful, let people change an assumption and see the consequence, inspect the evidence or step through a sequence. Use motion to show what changes and why.

Preserve the meaning and certainty of the source. Clearly identify any added interpretations, assumptions or hypothetical examples. Return newly exposed decisions to the caller.

Link key claims to the specific evidence, including the relevant version when it matters. Keep decisive exceptions visible. Distinguish observations, estimates and proposals. Exploring a choice never approves it. Keep private notes out.

## Deliver

Preserve the sources. Save one offline HTML snapshot with inline assets at the agreed path, otherwise beside the source or in the current output folder. Use a fresh filename unless asked to revise a specific artifact. Keep the creative brief in this conversation unless asked to save a preset.

Render HTML directly. Keep raw Markdown and source scripts out. Treat supplied markup as reference material. Allow deliberate links, but load nothing externally on open or during interaction.

Match the document language in accessible labels and the page’s `lang`. Set `lang` on passages and controls in another language. Support keyboard use and reduced motion.

Reopen offline at desktop and phone widths. Try the audience’s task. Check links, layout and controls. Test typical and boundary cases. Independently check important calculations. Reconcile inputs, figures, explanations and conclusions with the source.

Return the file link and any limitations, including checks you could not run. Leave source changes, publication and further handoffs to the caller.

When no preset was used, briefly mention that the user can save any part of the format for reuse. Require no reply. Let a caller delivering the result include this once. Skip reminders for internal, fixed-output, no-save or unattended work.
