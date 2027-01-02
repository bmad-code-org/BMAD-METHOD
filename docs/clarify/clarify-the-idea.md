---
title: Clarify the Idea
description: "The Clarify activity: turn raw input, a vague idea, or an open decision into a clear intent with Mary, Sally, bmad-distill, brainstorming, Forge Idea, Deep Recon, PRFAQs, or a prototype."
sidebar:
  order: 1
---

Use this activity when you are not yet sure what to build, or whether an idea is worth building at all. Clarify answers two questions: why build it, and is it worth the effort? Its skills and agents work independently, so pick only the ones your current gap calls for, in any order. Nothing in this stage creates engineering tickets.

| | Clarify |
| --- | --- |
| **You start with** | A recording, transcript, message thread, pile of notes, rough hunch, or an open strategic decision |
| **You produce** | A concise decision document or clear intent, or a reasoned decision not to build it |
| **It is done when** | You can state what must be true when finished, what must not change, and what stays out of scope |
| **Skip it when** | The intent is already clear and agreed, such as a sharp issue, an existing PRD, or a settled paragraph |
| **What comes next** | [Plan the Work](../plan/plan-the-work.md), or [Build a Change](../build/build-a-change.md) if the idea turns out to be a single self-contained change |

Start with [Mary, Business Analyst](../agents/mary-analyst.md) (`bmad-agent-analyst`). Talk through your rough idea with her to brainstorm options, research markets or your own codebase, pressure-test assumptions, or draft a decision document. Each underlying skill can also run on its own.

```text wrap
/bmad-agent-analyst I have an idea for check-in at meeting-room doors; help me work out whether it is worth building
```

| You have | Talk to or run | You get |
| --- | --- | --- |
| A recording, transcript, thread, or pile of notes | `bmad-distill` | A clean note where every takeaway cites its exact source |
| A broad topic and no clear direction yet | Mary, or `bmad-brainstorming` | A human-led session that draws out your own ideas, follows favorites into deeper branches, and lands when you are ready |
| One idea you want stress-tested | `bmad-forge-idea` | A clear verdict: hardened, killed, or clarified |
| The same answer keeps coming back | [Advanced Elicitation](./advanced-elicitation.md) (AE) | A short scene that reveals a consequence, or a revised answer with “AE direct” |
| A decision with real trade-offs you want argued from several angles | [`bmad-party-mode`](../customize/run-multi-agent-discussions.md) | Your agents discuss it in one conversation, so disagreements surface before you plan |
| Questions across markets, vendors, large books/datasets/reports, or your codebase | Mary, or `bmad-deep-recon` | A cited HTML report with evidence, trade-offs and open questions |
| Doubts that a concept deserves budget or engineering time | A PRFAQ from Mary, or a quick prototype | A candid verdict on the concept, or something real people can react to |
| Questions about what drives your users before locking scope | [Sally, UX Designer](../agents/sally-ux-designer.md) | A clear map of user goals, motivations, and hesitations to guide product and screen choices |
| A startup idea and the business around it | [Nadia, Founder Advisor](../founder/founder.md) | A startup diagnostic ending in one dated assignment, or a validation experiment with pass criteria set up front |
| Non-code ideation, storytelling, talks, or systems thinking | [Clio, Creative Director](../creative/creative.md) | Voice-grounded talks, writing, workshops, visual decks, and non-software creative problem solving |

## Turn Raw Input into Notes

`bmad-distill` turns transcripts, threads, voice memos, or long reports into a concise note for the next session. Before handing it off, check that the note keeps the conclusions and open questions that matter. Follow the source links to verify decisions, owners, and deadlines, then cut anything the next session won't need.

