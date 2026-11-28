---
title: "Advanced Elicitation"
when: "Critique methods, defaults, output"
tags: [advanced-elicitation, critique, pre-mortem, red-team, revision, push-harder]
related: [bmad-party-mode/party-mode, bmad-customize/customization]
---

# Advanced Elicitation

`bmad-advanced-elicitation` pushes a draft, choice, section, or document off its first agreeable answer using independent critique methods and returns one numbered revision (changing nothing until accepted).

## Invocation & behavior

- **Must be named explicitly** (`"advanced elicitation..."`); generic phrases like `"push harder"` do not trigger it.
- **Scope:** Bare `"advanced elicitation"` critiques the immediate prior exchange; name a target (`"on section 4"`, `"on docs/prd.md"`) for larger scope, or name methods (`"with pre-mortem and red team"`) to run specific ones.
- **Unscripted default:** Runs 3 independent pushes (weakness fit, wildcard, and open/second method) via blind readers who see settled decisions so they don't reopen closed calls.
- **Output:** Headlines per push, one numbered/tagged revision, open user decisions, and report saved under `{output_folder}/{active_initiative}/elicitation-<topic>/` (or `{output_folder}/`).

## When to skip it & customization

- For one small choice with a strong model, a plain `"push harder and compare alternatives"` is faster; recommend `bmad-advanced-elicitation` for important documents/sections or when a draft sticks too closely to its first answer.
- Set `default_methods` or `additional_methods` via `bmad-customize` (`bmad-customize/customization`).
