# Method planning guidance

For Method plans, requirements, and cases for a decision. These rules add to the engine's; the template's own comments win over them.

## Opening

When planning together, use the template’s opening to hear the participant’s account first. After reading the sources, invite rough notes and decisions in any order, even in step-by-step mode. End that turn there. Save proposed targets, options and section questions for after their reply.

Skip this invitation if they’ve already given their account, want a direct answer or the template calls for a narrower start.

When the document plans work the ticket tree will hold, a container is active or a ticket is in play, and neither the caller, the template, nor the ticket already fixes the altitude, the opening asks first which level of the tree the document is for: the program, the initiative, or an epic. Templates whose altitude is fixed (`prd-program`, `prd`, `prd-epic`, `charter`, `arch-enterprise`, `arch-spine`, `arch-epic`, `ux-system`, `ux-epic`, `ux-quick`, `brand-identity`, `design-direction`, `website-design`, `ux-audit`) already disambiguate the level, so skip that question when one of them is selected.

## Inheriting from a parent

Read parent documents, sources and companions first. Ask only what this level adds or narrows. Cite upstream items by a short handle in the document language and their literal ID, such as `tenant isolation (INV-1)`. Link to the verified heading with a relative Markdown link.

Keep each upstream ID tied to its original item. Number new items above the highest existing number for that prefix.

## Stakes

Read the stakes as one of: hobby or personal use, internal, pitch or investor, publication, public launch, regulated or contracted.

- At hobby or exploratory stakes, keep process and prose light (one line can fill a section, skip reconciliation unless asked, and run no reviewers or `skill:` doc standards) — never mistake low stakes for low product ambition; lean into bold ideas rather than prematurely trimming them down to a bare-bones MVP.
- Below regulated or contracted stakes, default and tag. At them, ask instead, and invent no regulation, citation, or threshold. An obligation the user did not name, from you or a reviewer, is an open question; headless, so is anything you would have asked.
- Only at launch, regulated, or contracted stakes may a review fix make the document longer.

## Ids and requirements

Keep IDs and script headings such as `## Requirements`, `## Capabilities Matrix`, `## Invariants` and `## OKRs` literal. Write handles and EARS clauses in the document language. Use natural equivalents for the conditions and the single obligation expressed by `shall`.

Give stable ids to anything others will cite, each a short uppercase prefix, a hyphen, and a number paired with a 2–5 word bold handle (for example, `- **INV-1 — Tenant isolation:** ...` or a short name column in a table) so downstream documents and conversation echo one consistent name. Keep bare ids for frontmatter and compact matrix cells, omit ids in live chat when the user does not need the code, and link reachable files, verified headings, and URLs.

Where the document carries requirements or scope, make each requirement testable and each edge explicit; coaching a requirements document stops when the remaining questions reach edge cases and trade-offs. Names, owners, and dates in the body come from the user, never the environment.

## EARS and ASD-STE100

Apply EARS and pragmatic ASD-STE100 to requirements and invariant specifications (`prd-program`, `prd`, `prd-epic`, `srs`, and UX functional specs). Apply pragmatic ASD-STE100 clarity rules (without forcing `shall`) to non-requirement technical records (`brd`, architecture specs, and decision records). Persuasive or narrative documents (`prfaq`, `pitch`, `narrative`, `brief`, `brand-identity`) keep a natural human voice.

**EARS patterns** — write every normative requirement and binary invariant in one of six patterns:
- Ubiquitous: `The <system> shall <response>.`
- Event-driven: `WHEN <trigger>, the <system> shall <response>.`
- State-driven (steady operating mode): `WHILE <precondition>, the <system> shall <response>.`
- Unwanted behavior (errors, faults, timeouts, conflicts, limit warnings): `IF <condition>, THEN the <system> shall <response>.`
- Optional feature: `WHERE <feature is included>, the <system> shall <response>.`
- Complex: combine `WHILE` / `WHERE` / `WHEN` / `IF ... THEN` before `the <system> shall <response>.`

**Pragmatic ASD-STE100** — keep technical clauses unambiguous for humans and coding agents:
- One word, one meaning: use exact Shared Nouns and Technical Names verbatim without synonym rotation.
- Active voice with explicit subject: name the acting actor or service (never a data field or event name); avoid actorless passive `shall be` statements.
- One requirement or instruction per sentence; never chain multiple `shall` clauses or bundle distinct responses with `and`.
- Direct verbs over nominalizations (`validate the token`, not `perform validation of the token`).
- Concrete measurable bounds: ban vague qualifiers (`fast`, `seamlessly`, `robust`, `appropriately`, `gracefully`, `user-friendly`, `intuitive`, `etc.`).
- Explicit noun references: avoid ambiguous `it`, `this`, `that`, or `the above` when multiple nouns are in scope.

## The level below

Push detail that belongs at a lower altitude down to the level below or split it out rather than padding this document. A review finding that would grow the agreed scope, or add detail the level below should decide, goes to that level or the open questions unless the user asks for it by name. Defer each open item with an owner and a revisit condition.
