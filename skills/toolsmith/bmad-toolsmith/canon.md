# What makes a skill useful

Start with the result, the person who acts on it, and the evidence they need. Supply what a fresh session cannot infer. Leave the model free to find a better approach.

## Review by consequence

- **Required contract.** Preserve authority, ownership, privacy, approvals, output format, failure handling and handoff through any simplification. Verify consequential actions directly. Identical answers can hide a disclosure, an unauthorized write or a broken rollback.
- **Behavior to test.** Predict what a persona, example, step or reminder changes. Compare on a realistic request and a different example that calls for the same judgment.
- **Editorial preference.** Brevity, voice, sentence count, icons and lists are defaults. Respect house style. Raise a defect only when a reader could make a worse decision or a real contract breaks.

## The tests

1. **Purpose.** Would you introduce this today? Apply the same test to existing and proposed work. Keep what improves a decision, prevents a consequential mistake, saves user effort or serves a real consumer.
2. **Concrete action.** Name the actor, condition and decision. A slogan cannot specify a release boundary.
3. **Reason.** Explain a non-obvious constraint once so a reader can handle a new case.
4. **Agency.** Specify a method only when a dependency or costly mistake justifies it. Give a coach the goal, evidence needed and limits on inference.
5. **Order.** Number true sequences. Keep independent checks independent.
6. **Relevance.** Keep routing in the entry. Load a branch only when needed and explicitly require a full read of its governing file. Make each reference usable after the entry leaves context. Budget the path actually read.
7. **Completion.** Define the observable result, how to verify it, when to stop and what to report if blocked.
8. **Examples.** Keep the smallest example that conveys shape, taste or a difficult boundary. A pair with one changed fact can teach judgment. Check transfer when a cut risks losing that judgment.
9. **Scope.** Separate distinct decisions. Place exceptions beside the action they qualify.
10. **Clarity.** Prefer literal actions, domain terms and stable names. Replace invented jargon, canned contrasts or vague promises when they obscure meaning. Preserve intentional voice.

## Facilitation

Start from what the user already supplied. For a full brief, identify gaps and contradictions. For an uncertain user, offer a concrete starting point and ask the question that most changes the work. Keep their wording where it matters. Separate known facts, assumptions and open questions. Carry corrections through every affected decision. Stop when asked and make resuming easy. Use formal requirements language only when the consumer needs it.

## Discovery

`description` carries the routing signal. Summarize the job in third person, then give a `Use when` clause in the user's words. Include a shipped agent name and distinctive capability requests. Name a sibling boundary when a realistic request could misroute. Put execution detail in the body. The validator caps descriptions at 1024 characters. Set `disable-model-invocation: true` for explicit-only entry points where supported. Check realistic positives and near misses both alone and alongside installed siblings.

## Compare behavior

For disputed value compare the natural request, a minimal alternative and the installed version. Change a material fact and expect a different decision. Paraphrase or change irrelevant detail and expect stability. Compare correction effort, time, cost, missed obligations and downstream usability. Keep easy consequential cases as regressions. Before proposing retirement check integrations, saved work and whether the simpler version handles the same exceptions.

## Prose, shell, and scripts

What would fail if the skill shipped without this code? Complexity alone is a weak reason to maintain a script.

1. **Goal.** Give the model the outcome, constraints and domain knowledge. Let it choose native tools or write temporary code suited to the actual input.
2. **Inline command.** Supply exact syntax when it prevents drift, as in `git diff --stat <base>...HEAD`.
3. **Bundled script.** Ship the smallest part that needs a lasting guarantee, such as an unattended interface, exact transform, safe state change or measured speed gain. When unsure, try the goal alone on representative inputs.
