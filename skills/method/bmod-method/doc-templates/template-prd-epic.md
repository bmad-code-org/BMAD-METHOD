---
title: ""
template: prd-epic
label: "Epic PRD"
version: 1.2.0
description: "One capability's requirements, with or without a parent PRD: journeys, EARS requirements, rules, measures."
not_for: "Work with several capabilities, which needs its outcomes and epic map first (`prd`); a hobby project, or an idea to try before committing (`prototype-plan`); a single story, which is a story ticket from Sofia (`bmad-agent-po`); a regulated or contracted baseline (`srs`)."
agents: [bmad-agent-pm]
facilitation_order: [context, invariants, journeys-and-flows, rules-edge-cases-and-failure-modes, requirements, instrumentation, seams, product-specifics, changes-to-the-parent, chunky-story-slice-map, open-questions]
guidance: guidance-method.md
rubric: rubric-planning.md
lint: uv run "{project-root}/_bmad/method/scripts/spec_lint.py" --fail-on-findings "{doc}"
status: draft
created: ""
updated: ""
---

<!-- purpose: Everything needed to build one capability and prove it worked, detailed enough that stories can be cut from it with nothing dropped. -->

<!-- stance: Go deep, inside this epic only. With a parent PRD, inherit: cite its OKRs, invariants and nouns by short handle and id (linking to the parent file/section) rather than restating their full text, and ask only for what this epic adds. With none, the Context section carries a short version of what a parent would have settled. Requirements are distilled, not listed cold: draw out the journeys, rules and failure cases first, then number what they imply and check the list with the user for gaps and creep. A detail that belongs to another epic is not worked here: name the epic and write it under Open questions for it. -->

<!-- opening: Read before asking anything: the parent PRD when there is one, with what it saved for this epic, any architecture document, and the code built so far. Open with a playback of what is already known about this epic, five bullets at most, so the user starts from there. With a parent, ask only which of its OKRs this epic moves and to which band now, and what is out for this epic. The brain dump is how the capability should work from the first step to the last; with no parent it also covers why this exists and who it is for. -->

<!-- inputs: The parent PRD and its entry for this epic; the architecture document or the live code; tracker comments on the epic. Only the user knows the band to aim for and what this slice leaves out. -->

<!-- writing: IDs carry the epic prefix when a parent names one (`E02-REQ-01`, `E02-UJ-1`, `E02-OQ-1`; standalone `REQ-01`, `UJ-1`, `OQ-1`) so cross-file checks never collide. If requirements sprawl across multiple independent capabilities, split into separate epics rather than bloating one document. Write every requirement using `guidance-method.md` EARS patterns (one `shall`) and ASD-STE100 rules. Promote failure modes and OKR instrumentation into atomic `E0X-REQ-xx` clauses, tagging OKR measurement lines with `(OKR-N)`. Behavior, not implementation: no schema, endpoint or file, which the technical design owns. -->

<!-- done when: Every REQ passes EARS and ASD-STE100 rules and traces to a journey, rule, or OKR; failure modes builders would otherwise guess sit as `IF ... THEN` REQ clauses; every target OKR band has a tagged `(OKR-N)` measurement REQ; Chunky story slice map covers 100% of REQs, `(OKR-N)` measurements, and binding `INV-N`s; on interactive runs, agreed Changes to the parent are applied inline with user confirmation and re-linted (headless runs leave deltas here); nothing restates the parent; and the user remembers making every decision in it. -->

# {title}

## Table of Contents

## Context
<!-- Half a page at most. With a parent: a relative markdown link to it, this epic's objective in one sentence, owned `CAP-N` IDs, `OKR-N` IDs it moves with target band (such as `activation rate (OKR-2 -> Good)`), binding `INV-N` invariants cited verbatim by short handle and ID, and what is out for this epic. Nothing of the parent is restated in full. With no parent: the problem and who has it, what is out, one to three key results (Passable, Good, Excellent bands plus how production measures each), and the nouns and systems this epic touches; place binary invariants under `## Invariants`. -->

## Invariants
<!-- include when: no parent PRD exists, or this epic adds binding local invariants. Binary rules in EARS Ubiquitous (`- **INV-N — <short handle>:** <Subject> shall <rule>.`) or Unwanted (`- **INV-N — <short handle>:** IF <unwanted condition>, THEN <Subject> shall <response>.`) syntax. -->

