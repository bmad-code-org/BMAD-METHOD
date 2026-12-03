# Validation checks

`validate.md` assigns sections to agents.

## Ticket

- References and `context:` paths open (`tickets.py trace` reports zero `missing_context`); no unfilled placeholders; assumptions marked.
- Nothing contradicts its epic file, its companions, the architecture, or a recorded decision.
{% if workflow.ticket_template %}
- A Refined Story points back to the epic ticket when an epic exists, follows the configured template's criteria format, cites verbatim `E0X-REQ-xx`, `REQ-NN`, `INV-N`, `(OKR-N)`, or legacy `R<n>` IDs, and links relevant UX/contract files in `References` and `context:` (unless declined).
- Each unrefined entry has a 1–2 sentence outcome `description`, `unknown` when one is known, and a `verify` a non-builder can run; bugs, `refine = true` entries, and leaves with no entry carry full criteria before execution (legacy `R<n>` / GWT tickets stay valid).
{% else %}
- A Refined Story points back to the epic ticket when an epic exists (never duplicating parent spec prose; standalone `backlog/` stories and bugs invent no epic ids), uses flat atomic EARS clauses and compact I/O verification, cites verbatim IDs (`E0X-REQ-xx`, `REQ-NN`, `INV-N`, `(OKR-N)`, or legacy `R<n>`), and links UX/contract files (unless declined).
- Each unrefined entry has a 1–2 sentence outcome `description`, `unknown` when one is known, and a `verify` a non-builder can run. Bugs, `refine = true` entries, and leaves with no entry need full criteria before execution; run `spec_lint.py` (when present) as an advisory check on EARS-aligned open files (legacy `R<n>` / GWT tickets stay valid).
{% endif %}
- A ticket needing full criteria and covering an id in a `Source conflict:` line with no later `Decision:` has `refined: false`.

{% if workflow.checks.ticket %}
{{ workflow.checks.ticket }}
{% endif %}

## Set

Every entry in the epic's `tickets.toml`, draft or committed, pulled or not.

{% if workflow.ticket_template %}
- Tickets cover every active epic requirement, `IF ... THEN` failure path, `(OKR-N)` measurement, and invariant not parked with the user; `tickets.py trace <epic-folder>` reports zero `uncovered_ids`, `dangling_covers`, `covers_drift`, `unmapped_okrs`, or `missing_context`.
- Once leaf files exist under the configured template's format, every covered requirement and binding invariant is proven by at least one criterion or verification check.
{% else %}
- Tickets cover every active epic `E0X-REQ-xx` / `REQ-NN` (or legacy `R<n>`) including `IF ... THEN` failure paths and `(OKR-N)` measurement clauses not parked with the user; `tickets.py trace <epic-folder>` reports zero `uncovered_ids`, `dangling_covers`, `covers_drift`, `unmapped_okrs`, or `missing_context`.
- Review any `spec_lint.py` (when present) warnings on EARS-aligned open files and fix real gaps; legacy `R<n>` / GWT trees stay valid, and once story files exist every covered item and binding `INV-N` is proven by at least one EARS/verification check.
{% endif %}
- When `prd-epic` provides `Chunky story slice map`, entries adopt its story names, boundaries, and 100% REQ + OKR + `INV-N` coverage verbatim unless a dated `Decision:` records a conflict.
- Every entry's `description` is 1–2 outcome sentences (never a mini-spec); stories are cohesive, end-to-end verifiable journeys with no horizontal micro-stories and no standalone setup or go-live story unless explicitly requested.
- Every UI-bearing entry cites the UX artifacts relevant to that entry (`DESIGN.md`, relevant `EXPERIENCE.md#<section>`, and promoted mockups or wireframes for its surfaces) in `references` and `context` (unless a dated `Decision:` records UX was declined); shared UX, architecture, and integration work is covered without gaps; results satisfy `Done when`; citing an id alone is not coverage.
- Every `after`, cross-epic too, is a real prerequisite, not restated order; once `tickets.toml` exists, `tickets.py status` on the epic shows no cycle, `drift`, `unpinned_after`, `undeclared_after`, or `order_conflict`; the epic's Notes hold a dated `Decision:` line for each sequencing decision.
- For any entry left thin without a story file, a builder could write each story's acceptance criteria from the epic, entry, and references; if not, fix the epic, not the 1–2 sentence `description` and `verify`.

{% if workflow.checks.set %}
{{ workflow.checks.set }}
{% endif %}

## Tree

The container (`program` or `initiative`), its `tickets.toml` (draft or committed), and child files once written.

{% if workflow.ticket_template %}
- Every parent `INIT-01..`, `CAP-N`, `E01..`, `OKR-N`, and baseline (including long-horizon targets) maps verbatim to an owning child (`covers`, `okrs`, `Invariants`, or `Constraints`) or explicit `Parked:` / `Open question:` gap, and `tickets.py trace <container>` reports `clean: true` outside unrefined stubs.
{% else %}
- Every parent `INIT-01..`, `CAP-N`, `E01..`, `OKR-N`, and baseline (including long-horizon targets) maps verbatim to an owning child (`covers`, `okrs`, `Invariants`) or explicit `Parked:` / `Open question:` gap; `tickets.py trace <container>` reports `clean: true` (outside unrefined stubs) and any `spec_lint.py` (when present) findings on EARS-aligned open files are triaged cleanly.
{% endif %}
- When a `prd-program` (`INIT-01`..) or `prd` (`CAP-N`, `E01`..) map exists, names, verbatim IDs, and boundaries match (barring a recorded `Decision:`); on non-PRD slices, 1 capability = 1 epic (single-story capabilities stay stories; no rollout, migration, or pilot phases cut as epics or initiatives).
- Each child's `covers` cites parent IDs verbatim without minting `R<n>` wrappers (legacy `R<n>` trees stay valid untouched); a grandchild's `covers` resolves through its parent's `Capabilities` or `Requirements`.
- Every source id on a `Capabilities` or `Requirements` line exists in `sources:`; every parent id exists in the parent's `Capabilities` or `Requirements`; `tickets.py status` shows final `unadopted_runs` reconciled (or explicitly deferred) and draft runs flagged; upstream inputs sit in `sources:` and adopted design, architecture, or test contracts sit in `companions:`.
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

- Verify the container's `Done when`, requirements or capabilities, invariants (or legacy Constraints), OKRs, and companions against implementation evidence, not child status; explain dropped work and confirm remaining scope with the user.

{% if workflow.checks.closure %}
{{ workflow.checks.closure }}
{% endif %}
