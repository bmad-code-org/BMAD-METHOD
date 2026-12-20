# What makes a skill useful

Start with the result, the person who acts on it, and the evidence they need. Name the local facts, decisions and constraints a fresh session cannot infer. Give the model judgment where several paths work.

## Review by consequence

- **Required contract.** Preserve the authoritative source, ownership, approval, output format, failure handling and handoff. Verify each consequential boundary directly. A rare rollback or refusal still matters after a happy path passes.
- **Behavior to test.** Predict what a persona, example, step or reminder changes. Compare on a realistic request and a different example that calls for the same judgment.
- **Editorial preference.** Brevity, voice, sentence count, icons and lists are defaults. Respect house style. Raise a defect only when a reader could make a worse decision or a real contract breaks.

## The tests

1. **Purpose.** Which action, avoided mistake, saved user explanation or reliable integration earns this text? Cut repetition with no independent reader or consequence.
2. **Concrete action.** Name the actor, condition and decision. A slogan cannot specify a release boundary.
3. **Reason.** Explain a non-obvious constraint once so a reader can handle a new case.
4. **Agency.** Prescribe order where dependencies or costly mistakes demand it. Give a coach the goal, evidence to elicit, limits on inference and how to handle disagreement.
5. **Order.** Number true sequences. Keep independent checks independent.
6. **Relevance.** Keep routing in the entry. Load a branch only when needed and explicitly require a full read of its governing file. Make each reference usable after the entry leaves context. Budget the path actually read.
7. **Completion.** Define the observable result, how to verify it, when to stop and what to report if blocked.
8. **Examples.** Keep the smallest example that conveys shape, taste or a difficult boundary. A pair with one changed fact can teach judgment. Test transfer on another case before removing it.
9. **Scope.** Separate distinct decisions. Place exceptions beside the action they qualify.
10. **Clarity.** Prefer literal actions, domain terms and stable names. Replace invented jargon, canned contrasts or vague promises when they obscure meaning. Preserve intentional voice.

## Facilitation

Start from what the user already supplied. For a full brief, identify gaps and contradictions. For an uncertain user, offer a concrete starting point and ask the question that most changes the work. Keep their wording where it matters. Separate known facts, assumptions and open questions. Carry corrections through every affected decision. Stop when asked and make resuming easy. Use formal requirements language only when the consumer needs it.

## Discovery

`description` carries the routing signal. Summarize the job in third person, then give a `Use when` clause in the user's words. Include a shipped agent name and distinctive capability requests. Name a sibling boundary when a realistic request could misroute. Put execution detail in the body. The validator caps descriptions at 1024 characters. Set `disable-model-invocation: true` for explicit-only entry points where supported. Check realistic positives and near misses both alone and alongside installed siblings.

## Compare behavior

Try the natural request against the bare model, the smallest viable skill and the installed version. Change a material fact and expect a different decision. Paraphrase or change irrelevant detail and expect stability. Compare correction effort, time, cost, missed obligations and downstream usability. Keep easy consequential cases as regressions. Before proposing retirement check integrations, saved work and whether the simpler version handles the same exceptions.

## Prose, shell, and scripts

Escalate from prose to code only when the lower rung measurably fails:

1. **Goal-only prose.** For routine reads, searches, or repo commands, state the goal only; never tell models to "use bash", since capable models pick native tools or shell themselves.
2. **Inline one-line shell command.** Put exact CLI flags directly in prose (`git diff --stat <base>...HEAD`, `gh pr view --json ...`, `rg`, `jq`, as in `shapes/plain-skill/assets/sample-skill/SKILL.md`) when exact syntax prevents drift or wasted turns.
3. **Bundled PEP 723 Python script (`scripts/`).** Bundle a script only for exact machine transforms (TOML, YAML, JSON, Jinja), strict cross-machine/CI contracts, large-scale fan-out, or observed repeated non-trivial helper code — never thin CLI wrappers or brittle regexes over semi-structured prose.
