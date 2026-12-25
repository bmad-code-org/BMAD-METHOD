# Requirements

{{ document_language_guidance }}

Keep parser headings exact, including `## Requirements`, `## Capabilities`, `## Capabilities Matrix`, `## Invariants`, `## OKRs` and `## Done when`. Use natural equivalents of EARS keywords in localized prose.

Turns any intent input (PRD, BRD, charter, brief, UX, transcript, `intent.md`, or notes) into a concise container ticket (`program-<slug>.md`, `initiative-<slug>.md`, `epic-<slug>.md`) with verbatim IDs, `Capabilities` or EARS `Requirements`, EARS `Invariants`, `OKRs`, `Assumption:`, and `Open question:` lines plus backlinked companions. Sofia stays off `bmad-facilitate` and never invents product or UX discovery decisions.

{{ workflow.spec_before }}

## Workspace

The workspace is the container the user or calling skill names, else the active container; resolve an id or title as Dispatch in `workflow.md` says.

{% if workflow.ticket_template %}
A missing container file is created first from `{{ workflow.ticket_template }}`, filling Description, Outcome, `Done when` (at this altitude), Boundaries (non-goals), and typed `References` from the input, with open questions in Notes; a later slice revises them.
{% else %}
A missing program or initiative file is created first from `{{ workflow.initiative_ticket_template }}`, and a missing epic file from `{{ workflow.epic_ticket_template }}`, filling Description, Outcome, OKRs, Invariants, `Done when` (at this altitude), Boundaries (non-goals), and typed `References` from the input, with open questions in Notes; a later slice revises them.
{% endif %}
A new top-level container (`program-<slug>/`, `initiative-<slug>/`, or standalone `epic-<slug>/`), named from the input's title, is created and set active per On activation in `workflow.md`.

When loose pre-commitment run folders directly under `{{ config.core.output_folder }}/` (such as `brief-*`, `prfaq-*`, `opportunity-*`, `forge-*`, `brainstorm-*`, or dedicated `research-*`) seeded that new container, offer to move them inside it and cite their moved paths in `sources:` so the work lives and archives together; leave shared or external files in place.

**No input.** Ask for a file path, pasted content, an explanation, or a source.

## Memory and derivation

`.memlog.md` is append-only, one line per entry; requirements and capabilities keep stable verbatim IDs (`INIT-01..`, `CAP-N`, `E01..`, `E0X-REQ-xx`, `REQ-NN`, or legacy `R<n>` on existing trees). Each run derives the derived lines (`Capabilities`, `Requirements`, `Invariants`, `Assumption:`, and `Open question:` lines; keeping `Constraints` on legacy trees) and every spec-authored companion from the memlog plus cited sources.

On a container, SPEC is the only writer of those derived lines; a change goes to the memlog, never into them by hand. A derive replaces those lines, updates `OKRs` and `Done when` from source OKRs or targets, sets `sources:` and `companions:`, adds a References line per companion, and sets `refined: true` on a settled epic.

It leaves the title, outcome, boundaries, and non-derived Notes (`Decision:`, `Parked:`, `Source conflict:`) untouched. A source id on a line must exist in `sources:`; neither list names the memlog, README files, or process records.

Writes go through `{skill-root}/scripts/memlog.py`:

- `uv run "{skill-root}/scripts/memlog.py" --project-root "{project-root}" init --workspace "<ticket folder>" --field topic="<the ticket's title>"` — once, at create.
- `uv run "{skill-root}/scripts/memlog.py" --project-root "{project-root}" append --workspace "<ticket folder>" --type <decision|constraint|requirement|assumption|question|direction|note|event> --text "<one-line gist, reason included>"` — one per line; batch them in one shell call per section.
- Terminal moments (a validation verdict, "spec finalized") are `--type event` entries; the memlog has no status field.

## The Operation

