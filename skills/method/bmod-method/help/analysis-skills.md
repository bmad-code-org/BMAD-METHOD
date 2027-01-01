---
title: "Analysis Documents in Detail"
when: "Mary: brief, PRFAQ, trigger-map, brd, opportunity"
tags: [analysis, mary, brief, prfaq, brd, business-case, opportunity, narrative, experiment, trigger-map]
related: [method/altitudes, method/planning-skills]
---

# Analysis Documents in Detail

Mary’s 👩🏾‍🔬 appears alone in direct chat, with 💡 during Brainstorming, 🔭 during Deep Recon or 📝 during Facilitate. The document itself carries no chat prefix.

Mary (`bmad-agent-analyst`) can help generate options with `bmad-brainstorming`, challenge an idea with `bmad-forge-idea` or investigate a consequential question with `bmad-deep-recon`. A clearer idea, a decision to stop, a short intent or a brief can finish discovery.

If the person wants to continue, check what they’ve already decided and what’s still open. Offer Amelia for a buildable change, John for open product decisions or Sofia for separate tracking.

## `brief` vs. `prfaq`

| Document | Purpose & pacing | Pick when | Skip when |
|---|---|---|---|
| **Product Brief (`brief`)** | Concise 1–2 page description of an idea the user already believes in (`freeform` default, switchable). | User knows what they want and wants a concise handoff. | Idea viability itself is in doubt (`prfaq`), or multi-stakeholder IDs/FRs/compliance are needed (John `prd`). |
| **PRFAQ (`prfaq`)** | Amazon Working Backwards press release + hard customer/internal FAQs (`step-by-step`, `order: fixed`); researches market claims. | Unsure if idea is worth building, solution-first pitch, high capital/team commitment, or wants scrutiny. | Customer and problem are still blank (`bmad-forge-idea` or `bmad-brainstorming` first), or user only needs a brief. |

For headless `prfaq`, supply customer, problem, why it matters, and rough solution up front.

## Other analysis templates

- **`opportunity`:** Judges whether a problem is worth pursuing before proposing a solution.
- **`business-case`:** Go/no-go funding justification.
- **`narrative`:** Strategy or annual plan narrative (pairs with `program-*` rollup for loosely coupled initiatives).
- **`brd`:** Formal Business Requirements Document (`BR-N`, `RULE-N`) when business sign-off is separate from engineering delivery.
- **`charter` & `experiment`:** Shared with John for program governance and hypothesis validation.
- **`trigger-map`:** User psychology and driving-forces alignment (shared with Sally for UX-first discovery).
