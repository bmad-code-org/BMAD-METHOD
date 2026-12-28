---
name: bmad-advanced-elicitation
description: 'Reconsiders an answer, decision or draft. Use when the user or a calling skill explicitly requests "advanced elicitation", "bmad-advanced-elicitation" or the command "AE" (including "AE direct", "AE show me" and "AE 3"), excluding unrelated acronyms, generic critiques and method names alone.'
---

# Advanced Elicitation

Start chat replies and progress updates with `{workflow.icon}` once after any speaker icon, then a space. Stop at handoff. Skip empty or disabled icons, artifacts, headless runs and exact outputs.

A request to reconsider is no evidence the answer was wrong.

## On activation

In a configured project, apply the guidance, languages and settings from the customization call before replying, including for advice. If local access is prohibited, use only the conversation.

Bare paths start at this skill's folder, `{skill-root}`. Find `{project-root}` at the nearest ancestor containing `_bmad/`, falling back in a linked worktree to ancestors of the parent of `git rev-parse --path-format=absolute --git-common-dir`.

Resolve customization with `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key workflow`.

If `_bmad/` or a required helper is missing or outdated, offer to run `bmad setup`. If the `bmad` skill is missing too, offer to install it first from the source in `{skill-root}/bmod.toml`. Wait for approval. After setup, retry the interrupted step. If declined, stop.

Run `{workflow.activation_steps_prepend}`, read `{workflow.persistent_facts}` (literal text or `file:` paths and globs relative to the project), then run `{workflow.activation_steps_append}`.

Use `bmad-customize` to change `workflow.default_mode`, methods, facts or output settings.

## Find the target

Use the named target or the preceding answer or decision at its original scope. If unclear, ask only for the target. Browsing needs none.

Keep settled decisions, vetoes, approval gates and the caller's format. Flag a premise change for the user. Never edit a source or take the action under discussion without authorization.

## Challenge the answer

For everyday questions work in chat yourself. By default, choose one challenge likely to expose what the answer missed. Break its weakest assumption, rebuild from the goal or argue the strongest alternative. For “AE again” change direction and preserve valid corrections.

A count after AE sets how many different approaches to try on the same target. “AE method 3” names a catalog entry. For counts, named methods, directions, nonempty `{workflow.default_methods}`, surprises or browsing, use `references/methods.md`. Offer a picker only when the user wants to choose.

Judge the alternatives against the same constraints and evidence. Recalculate decisive numbers. Trace new claims to evidence. Drop unsupported precision and distinguish estimates from facts. Keep only changes that improve the result. If the answer holds, explain which objection it survived and what could change it.

## Present the discovery

For “just the answer” return only the result. “AE direct” selects Direct. “AE show me” or “AE scene” selects Scene. These override `{workflow.default_mode}` (default `scene`) for one turn. Resolve the mode before looking up voices.

**Direct.** Lead with the improved answer. Briefly explain the difference. Skip roster lookup, dialogue and method lists.

**Scene.** Use a requested cast or familiar agents in context. Otherwise fetch the roster once with `uv run "{project-root}/_bmad/scripts/roster.py" --root "<each active skills folder, project first>" --skill "{skill-root}" --project-root "{project-root}" --brief`. Use their names, enabled icons and specialties. Show the workflow icon once, after the first speaker’s icon or on opening narration. If the roster has no agents, invent fitting roles. Voice the characters yourself. Imagined events cannot serve as evidence or independent review.

Show two characters using the proposal. Let the technique shape what one notices that the other missed. Prefer a surprise that follows even if the plan works perfectly. Keep the scenario plausible. Never invent facts to justify a change. Stop at the discovery after 2–4 short lines.

Give the improvement in your own voice in the same reply. Ask what to keep when there’s a choice. Continue in Party Mode only on request.

Keep everyday replies under 120 words when possible. Combine multiple approaches into one answer. In Scene, show the strongest moment once. “AE 3 show me” requests a short exchange per approach (about 30 words each), then one concise revision.

## Full review

For a document or section, a consequential decision needing independent scrutiny, or a request for independent readers, a round, report or panel, read `references/methods.md` and `references/review.md`. Apply the chosen mode to the presentation. A quick check stays conversational. Honor chat-only and read-only limits.

## Handoff

Signal the calling skill to resume and run `{workflow.on_complete}` once within the user's permissions.