Run `tickets.py status` on the container first when a container file exists; when no container file exists yet, inspect the folder directly for existing run directories. Read the input, any linked `sources:`/`companions:`, and every final entry in `unadopted_runs` in **one pass**. Flag `status: draft` runs as unfinished work-in-progress rather than adopting them into `companions:` unless the user asks, and do not sweep brainstorm, research, or walkthrough folders into `companions:`.

When adopting a `prd-epic` whose `Changes to the parent` is not `None`, update the parent container ticket in the same pass (or name syncing the parent as the immediate next step).

With a `.memlog.md`, this is an update: read the memlog (authority on decisions and IDs) and re-read every file in `sources:`; preserve existing IDs (including `R<n>` or `E0X-FR-xx` on legacy v7.0/v7.1 trees, keeping done or dropped tickets untouched) and give new standalone requirements the next unused `REQ-NN` (or next `R<n>` on an existing `R<n>` container). A container with Requirements or Capabilities lines and no memlog is also an update: run `init`, then append each existing derived line keeping its IDs.

An epic whose refinement settled that its parent's lines are its only input (the IDs its `covers` names) keeps those parent IDs verbatim in scope, with no elicitation, self-validate, or memlog. When the parent changes, re-render those lines from the parent with IDs kept.

Pre-sorted inputs keep their separation and verbatim IDs without minting `R<n>` wrappers, with long tables or details placed in companions:

