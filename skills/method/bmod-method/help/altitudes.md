---
title: "Planning Across Deliveries"
when: "Where decisions belong across teams and deliveries"
tags: [altitudes, fractal, coupling-test, program, initiative, epic, story, okr, invariants, mary, capabilities-matrix, ears]
related: [method/planning-skills, method/ticketing-and-epics, method/epic-sizing-and-inception]
---

# Where decisions belong

A spec can stand alone. Use these levels to explain a split when it helps the person. Keep a bounded delivery together even if the spec is detailed or the build takes several pull requests.

## Four altitudes

| If the work involves | Settle now | Leave for later |
|---|---|---|
| A program with several initiatives | Shared outcome and cross-initiative obligations. A narrative or charter can suffice. Use program planning for coupled choices. | Each initiative's own plan. |
| An initiative with several deliveries | Who benefits, the intended change, constraints, common terms and interfaces teams need to start. Map independently useful capabilities when helpful. | Details that only one future delivery needs. |
| One deliverable, often an epic | Behavior, relevant experience and technical choices, acceptance examples and verification. A single buildable spec can hold them together. | Separate stories unless they add value or tracking requires them. |
| A story or one change | Enough context for a builder to make and verify the change. Reuse a ready issue, design or intent. | Everything unrelated to this change. |

## The coupling test

Who else must rely on the answer? A shared refund rule belongs with all affected teams. The exact wording of one receipt can wait until that receipt is being built. When two teams start now, agree the refund example and the interface both will test. Detail those deliveries in parallel. Preserve approved IDs, links and corrections across revisions.

## Evidence

A completed acceptance check proves behavior. Product impact needs observation after release. Ask what success would look like before proposing measures. Use graded outcomes when different results would change the decision. Record unknown targets as open.

For existing specs, preserve capability IDs (`CAP-N`), binding rules (`INV-N`, `BR-N`, `RULE-N`), outcome IDs (`OKR-N`) and requirement IDs (`REQ-NN`, `E0X-REQ-xx`). For tracked splits see `method/ticketing-and-epics`. For a change affecting other teams, offer Sofia's replan to reconcile the affected work.
