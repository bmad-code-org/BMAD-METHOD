---
title: "Research with Deep Recon"
when: "Frame a research question or get a cited HTML report"
tags: [deep-recon, research, corpus, dataset, codebase, citations, comparisons, prompts, html]
related: [bmad-distill/distill, bmad-shard-pro/shard-pro]
---

# Research with Deep Recon

Start with what you want to do with the answer. A rough idea is enough.

> /bmad-deep-recon Research voting apps for local car shows.

Deep Recon starts with your purpose and usually asks 3–4 questions, one at a time. It stops asking once it can recommend a direction. A clear brief can shorten the conversation.

Your answers guide the follow-ups. If a show organizer mentions spotty cell service, Deep Recon might ask whether voting needs to work offline. A founder might need to find out who would pay.

## Choose a direction

Deep Recon proposes three different research questions. For a founder, the choices might look like this.

| Research question | Evidence to check |
| --- | --- |
| How much could we charge for voting? | Competitor prices and what clubs spend today |
| Is voting even the problem clubs pay to solve? | Volunteer hours and complaints about registration, ballot counting and awards |
| Could sponsors fund a free tool for clubs? | Sponsorship packages, renewal criteria and demand for audience participation data |

Deep Recon recommends a focus and waits for approval. You can combine angles, redirect the work or tell it to proceed early. You can also stop at the question or ask for a prompt to paste into another tool. External research services require your consent.

## Investigate code

Use the same process for this project, another checkout or a remote repository. Name the reader, the decision and any source limits you already know.

> /bmad-deep-recon Our on-call engineer needs to reproduce a duplicate settlement. Could a retry cause it? Trace the code, tests and history in this checkout only. Show what to try first.

A sequence diagram can show where a retry stops. For a broader architecture question, a C4 diagram can show the system in context, its containers, individual components or the code inside a component.

## Use the result

You get the answer in chat and a linked HTML report that opens offline. For a decision, the report opens with the answer, why it matters and what could change it. A founder might vary the price per show to see when the app breaks even. Source links let you check which costs come from quotes and which are estimates.

If you're learning how something works, the report might invite you to predict where a retry will stop, then step through the sequence to check. The closing takeaway connects what you learned to the reason you asked.

For code reports, Deep Recon automatically runs `bmad-distill` and saves a cited Markdown note beside the HTML. For other research, you can accept the same offer. The note explains key visuals in words so another agent can use the findings without opening the diagrams.

For quick lookups or simple CSV matching, ask your assistant directly. For longer investigations, session effort and persistent modes such as `/goal` can increase cost. Use `bmad-customize` to set source preferences or change the report destination.
