# Writing and refining a ticket

{{ document_language_guidance }}

Preserve IDs, `## Description`, `## Requirements`, `## Notes` and `## References` for the ticket scripts.

Ask only what is unsettled, offering defaults strictly on ticket shape, ordering, or verification mechanics — never invent product or UX answers. Take a new ticket's `id` from `next_id` in `tickets.py status <folder>`.
{% if workflow.ticket_template %}
Open only the template for its type: `{{ workflow.ticket_template }}` (`program`, `initiative`, `epic`, `story`), `{{ workflow.spike_template }}`, or `{{ workflow.bug_template }}`.
{% else %}
Open only the template for its type: `{{ workflow.initiative_ticket_template }}` (`program`, `initiative`), `{{ workflow.epic_ticket_template }}` (`epic`), `{{ workflow.story_ticket_template }}` (`story`), `{{ workflow.spike_template }}`, or `{{ workflow.bug_template }}`.
{% endif %}
Match its detail level, not its sample domain.

{{ workflow.refine_before }}

## Each fact lives in one place

A **Refined Story** (`story-<slug>.md`) — authored at epic inception by default, or at pickup for any story left thin, plus bugs and standalone `backlog/` leaves — is a verification contract pointing back to the epic ticket (when an epic exists) and its companions rather than a second spec. Epic stories cite verbatim `E0X-REQ-xx` / `REQ-NN` (or legacy `R<n>` / `E0X-FR-xx`), `(OKR-N)` measurements, binding `INV-N`, and `context:` file paths (`backlog/` leaves use local `REQ-01..` IDs); keep parent spec prose and internal implementation details out — Amelia implements straight from the story and writes verification proof to `story-<slug>-result.md`.

{% if workflow.ticket_template %}
Full acceptance criteria ("Reviewing or refining an existing ticket" says when) follow the configured template's criteria format to cover behavior changes, failure paths, binding decisions, and production measurement checks when the epic or OKR requires them; point at the epic for everything else.
{% else %}
Full acceptance criteria ("Reviewing or refining an existing ticket" says when) use flat atomic EARS clauses, binding invariants, and compact I/O verification to cover behavior changes, `IF ... THEN` failure paths, binding decisions, and OKR measurement checks; point at the epic for everything else.
{% endif %}

## Rules the template cannot carry

{% if workflow.ticket_template %}
- Criteria follow the configured template's format, each provable without pointing at code, together failing any wrong build. Behavior that must not change goes under Boundaries.
{% else %}
- Story and bug criteria use flat atomic EARS clauses (one obligation per line (`shall` in English), active voice naming the acting actor or service, never bundling distinct responses with `and`, zero vague qualifiers), each provable without pointing at code, together failing any wrong build; spikes follow `spike-template.md`'s numbered criteria and `Verify:` lines. List binding invariants only by short handle (`INV-N — handle`) under `Invariants & Boundaries` rather than copying parent prose.
{% endif %}
- Short plain sentences in the project's vocabulary, no invented terms. Offer the user a rewrite where their text breaks this.
- A reference is a References line, `type — location, section`; location is a path from `{project-root}` or a url, opened before citing; cite the nearest document. Before drafting, read `tickets.reference` from the store config (`read_store.py -k tickets`; the repo store has none).
- No source-code paths or snippets unless the snippet is the decision; a path the user wants kept goes in Notes.
- A UI ticket cites the UX artifacts relevant to the work (`DESIGN.md`, relevant `EXPERIENCE.md#<section>`, promoted mockup or wireframe paths) plus relevant `arch-epic` / `contract.yaml` / `AD-n` anchors in `References` and `context:` while keeping criteria functional. If user-facing work has no UX design yet (at real stakes), offer Sally (`bmad-agent-ux-designer`) in a **fresh chat**; if declined, warn that the builder will guess layout and states unless Notes supplies them.
- `hitl: true` only when a person does part of the work; name that step in Description and list known steps in criteria or Notes.
- Risk on every ticket: `low`, `medium`, or `high` business impact if wrong, proposed with a one-line reason; the user decides. A high-risk ticket names in Notes one check beyond its criteria.
- Record an `estimate` only when the user gives one, on the entry or frontmatter; never propose one.
- A bug carries reproduction steps and a cause hypothesis, never a fix; ask for missing steps and tighten unclear ones. Criteria name the other valid outcome: proof no change is needed.
  - Validate the defect on `HEAD` via the closest real path (tests, API/CLI, or local app with demo/seeded data), cleaning up repro artifacts without disturbing other edits. If expected behavior already holds, show evidence and create nothing; if it cannot yet be reproduced locally (prod-only, timing, external system), show what you tried and ask whether to gather details or file `refined: false` with the attempt and missing evidence (headless runs file `refined: false` with an `Open question:`; repro stays required before `refined: true`).