Give it multiple sources for an overview that reconciles corrections and flags material conflicts. You can also [request a separate note for each source](../tips/large-input-ingest-and-single-file-indexing.md#combine-multiple-sources).

:::note[Example: the room booker]
In the [room booker](../start/how-bmad-works.md#the-example-app), an office meeting-room app, the office manager and facilities lead held a call about rooms that get booked and left empty.

**You:**

```text wrap
/bmad-distill ~/Downloads/rooms-call.txt
```

**`bmad-distill`:** Distilled: `rooms-call.txt` — call about freeing booked rooms that sit empty — into `rooms-call.md`

**Excerpt from `rooms-call.md`**

> - **1.1** Unsettled: How long should a room sit empty before it's released? The office manager proposed 10 minutes `[00:12:40]` and facilities proposed 15 `[00:13:05]`.
> - **1.2** Release only the unused booking. Keep the rest of the recurring series `[00:27:05]`.
:::

## Generate or Pressure-Test an Idea

When you are starting from a blank page, ask Mary to brainstorm or invoke `bmad-brainstorming` with your topic and goal. It starts human-first on the first turn in Facilitator mode — naming an opening lens from the creative technique catalog and asking one open question with no setup interview or upfront menu. As you explore, it follows favorites into deeper branches, rotates to contrasting techniques every few turns when energy slows, and reminds you early on that you can steer the session anytime: ask what techniques are available (browsing categories via your tool's interactive picker or inline visual UI), tell it to rotate across specific technique groups, switch to **Creative Partner** to trade ideas, or hand the mic to the agent (**Ideate for me**) mid-session to push your seed and constraints through multiple contrasting techniques.

Everything stays lean in `ideas.md` with authorship (`user` vs. `coach`) and constraints preserved. When you wrap up, `ideas.md` finalizes with a clear **Final Summary**, **Constraints & Vetoes**, **Open Questions**, and a **line-numbered table of contents** indexing each section and technique phase so downstream skills can jump straight to what they need. You can also opt into a bespoke `brainstorm.html` keepsake tailored to both your topic and techniques — with custom visuals, animations, optional Web Audio, and generated illustrations when your environment supports them.

When you already have a specific idea and want to test whether it holds up, run `bmad-forge-idea` with a one- or two-sentence summary. It asks what you want from the session (clarify it, test its viability, or strengthen it) and whether it modifies an existing product, then probes one question at a time. Say "attack this," "defend this," or "switch roles" whenever you want a tougher angle. Every session finishes with a running record of rejected options and a clear verdict: Hardened, Killed, or Clarified. Killing a weak idea early saves weeks of wasted engineering.

## Research a Decision

Start with the decision you face. If the question is still vague, ask Mary or `bmad-deep-recon` to help frame it.

> We’re considering a hosted option for our analytics product. Help me work out what we should research before we build it. Stop at the question.

For example, you might need to know whether existing customers would switch, which compliance rules would block a purchase, or what customers pay today. The answer changes which sources are worth checking.

Deep Recon starts with your purpose and usually asks three or four questions, one at a time. It stops asking once it can recommend a direction. You can tell it to proceed early.

> Compare refund rates by customer segment across the orders CSV and billing database.

If you mention that some segments receive mostly partial refunds, Deep Recon might ask whether one order can have several refunds. It then proposes three different research questions and recommends one.

| Research question | What to check |
| --- | --- |
| Which segment has the highest refund rate? | Refunded orders as a share of all orders in each segment |
| Does the highest rate identify the biggest loss? | How the ranking changes when you compare dollars refunded with order counts |
| Could a billing change explain the gap? | Whether one system started counting several partial refunds on a single order separately |

You can choose a direction or combine parts of the proposals.

> Go ahead. Our operations lead needs to decide where to investigate first. Show whether counting partial refunds changes which segment looks worst.

Local research stays within the named sources. Public research uses live search and keeps private details out of queries. For services listed in [`workflow.external_sources`](../reference/skills-and-agents.md#bmad-deep-recon), Deep Recon shows the proposed input and known cost and asks for consent before submission. You can also stop at the question without starting research.

### Reuse the answer

Open the [saved HTML report](../reference/skills-and-agents.md#bmad-deep-recon) offline. For the refund decision, the report opens with which segment to investigate first and what could change that choice. The operations lead could toggle partial refunds, watch the totals and ranking update, then expand a figure to inspect its calculation. The report closes with what to check first in the billing records.

For a shorter handoff, accept the offer to run `bmad-distill` on the report. The cited Markdown note explains key chart findings in words. For code investigations, Deep Recon creates the note automatically.

For a quick lookup, ask your assistant directly. For an investigation, name any time or source limits up front. Your session controls reasoning effort. Persistent mode, swarm mode or `/goal` can help with long investigations where supported and may increase cost.

## Decide Whether It Is Worth Building

| | A PRFAQ from Mary | A prototype |
| --- | --- | --- |
| **How it tests the idea** | Challenges the customer pitch and checks market, cost, and feasibility claims | Puts a working sketch in front of real people |
| **Use it when** | You are about to commit meaningful budget or engineering time, or you started with a solution before validating the customer problem | You need hands-on proof of whether users want it, whether it can be built, or where the hidden effort lies |
| **Ends with** | A press release with an optional HTML view, tough customer and internal FAQs, and a narrative verdict | Clear notes on what you learned and a deliberate choice to keep the code, discard it, or drop the idea |

A **PRFAQ** (Press Release and Frequently Asked Questions, Amazon's Working Backwards method) writes the launch announcement for the finished product first and then forces hard customer and stakeholder questions before anyone writes a line of code. Ask Mary (`bmad-agent-analyst`) to run one:

```text wrap
/bmad-agent-analyst create a PRFAQ for check in or lose the room
```

Mary walks through four parts in sequence: the press release, the customer FAQ, the internal FAQ covering feasibility, viability, resourcing, and risk, and finally a narrative verdict. Her stance shifts with each part, moving from editor to skeptical customer to executive review panel. The verdict explains what holds up, what still needs work before writing a PRD, and what could sink the concept alongside what it would take to fix each gap.

A throwaway prototype does not need a formal workflow; prompt your AI coding tool directly when you just want to try something fast. When you want a structured run with a clear outcome recorded, ask [John, Product Manager](../agents/john-pm.md) (`bmad-agent-pm`), for a prototype plan (which can hand off to `bmad-agent-dev` in `auto` mode and then asks you to keep the code, throw it away, or drop the idea) or an experiment card with pass and fail thresholds agreed before running. Make the keep-or-discard choice deliberately: throwing away prototype code while handing its lessons to [Sofia](../agents/sofia-po.md) is often the cleanest path, whereas keeping the code turns it into an existing codebase that needs normal planning and tests.

### Business and Strategic Documents

When stakeholders need a specific decision document before committing to product planning, ask Mary for the shape that fits:

| Document | What it settles |
| --- | --- |
| **Product brief** | Concise summary of the product vision, target users, core problem, and initial boundaries when you already believe in the idea |
| **Opportunity assessment** | Evaluation of whether a customer problem is real and large enough to pursue before committing to any solution |
| **Business case** | Financial and operational justification weighing costs, expected return, and risks for a funding decision |
| **Strategy narrative** | Leadership-level view of strategic direction, bets, and trade-offs across a product line or organization |
| **Program charter** | Mandate, governance, shared guardrails, and ownership boundaries for a multi-initiative program |
| **Business requirements document** | Formal sign-off requirements when an outside team, partner, or regulated domain requires documented business approval |

See [Facilitation Templates](../reference/document-templates.md#mary-and-john-analysis-and-product) for the full catalog shared by Mary and John.

## Hand On a Clear Intent

Downstream planning skills read whatever you pass them, so pass your settled conclusions rather than a raw folder of notes. A clear intent states what must be true when finished, what must stay unchanged, and what is out of scope, keeping it concise enough that another person could plan from it without guessing.

Two utility skills help tighten documents before you hand them on:

- Say “AE” to see a short scene testing the last answer or “AE direct” to skip the dialogue. For a deeper review, point `bmad-advanced-elicitation` at a draft and choose which proposed revisions to accept.
- If an existing reference document or legacy specification exceeds roughly 50,000 characters, run `bmad-shard-pro` to split it cleanly or add a navigable index so later agent sessions read only the sections they need. See [Prepare Long Documents for Agents](../plan/prepare-long-documents-for-agents.md).
