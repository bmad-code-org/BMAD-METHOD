---
title: ""
template: decision-record
version: 1.4.0
category: decisions
description: "Recording any decision: context, options, choice and consequences."
not_for: "Asking someone to approve the choice (`proposal`)."
agents: [bmad-agent-architect]
mode: fast
facilitation_order: [context, decision-drivers, options-considered, decision, consequences, confirmation, links, status]
guidance: guidance-method.md
rubric: rubric-planning.md
lint: uv run "{project-root}/_bmad/method/scripts/spec_lint.py" --fail-on-findings "{doc}"
status: draft
created: ""
updated: ""
---

<!-- purpose: Record one decision so a later reader knows what was chosen, what else was on the table, why this won, and what it costs. -->

<!-- stance: Keep it short; most records fit on a page whatever the stakes. Press on the options and the drivers. -->

<!-- opening: The decision in one line, and whether it is already made or still open, which decides whether the record argues the options or documents the choice. -->

<!-- inputs: The choice, who decides, by when, and the forces at play. Only the user knows which drivers weighed most, what was ruled out in conversation, and who was consulted. -->

<!-- writing:
  - One page.
  - Follow `guidance-method.md` ASD-STE100 rules (active voice, explicit subject, exact Shared Nouns, <= 25 words per sentence).
  - Cite governing `REQ`, `CAP`, `INV`, and `OKR` IDs verbatim without renumbering.
  - Context states facts and forces without arguing for the outcome.
  - Decision opens with one active-voice sentence: "We will ..." or "<Subject> will ...".
  - A changed decision gets a new record that supersedes this one; this one is not rewritten beyond its status.
-->

<!-- done when: A reader who was not there can say what was chosen, what the alternatives were, why this one won, and what the team accepted in exchange. -->

# {title}

## Status
<!-- The user must pick exactly one of: proposed, accepted, rejected, deprecated, superseded. Superseded names the record that replaces this one. Then who decided and when. -->

## Context
<!-- The situation, governing `REQ` / `CAP` / `INV` / `OKR` IDs, and forces that make a decision necessary now. Keep the chosen option out of it; when the user argues for it here, note it for the Decision and ask what forces would hold under any choice. Done when a reader sees why a decision was needed without guessing the outcome. -->

## Decision drivers
<!-- optional. The criteria that separated the options, most important first. -->

## Options considered
<!-- Each real option, including doing nothing, with its main pros and cons against the drivers. Advocate fairly for every option before the user rules it out, asking what else was considered when only one is named. Use a table when three or more options or drivers interact. -->

## Decision
<!-- One active-voice sentence ("We will ..." or "<Subject> will ..."), the chosen option, and why it won against governing `REQ` / `CAP` / `INV` / `OKR` constraints. -->

## Consequences
<!-- What becomes easier, what becomes harder, what it costs, and the follow-up work it creates. You are the person who inherits this decision in a year: ask what they will wish had been written down. If only upsides come back, ask what the team gives up. Done when the costs are as specific as the benefits. -->

## Confirmation
<!-- include when: the decision can be checked later. The review, test, metric or date that shows whether it held. -->

## Links
<!-- optional. Related or superseded records and the sources the context relies on. -->
