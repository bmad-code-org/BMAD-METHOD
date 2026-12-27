# Validation checks

`validate.md` assigns sections to agents. For Set, Tree and Closure run `tickets.py trace <folder>` and investigate any gaps or drift. It checks links and ID mentions. Read the actual criteria and evidence to judge coverage.

For custom formats or `unchecked_spec`, compare the parent's promises with the children in both directions, preserving the team's wording and IDs. Flag missing work and unsupported claims. Keep the team's format. Distinguish what you verified directly from anything still unknown.

## Ticket

- Verify relevant references and `context:` paths, including `unchecked_context` links through the configured connection. Flag missing or inaccessible material, placeholders and unmarked assumptions.
- Nothing contradicts its epic file, its companions, the architecture, or a recorded decision.
- A Refined Story points back to its epic when present, preserves requirement, measurement and invariant IDs verbatim, and links relevant design and contract documents unless declined. Use the configured criteria format (default EARS and compact I/O verification). Keep legacy stories intact.
- An entry has a short outcome, a `verify` a non-builder can run and any known `unknown`. Bugs, `refine = true` entries and standalone leaves need full criteria before execution.
- A ticket needing full criteria and covering an id in a `Source conflict:` line with no later `Decision:` has `refined: false`.

{% if workflow.checks.ticket %}
{{ workflow.checks.ticket }}
{% endif %}

## Set

Every entry in the epic's `tickets.toml`, draft or committed, pulled or not.

- Account for every active requirement, failure path, measurement and binding invariant. Once story files exist, each claim needs a corresponding criterion or verification check. Honor explicit deferrals agreed with the user.
- When `prd-epic` provides `Chunky story slice map`, entries adopt its story names, boundaries, and 100% REQ + OKR + `INV-N` coverage verbatim unless a dated `Decision:` records a conflict.
- Every entry's `description` is 1–2 outcome sentences (never a mini-spec); stories are cohesive, end-to-end verifiable journeys with no horizontal micro-stories and no standalone setup or go-live story unless explicitly requested (except intentional expand–contract migration slices where each slice lands and verifies end-to-end safely).
- Every UI-bearing entry cites the UX artifacts relevant to that entry (`DESIGN.md`, relevant `EXPERIENCE.md#<section>`, and promoted mockups or wireframes for its surfaces) in `references` and `context` (unless a dated `Decision:` records UX was declined); shared UX, architecture, and integration work is covered without gaps; results satisfy `Done when`; citing an id alone is not coverage.
- Every `after`, cross-epic too, is a real prerequisite, not restated order; once `tickets.toml` exists, `tickets.py status` on the epic shows no cycle, `drift`, `unpinned_after`, `undeclared_after`, or `order_conflict`; the epic's Notes hold a dated `Decision:` line for each sequencing decision.
- For any entry left thin without a story file, a builder could write each story's acceptance criteria from the epic, entry, and references; if not, fix the epic, not the 1–2 sentence `description` and `verify`.

{% if workflow.checks.set %}
{{ workflow.checks.set }}
{% endif %}

## Tree

The container (`program` or `initiative`), its `tickets.toml` (draft or committed), and child files once written.

- Every parent capability, OKR and baseline maps to an owning child or an explicit deferral or open question. Preserve IDs verbatim. Unrefined stubs can wait for detail.
- When a `prd-program` (`INIT-01`..) or `prd` (`CAP-N`, `E01`..) map exists, names, verbatim IDs, and boundaries match (barring a recorded `Decision:`); on non-PRD slices, 1 capability = 1 epic (single-story capabilities stay stories; no rollout, migration, or pilot phases cut as epics or initiatives).
- Each child's `covers` resolves to its immediate parent. Trace each source ID back to a listed source. Reconcile or explicitly defer relevant final material and flag drafts. Record inputs in `sources:` and contracts needed downstream in `companions:`.
- Every unit the source touches is an epic, out of scope, or a touch point (consumed or configured only, named in the initiative's Boundaries with its owner).
- Each decision several epics adopt has one home: an architecture spine section, or an opening-epic entry (first `[[epic]]`) the others wait on.
- Every written epic file has Outcome, `Done when` (target OKR band and deliverables), Boundaries, its `covers`, and references; one with `refined: false` needs no Requirements or breakdown yet; the initiative's `tickets.toml` lists every epic in build order, each `after` naming what it needs, and `tickets.py status` shows no cycle or `order_conflict`.
- A program's (or parent initiative's) `tickets.toml` lists every child initiative in build order with `after` naming what it needs, each child nested under `tickets/initiative-*` (or legacy sibling for older parent initiatives) with `sources:` citing the parent file and zero `order_conflict`.
- Each `tickets.toml` holds child initiatives, epics, or entries — one kind only; with epics, no leaf sits in the initiative's `tickets/` folder.

{% if workflow.checks.tree %}
{{ workflow.checks.tree }}
{% endif %}

## Dependencies

An item is a set entry, a tree epic, or a program's or parent initiative's child initiative.

- Needs: what each item needs to start and to run its check is built by it or its `after`.
- Collisions: items with no dependency path share no code, config, schema, or setup; else add an `after` or merge them.
- Shared setup: the earliest item needing it owns it; others list it in `after`.
- Handoffs: when one item relies on another's output, both descriptions say so.

{% if workflow.checks.dependencies %}
{{ workflow.checks.dependencies }}
{% endif %}

## Closure

- Check each acceptance condition, invariant, OKR and relevant companion against the implementation and actual test outcomes. A cited ID or `built` status can accompany a failed test. Report failed or missing proof, explain dropped work and confirm remaining scope with the user.

{% if workflow.checks.closure %}
{{ workflow.checks.closure }}
{% endif %}