- A spike names the question, who waits on it, and where the answer goes. A question several epics wait on is a shared decision per `slice.md`.
- Notes holds marked lines local to this ticket; what spans tickets goes in the parent's Notes, referenced. Confirm each `Assumption:` with the user; the answer is a dated `Decision:`. An `Open question:` is answered during the work (for open product or UX questions, offer John or Sally in a fresh chat unless the user supplies the call).
- An `Unknown:` on a leaf file or an entry's `unknown` gates the start: settle it per `board.md`, or as a spike in its dependents' `after` when the user asks, rather than guessing. With a `.memlog.md`, `Assumption:` and `Open question:` lines go to the memlog first (`spec.md`, Memory and derivation).

## Reviewing or refining an existing ticket

A story with no file (`find` gives `story_file` null) is pulled first: `tickets.py pull <epic folder> <id>` writes a fixed layout, not the template. Leave the files of a done or dropped ticket or epic as they are.

Refining sets `refine = true` on the entry and `refined: false` in the file until approved. `tickets.py next` lists under `ready_to_refine` every bug, entry with `refine = true` whose file is not yet `refined: true`, and leaf with no entry.

`title`, `type`, `after`, and `hitl` change in both the file and the entry (the file's `after` and `hitl` win on `drift`); order lives in `tickets.toml`. Once published, changes also go through `write`.

**Review** — the next story, or more on request. Read the file, its epic file, companions, and finished siblings and their plans. With the user, improve the ticket, order, and prerequisites; run the Set check in `validate.md` when order or prerequisites change. Set neither `status` nor `refined`.

**Refine** — producing a **Refined Story** (at epic inception by default, or at pickup for any story left thin). Read what a review reads (when an epic exists), plus the code it touches when present. Where the code contradicts a Requirements line, add a `Source conflict:` line (the template's format) to the Notes of the container that owns the line, tell the user, and offer the correction through `spec.md`; tickets covering that id stay `refined: false` until a `Decision:` line settles it. Confirm prerequisites are declared or done and expand per the type's template and "Rules the template cannot carry".

**A ticket that already carries full criteria, or a container** — with the user, confirm they still agree, check it against its references, tracker state, and the parent above, and settle questions blocking implementation. A container may end in a re-slice per `slice.md`.

Preserve identity, `status`, `tracker_status`, and assignee.

## Self-review before the user sees it

{% if workflow.ticket_template %}
Check its level (an entry: 1–2 outcome sentences and verification approach; Refined Story: full criteria matching the configured template, settled prerequisites, zero copied spec prose), size (one cohesive capability a person can verify end to end), design/contract references, and consistency with the epic above. Fix gaps, then mention fixes that change intent.
{% else %}
Check its level (an entry: 1–2 outcome sentences and verification approach; Refined Story: atomic EARS clauses, binding `INV-N`, `context:` paths, compact I/O verification, settled prerequisites, zero copied spec prose), size (one cohesive capability a person can verify end to end), design/contract references, and consistency with the epic above. Fix gaps, then mention fixes that change intent.
{% endif %}

{{ conversation_language_guidance }}

## After approval

{% if workflow.ticket_template %}
Once the user approves full requirements and verification, run `tickets.py trace <folder>` alongside the Ticket check in `validate.md`, set `refined: true`, and save via `write` (`board.md`) — or keep local until published.
{% else %}
Once the user approves full requirements and verification, run `tickets.py trace <folder>` alongside `validate.md`, set `refined: true`, and save via `write` (`board.md`) — or keep local until published.
{% endif %}
Report the file path and invite the user to start a fresh chat for `bmad-agent-dev` (or start it per `board.md`).

{{ workflow.refine_after }}