- `prd-program`: adopt each `INIT-01..` outcome into `Capabilities`, `INV-N` into `Invariants`, and wave `OKR-N` rows/gates into `OKRs` and `Done when`.
- `prd`: adopt `CAP-N` and `E01..` entries into `Capabilities`, `INV-N` into `Invariants`, and tiered `OKR-N` rows + measurement into `OKRs` and `Done when`.
{% if workflow.ticket_template %}
- `prd-epic`: preserve every `E0X-REQ-xx`, `REQ-NN`, or legacy `E0X-FR-xx` (including failure paths and `(OKR-N)` measurement clauses) verbatim into the configured template's requirements or criteria format; adopt `INV-N` and target `OKR-N` bands.
- `brd` / `charter`: keep `BR-N`, `RULE-N`, and `OKR-N` verbatim in the configured template's sections.
- Mixed input: sort load-bearing claims into `Requirements` (`REQ-01..` or `R<n>` in the configured template's format), `Constraints`, or a companion.

Rich input: extract directly into the altitude's shape (Outcome, OKRs, Capabilities or Requirements, Constraints, `Done when`, Boundaries, typed `References`).
{% else %}
- `prd-epic`: preserve every `E0X-REQ-xx` or `REQ-NN` (including conditional failure paths and `(OKR-N)` measurement clauses; accepting legacy `E0X-FR-xx`) verbatim into `Requirements` in EARS/ASD-STE100 phrasing. Adopt `INV-N` into `Invariants` and target `OKR-N` bands into `OKRs` and `Done when`.
- `brd` / `charter`: keep `BR-N` in `Requirements` (or `Capabilities` at program/initiative altitude), `RULE-N` in `Invariants`, and `OKR-N` in `OKRs` and `Done when`.
- Mixed input: sort load-bearing claims into atomic EARS `Requirements` (`REQ-01..` standalone or `E0X-REQ-01..` under an initiative), EARS `Invariants`, or a companion.

Rich input: extract directly into the altitude's shape (Outcome, OKRs, Capabilities or EARS Requirements, EARS Invariants, `Done when`, Boundaries, typed `References`).
{% endif %}

Read stakes as hobby or personal use, internal, launch, or regulated or contracted. On sparse or non-PRD input with no success measure or OKR, first ask one crisp question — *"What proves this worked and how will we measure it?"* — and walk missing sections one at a time. Never invent product or UX answers or propose picks on open product questions; at regulated or contracted stakes, never invent a regulation, citation, or threshold.

At hobby or personal stakes (or already-settled work), keep it light and proceed directly unless the user asks for a specialist.

At real stakes (`internal`, `launch`, `regulated or contracted`), if open product or UX questions remain that the user cannot settle on the spot, record them as `Open question:` lines in the current container (when creating a new standalone epic, write it thin with `refined: false`). Then stop and recommend starting a **fresh chat** with John (`bmad-agent-pm`) or Sally (`bmad-agent-ux-designer`) — unless the user explicitly skips discovery and supplies the answers (record skips as dated `Decision:` lines). Unaddressed domain implications (like healthcare silent on PHI) also become `Open question:` lines.

## Contradiction arbiter

A later memlog entry supersedes an earlier one. Whenever a new input, an `unadopted_runs` artifact, or a changed source conflicts with the memlog or another companion/source (for example, UX assuming anonymous access while PRD mandates verified accounts), surface both positions clearly to the user as fix (new memlog entry and re-derive, or update source) or ignore (`Decision:` line in Notes). Never pick a winner silently.

## Load-bearing

A claim is **load-bearing** if any consumer (downstream skill, implementing agent, verification pass) would change a decision without it.

## Companions

Load-bearing content needing more than one line (tables, diagrams, mockups, deep domain notes) stays in a backlinked companion; never pad the ticket with sub-bullets or copied prose.

- **Spec-authored** companions sit beside the ticket, named for their content; SPEC may edit them on update.
- **Adopted** files keep their names and are never edited or duplicated: upstream intent inputs SPEC derives from go in `sources:`, and downstream build or verification contracts (`prd-*`, `DESIGN.md`, `EXPERIENCE.md`, `arch-*`, `contract.yaml`, test docs) go in `companions:` (a PRD used for both sits in both).

## Spec Law

{% if workflow.ticket_template %}
1. **Each Requirements line states a clear, testable requirement in the configured template's format.**
2. **Requirements say WHAT, not HOW.** Implementation goes in a companion.
3. **Invariants or Constraints bind every child as clear pass/fail rules.**
{% else %}
1. Write each atomic EARS obligation as `- REQ-01: <localized sentence>` with a named subject in active voice. Use the applicable ID prefix and put the colon immediately after the ID.
2. **Requirements say WHAT, not HOW.** Implementation goes in a companion.
3. **Invariants bind every child in EARS Ubiquitous or Unwanted syntax.**
{% endif %}
4. **Boundaries name at least one thing that is out.**
5. **Each `Done when` check is testable or demonstrable.**
6. **Upstream IDs (`INIT-01..`, `CAP-N`, `E01..`, `E0X-REQ-xx`, `REQ-NN`, `INV-N`, `OKR-N`, and legacy `R<n>`) stay verbatim and are never reused or renumbered.**
7. **Every load-bearing source claim lands in the ticket or a companion.**
8. **Every sentence in the ticket, companions, and `.memlog.md` carries load-bearing content.**

## Self-validate

{{ workflow.spec_self_validate }}

{% if workflow.ticket_template %}
Check open containers against the configured template's requirements format before presenting.
{% else %}
Check open containers for atomic EARS wording and pragmatic ASD-STE100 clarity before presenting, keeping intentional user-approved wording intact.
{% endif %}

## When lines change

Offer to slice at most once per run, when the input reads as several independently shippable slices. Slicing runs per `slice.md`; load-bearing detail surfaced while slicing comes back here as an update, never into a child alone.

When an update changes or retires an id, name the stale entries and the tickets whose `covers` cite it, and offer to re-slice them per `slice.md`, Re-slicing; never edit a child.

## Output

{{ conversation_language_guidance }}

In one or two sentences, report the container path, requirement count, adopted or written companions, and check verdict. List every `Assumption:` and `Open question:` line and any surfaced contradiction, inviting the user to confirm or hand off open discovery in a fresh chat; answers go to the ticket (and source if requested).

When ready, offer to slice (or re-slice stale children) per `slice.md`. On the repo store, user approval commits via `write` (`board.md`); with a tracker, it remains local in the tree until published.

{{ workflow.spec_after }}