## Journeys and flows
<!-- Journeys (`E0X-UJ-N` with a parent, `UJ-N` standalone), each titled with what the person gets: a named protagonist, where they start, three to five beats saying what they do and what the product shows, the value moment with real values, and the resolution. Add alternate flows and role/permission differences. Cite each realized `E0X-REQ-xx` (or `REQ-NN`) at the end of its journey beat. diagram: flowchart when a journey branches or crosses systems. -->

## Requirements
<!-- Worked after journeys and rules settle; ask nothing cold. Numbered atomic EARS clauses with a short bold handle (`- **E02-REQ-01 — <short handle>:** <EARS clause>`, or `REQ-01` standalone) covering happy-path behavior, explicit `IF ... THEN` failure paths, and `(OKR-N)` measurement clauses (`- **E02-REQ-07 (OKR-1) — <short handle>:** <EARS clause>`). One `shall`, active voice, explicit subject, <= 25 words, exact Shared Nouns, zero vague qualifiers. Add each REQ id to the journey steps it realizes, and ask what is missing, unclear, or out of scope. -->

## Rules, edge cases and failure modes
<!-- Compact table: the case and what the product does (validation, permission edges, empty/error states, retries, concurrency, dependency outages). Promote every behavioral or failure rule builders must enforce into an `IF <condition>, THEN <System> shall <response>` clause in `## Requirements`. diagram: state, when the epic moves something through states. -->

## Instrumentation
<!-- Events, metrics, logs, or benchmarks proving each target `OKR-N` band, where each is read, and by whom. Give each OKR measurement requirement its own `E0X-REQ-xx (OKR-N)` (or `REQ-NN (OKR-N)`) clause in `## Requirements`. -->

## Seams
<!-- include when: this epic takes from or gives to another epic, another team's system or an outside service. A table: the other side, what this epic needs from it or offers it, who owns it, and what happens here when it is unavailable. The public surface with its breaking-change policy, and service objectives with their window and budget, when other software depends on this epic. diagram: sequence, for an exchange of more than two steps. -->

## Product specifics
<!-- include when: one of these holds; give each that holds its own `###` and leave the rest out. A model decides or generates what users see: what it must never do, failure modes taken from real outputs, a prototype's where one exists, eval thresholds to ship and to roll back, and the fallback on refusal, timeout, tool failure and low confidence. A consumer or branded product: tone, information architecture, platforms, monetization. Developers adopt it: onboarding, documentation, errors, samples. Embedded or hardware: memory, power, form factor, updates, environment. -->

## Changes to the parent
<!-- include when: a parent PRD exists. Ask before finalizing the slice map: did anything found here change a shared noun, an invariant, an OKR, another epic's entry, or a Contract Index row, or impact an architectural decision (`AD-n`)? "None" is the usual answer and is written as that. Otherwise list the exact changes, impacted sibling epics, Contract Index rows, and flagged `AD-n`s; on interactive runs, apply agreed parent PRD edits inline with user confirmation, bump its `updated:` date, verify the parent's TOC, placeholders, and cross-references stay clean, and note if an existing initiative ticket needs Sofia to sync it (on headless runs, leave deltas recorded here without editing the parent). -->

## Chunky story slice map
<!-- Propose right-sized, journey-shaped chunky stories for this epic, sized by end-to-end verifiability, journey cohesion, and clean review fit — never a fixed story quota. Fold validation, error handling, setup or scaffolding, and rollout work into user journeys rather than cutting standalone setup or go-live stories unless explicitly requested. For each story give a one-line outcome and the journey beats (`E0X-UJ-N` or `UJ-N`) it delivers. Follow with a **100% REQ Coverage Matrix** table mapping every `E0X-REQ-xx` (or `REQ-NN`), every `(OKR-N)` measurement requirement, and every binding `INV-N` to its owning chunky story, confirming zero uncovered items. -->

## Open questions
<!-- Open questions (`E0X-OQ-N` with a parent, `OQ-N` standalone), each with an owner, when it is needed and the REQs it blocks. A detail that belongs to another epic is listed under that epic's name, in the user's words. -->
