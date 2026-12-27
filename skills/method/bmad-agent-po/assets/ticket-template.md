---
tracker_id: ""   # with remote (url): set at publish on a tracker, on a story by `tickets.py mirror`; cut on the repo store
id: [story: its tickets.toml entry id, or the folder's `next_id` if none; cut on a container]
type: [program | initiative | epic | story]
title: "[Container: its outcome. Story: what works when done]"
parent: [the parent container's folder name; none for a top-level program, initiative, standalone epic, or backlog/ story]
covers: [child initiative, epic, or story: parent ids it owns or serves; cut on a top-level container. Constraints go in References, not here]
sources: []   # inputs to re-read on update, excluding the memlog
companions: []   # material needed to build or verify, as project-relative paths or external locations
after: []   # container: siblings it waits on; order is in tickets.toml. Story: prerequisites only: sibling id, "<epic id>.<entry id>", or epic-<slug>
assignee: ""   # story: only a tracker's, via `tickets.py mirror`; cut on a container
# container: add status: in-progress | done | dropped when its first ticket starts
# a story's status, assignee, blocked_at, blocked_reason live in the plan beside this file, not here; tracker_status from tracker sync
refined: false   # story: true once the user approves its criteria; on a pulled story only if its entry has `refine = true`. Epic: false while unrefined (thin from slicing or standalone intake), until refined; else cut. Cut on a program or initiative
hitl: false   # true when a person does part of the work; story only, cut on a container
risk: [low|medium|high; container: a best guess until sliced, then its children's highest]
---

<!-- Default PO templates are split into `initiative-template.md`, `epic-template.md`, and `story-template.md`; this combined file remains for legacy compatibility and custom `ticket_template` overrides. -->
<!-- Container contract: `program`, `initiative`, and `epic` files hold only the reconciled contract — Outcome, concise `R<n>`, `C<n>`, `Done when`, Boundaries, typed `References`, and `Notes`. Full PRD prose, journeys, seed lots, ADs, and UX mockups stay backlinked in `companions:` or `sources:`, never copied in. -->
<!-- Unrefined epic (`refined: false`): Description, Outcome, Boundaries, known `Done when`, parent References; Requirements and Constraints land on refine. Pulled story: Description, `Verify:`, References, local Notes. Refined Story (immediate or parallel work, later work on request or at pickup): verification contract adding boundaries and numbered Given/When/Then functional + measurement ACs pointing to the epic ticket when one exists. Done/dropped tickets stay as written. -->

# [Title]

## Description

[Container: a short paragraph — what is true when done and why, pointing at inputs or parent. Story: what changes and where in the product, by the pyramid principle: lead with the main point, then group the supporting points under it, each group labelled, for a reader who has not read the epic and knows nothing about the project yet. Try to keep it under 300 tokens, for the reader's attention and the context window.]

## Outcome

[Container: one sentence: who benefits and what changes for them, plus the source's success measure when stated. Never points at another section of this ticket or its parent. Story: cut.]

## Requirements

[Container (`spec.md` writes from `.memlog.md`; slicing never edits it):
- Program: one `R<n> (<source ids>): <outcome>` per child initiative (`INIT-01`.. from `prd-program`, or workstreams from `charter`/`brd`).
- Initiative: one `R<n> (<source ids>): <outcome>` per epic or capability (`E01`.. from `prd`, or distilled from brief/`brd`/UX/notes).
- Epic: crisp capability `R<n>` lines grouping cohesive `E0X-FR-xx` ids explicitly in parentheses (`prd-epic`) or `parent R<m>` / source section (non-PRD), plus a dedicated `R<n>` line per instrumentation/measurement requirement.
Story (pulled unrefined): `Verify: how it will be checked`.
Refined Story (selected now or at pickup, bugs, or standalone): numbered Given/When/Then verification criteria citing epic `R<m>` and, when `prd-epic` exists, `E0X-FR-xx` (for epic stories; none for standalone `backlog/` leaves) — covering behavior, failure paths, and production measurement checks when required:]

1. **[Behavior or measurement name]** (R<m> / E0X-FR-xx)
   **Given** [state before]
   **When** [the one action or measurement trigger]
   **Then** [what is observable]
   **And** [another observation, if any]

## Constraints

[SPEC writes this. Program/Initiative: each design-bending invariant (`INV-N`, `RULE-N`) by short handle and source id, or by source section. Epic: the parent constraints and local rules that bind it. Story: only constraints beyond its epic's; behavior that must not change goes under Boundaries.]

## Done when

[Container: three to six verifiable end checks at this altitude from the source's OKRs, measures, and limits — program: wave OKR bands and rollout gates; initiative: OKR bands and production measurement; epic: target OKR band, instrumentation, and integrated capability deliverables at its Requirements' altitude. Story: cut.]

## Boundaries

[Container: scope edges and explicit non-goals. Program: cross-domain limits and what each initiative excludes. Initiative: non-goals, one line per touched unit with no epic, and a one-sentence tracer path across epics. Epic: what belongs to siblings and local non-goals. Refined Story: adjacent behavior an implementation could break, not files; else cut.]

- Touch point: [unit] — [what is used there]; owner: epic-[slug]
- Must not change: [behavior]

## References

[One `type — location, section` line per adopted source or companion. Use project-relative paths or external locations. Type by content, e.g. `prd`, `design`, `architecture`, `glossary`, `parent`.]

[Programs and initiatives point to the relevant sections. Epics cite parent requirements and adopted design and architecture sections. UI stories cite their epic, design system, experience section, promoted mockups or wireframes and applicable contracts or decisions.]

- parent — [path or url, section Requirements]
- [companion — location, relevant section]
- [design — _bmad-output/initiative-checkout/ux-system-checkout/DESIGN.md]
- [design — _bmad-output/initiative-checkout/tickets/epic-cart/ux-epic-cart/EXPERIENCE.md#cart-flow]
- [design — _bmad-output/initiative-checkout/tickets/epic-cart/ux-epic-cart/mockups/cart.html]
- [architecture — _bmad-output/initiative-checkout/tickets/epic-cart/arch-epic-cart/contract.yaml]

## Notes

[Only what is unsettled here and not in the repo or source, one marked line each; cut if empty. SPEC writes `Assumption:` and `Open question:` from the memlog; slicing and refining write the rest.]

- Assumption: [an unconfirmed choice; once confirmed, a dated Decision]
- Open question: [container: what the source leaves open, and who waits; story: only its own, answered in its work]
- Unknown: [the gap and the entries waiting on it; gates an entry only once copied to its `unknown` key]
- Parked: [an unplaced requirement id, why, with the user's knowledge]
- Decision: [the user's choice, dated; a declined suggestion too]
- Source conflict: [id or section — source vs code or another source]
- Waits on [container] because: [reason, one per after entry]
- Dropped: [why, before status goes to dropped]
