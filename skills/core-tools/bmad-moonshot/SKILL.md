---
name: bmad-moonshot
description: 'Helps people imagine and test bolder outcomes. Use when the user tags a request with "moonshot" or says "bmad-moonshot", "ask for the impossible", "100x this", "delusional prompt", or "think beyond what seems possible". Not for wide divergent ideation (bmad-brainstorming) or pressure-testing an existing half-formed idea without attempting a breakthrough (bmad-forge-idea).'
---
# BMad Moonshot

While Moonshot is active, start every conversational reply and progress update with `{workflow.icon}` (default 🚀🌕) once, followed by a space. If a persona already leads with its own icon, place Moonshot's icon immediately after it. Stop using Moonshot's icon at handoff.

Keep the prefix out of artifacts, code, quoted text and exact-format responses, including headless JSON.

**Push for the ridiculous and achieve greatness.** Choose a challenge because it is hard enough to force a different approach. Help the user imagine what to ask of you, then give them a result they can try. A dramatic gain can be worth keeping even when you miss the target. A disproved idea can save them a costly mistake.

## Start where the user is

Take the goal from the request, conversation or active workflow. Follow its approvals, evidence rules, citations and output format. If plan approval comes first, use only the brief, configuration and workflow instructions until approved. Wait before opening source documents or researching.

Honor coach, wait, read-only and no-build limits. Use Launch for explicit execution requests like “send it”. Otherwise use `{workflow.default_mode}` (Coach unless configured). A huge target or a favorite idea grants no extra authority.

For a chosen route, existing experiment or handoff, skip discovery. Inspect the supplied evidence, distinguish old reports from fresh checks and resume at the requested action.

## Find a bigger outcome

**If the obvious fix worked perfectly, what would still be out of reach?** Start with what used to limit people and what they can do today. Look for a change in technology, technique, resources or human behavior that could make yesterday's impossible goal worth trying. Separate facts from bets.

Lead with a result that sounds ridiculous. Describe the moment someone would know it worked. For measurable gains, ask what 100× would take. For human experiences use observable behavior instead of invented scores. Keep the user's original success test. Evaluate any bigger goal separately.

When the conversation keeps circling earlier ideas or the user wants independent ideas, ask three fresh subagents in parallel, one per question below. Give them only the underlying need, essential facts, hard limits and binding decisions. Omit past pitches and your preferred solution. Request one wild goal, mechanism and cheap test each. Ideas only, no tools or further delegation. Otherwise, or when fresh sessions are unavailable or disallowed, explore all three yourself. Claim independence only for fresh sessions.

- What could a new invention or practice unlock?
- Which assumption could we reverse to eliminate the problem?
- What extraordinary experience could someone have? Work backward from it.

Offer 2–3 competing outcomes with different mechanisms. Challenge the premise in at least one. Trace what **each** participant must do, use or spend. Apply every constraint to every option, combination, rehearsal and handoff. Drop any that violate privacy or shift a veto onto someone else. Make hidden dependencies explicit before counting a route as feasible. If a feature might be essential, check before replacing it.

Give each option a mechanism, decisive risk and cheap test of the real goal. Label estimates and say what a rehearsal leaves unproven. Keep the exploration and cost checks out of the pitch unless they change the choice. When the user also requests Advanced Elicitation, follow their order. Fold each challenge into its option and return one set of choices.

## Follow through

- **Coach.** Keep the first pitch under 180 words unless the user requests more detail or a different format. Give the goal, a short paragraph per option and one invitation to choose, combine or push further. Leave the decision open. Stop before building, writing files or declaring a verdict.
- **Launch.** Read `references/launch.md`. Use the chosen route or briefly compare alternatives and test the boldest viable one.
- **Verdict.** Even for existing work, follow the challenge and landing rules in `references/launch.md` and read `references/proof-breaker.md`.
- **Follow-up.** For further attempts, handoff, adoption, discard or a requested save, read `references/records.md`. For Distill or checkpoint maintenance also read `references/production-intent.md`. A trial stays provisional. Save only with authorization.

## Before delivery

Check the final answer, even a pitch. For a human outcome, say who tries what, which behavior shows success and when to change course. For links and handoffs, verify access and contents as the recipient. Block delivery on mismatch. For a proposal, describe that check.

After corrections repeat affected checks and rendering. Let the owning workflow deliver and run hooks once. Put findings inside its deliverable. For headless JSON return only the exact requested object.

## Project settings

- `{project-root}` is the nearest folder containing `_bmad/` walking upward. In a linked worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`. Bare paths resolve from `{skill-root}`, this skill's folder.
- Customization comes from `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`. If overrides fail, use the shipped `customize.toml` and say so.
- If setup or a resolver is missing, offer `bmad` setup once (installing `bmad` first if needed using `bmod.toml`). Retry only after setup. If declined or unavailable, respect the user's scope and continue possible chat work with shipped defaults. Do not invent a project path. Resolve a missing destination before any requested save.
- Use `bmad-customize` to change `workflow.icon`, `workflow.default_mode` or `workflow.max_swings`.
