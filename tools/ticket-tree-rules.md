# Rules for skills that use the ticket tree

Every skill that takes work from the tree, builds it, reviews it, or looks back on it follows these rules: `bmad-agent-po`, `bmad-agent-dev`, `bmad-code-review`, `bmad-retrospective`, and `bmad migrate`.

This page is for people and agents who change those skills. No skill loads it: each one states the rules it acts on in its own files. When a rule changes here, change it in every skill that states it.

External modules restate the identity rules for their own artifacts. The Test Architect module (TEA) does so in `skills/bmod-tea/contracts/story-identity.md` in `bmad-code-org/bmad-method-test-architecture-enterprise`. When a rule about ticket identity, `find`, or re-keying changes here, open an issue or PR there too.

## Which level

The Method's `method.md` guides planning. A specification can stand alone. Recommend a split when parts have independent value, ownership, verification or delivery. A capability count alone never requires one.

When the user wants tracking, use the simplest structure that fits the agreed work.

- Track one change directly as a story.
- Keep one cohesive deliverable in an epic.
- Coordinate independently managed epics in an initiative.
- Coordinate related initiatives in a program.

Preserve the user's chosen scope and existing IDs. Keep the spec usable if the user declines a split.

## Finding the tree

- The tree is `{output_folder}/{active_initiative}`: `output_folder` and `active_initiative` from `[core]` in the merged BMad config. `active_initiative` accepts top-level `program-*`, `initiative-*`, or `epic-*`, or `{output_folder}`-relative nested paths such as `program-shop/tickets/initiative-checkout`.
- Top-level containers under `{output_folder}` may start at any altitude (`program-<slug>/`, `initiative-<slug>/`, or standalone `epic-<slug>/`). Each container (`program`, `initiative`, or `epic`) keeps its own file (`<type>-<slug>.md`), `.memlog.md`, other skills' run folders, and its retrospective at the top of its folder, and its breakdown in a `tickets/` folder inside it: `tickets.toml`, child container folders (`initiative-*` in a program, `epic-*` in an initiative), and leaf files and plans. `backlog/` has no `tickets/` folder. `tickets.py` folder arguments name the container, and it refuses the earlier layout (including misnested `program-*`, `initiative-*`, or `epic-*` beside `<folder>.md`) with an error naming `bmad migrate`.
- Pre-commitment and standalone runs (`brief-*`, `prfaq-*`, `opportunity-*`, `research-*`, `brainstorm-*`, `forge-*`, and non-ticket `bmad-agent-dev` work) drop `/{active_initiative}` and write loose under `{output_folder}/` without prompting when `active_initiative` is unset; only ticket-tree deliverables prompt for or create a container. When a new container is created from dedicated loose seed run folders under `{output_folder}/`, Sofia and `bmad` offer to move them inside the new container and cite their moved paths in `sources:` so the work lives and archives together.
- Programs (`type: program`) nest child `initiative-*` folders under `tickets/` (listed via `[[initiative]]` in `tickets.toml`, or unlisted `tickets/initiative-*` folders) and reject `[[epic]]` or `[[entry]]` in their `tickets.toml`. Parent initiatives (`type: initiative` with `[[initiative]]` in `tickets.toml`) check nested `tickets/initiative-*` first and preserve backward-compatible reads of legacy sibling `../initiative-*` folders.
- `tickets.py` is installed at `{project-root}/_bmad/method/scripts/`. `bmod-method` declares it in its `bmod.toml`. Skills run it from there and never open another skill's folder.
- Called with no folder, `tickets.py next`, `status`, `trace`, `find`, `mark`, `reconcile`, and `mirror` resolve the active initiative themselves; `next`, `status`, and `trace` then also report `backlog/`. With no selection, board commands can infer the sole top-level container and return `active_initiative_source: only-container`. Otherwise pass a folder.
- `tickets.py context [path]` looks up one output-relative file or folder, the direct parent records and applicable guidance without scanning a board or contacting the tracker. Omit the path for the active folder. No selection means `unselected`. A one-off lookup never switches the active folder.
- On a program or parent initiative, `find`, `pull`, `mark`, `reconcile`, `mirror`, `note`, `add`, and `move` exit with an error stating it holds initiatives (naming its children when present). `next` lists `initiatives`, `order_conflict`, and `ready`. `status` preserves the same `initiatives[]` rows and recursively rolls up existing children into aggregate `counts`, `unrefined_epics` (`<child>/<epic>`), and `ready_entries` (`<child>/<ref>`) (`done`/`dropped` children contribute only to `counts`; `waiting_on`-blocked children are also excluded from `ready_entries`). `trace` rolls up child initiative traces and checks parent declared IDs and governing invariants across children. For a child build, pass the verified absolute child folder. Switch the active initiative only on request.
- A ticket is read through `tickets.py find`: its entry's fields (`description`, `verify`, `covers`, `okrs`, `invariants`, `context`, `references`, `notes`, `unknown`), its epic file, its story file when one was pulled, and its plan path, whether or not the plan exists yet. Sofia links what the builder needs in `context`, using project-relative paths inside the repo and absolute paths or durable links outside. The builder reads the story or entry, its epic and `context`, following references and companions that govern this change. A source can also be a companion. No skill writes a ticket file to start work. A build may add a one-line note to a later ticket of the same epic with `tickets.py note`, which writes the entry's `notes` or the leaf file's `## Notes`, on the repo store only, and refuses a ticket with a plan or a status.

## Spec format and traceability

- **Verbatim IDs:** Technical specs and tickets preserve upstream IDs verbatim — `CAP-N` capabilities, `E0X-REQ-xx` / `REQ-NN` atomic EARS requirements, `INV-N` binary invariants, and `OKR-N` key results — without minting `R<n>` wrappers. Existing v7.0 and v7.1 trees using `R<n>`, `FR`, `C<n>`, Given/When/Then criteria, or a custom `ticket_template` override remain supported without migration.
- **Brownfield single-story flow:** A single bounded change in an existing codebase runs directly in `bmad-agent-dev` or as a standalone leaf in `backlog/story-<slug>.md` (omitting `parent`, with EARS requirements, binding invariants, and `context:` links) without creating an initiative or epic.
- **Traceability** — `tickets.py trace [dir]` checks declared IDs, drift, OKR mappings, invariant claims, local context files and ID citations in results or plans. Skip dropped tickets and progress stubs. Draft and ready plans retain the story's context even at the result path. A `built` or `done` result without a body fails trace (`empty_result`). Only completed legacy plans with a body and no context or frozen contract qualify for `legacy_done`. Unlinked plans and invalid statuses appear in `problems` and prevent a clean trace.
- A clean trace establishes structural coverage only. Verify the team's actual acceptance conditions and test outcomes. For custom formats, compare the source with the children in both directions. `unchecked_spec` flags a container without recognizable declarations and `unchecked_context` lists external links for the configured tools to verify. Both prevent a clean trace. Backlogs and empty unrefined stubs need no declarations.
- **Publication** — `body` and `reconcile` use the same parent declarations as `trace`. If none are recognized, they preview ID-only references and flag `unchecked_covers` for review against the source before publishing. A missing ID in a recognized set blocks publication. An audit still compares other fields.

## The result receipt (and legacy plan files)

- One compact receipt per leaf, written by `bmad-agent-dev` when a ticketed or specced build finishes or blocks (no upfront code plan is drafted). It sits in the leaf's folder (its epic's `tickets/` folder, the initiative's `tickets/` folder when the initiative has no epics, or `backlog/`) and is named `<type>-<slug>-result.md` (with `-<id>` added while another ticket's file, receipt, or legacy plan holds that stem). Existing legacy `<type>-<slug>-plan.md` files remain recognized and joined seamlessly; `find` returns the joined path under `plan`.
- Its frontmatter carries `ticket: <entry id>` (or `<file stem>` for a backlog leaf), `status`, full `baseline_revision` SHA (set via `tickets.py mark <ref> in-progress --baseline <sha>` and preserved on resume), `interactive`, `review`, and `blocked_reason` when blocked. Its body records `## Verification & AC Proof` (citing every traced `REQ`/`CAP`/`FR`/`R<n>`, `INV`, and `OKR` ID verbatim with post-edit implementation locations and executed test results) and `## Review`. Ticket files, `spec-*.md`, and user-supplied intent files remain immutable.
- It stays local on every store. Read back saved proof before marking `built`. When workers share a result path, the parent transfers their proof after integration passes.
- On a tracker store, publishing writes the leaf's file, because that file is the body the tracker receives. `tracker_id`, `remote`, and `tracker_status` stay in that file, written by `tickets.py mirror`. The result/plan file is still a separate file beside it.

## Status

- For an audit, compare the observed tracker listing with the saved mirror via `tickets.py reconcile`. Omit ambiguous fields. Check `clean`, report unknowns and leave both sides unchanged. Assess readiness separately.
- Both agents read the resolved connection with `_bmad/method/scripts/read_store.py`. Keep mappings, operations and required approvals in the shared `_bmad/custom/ticketing-store-config.toml`. Sofia owns publication, sync and acceptance.
- Give each ticket one active build owner. In parallel work, the parent owns the shared result and tracker updates for its workers.
- Amelia records progress with `mark` (add `--receipt-only` on tracker stores) and updates the bound issue through the configured verbs. Query before mirroring. Surface pending updates and unlinked results from `find` before reporting success.
- Connections map their own review evidence to `tracker_status: review`. Shared columns alone prove nothing. Mirror resumed work as `in-progress`. Hold uncertain dependencies. The CLI binds a confirmed review to the current local build so a rebuild waits for fresh confirmation.

- On the repo store, a leaf's status lives in its result/plan file's `status`. An older leaf file can still carry `status`; `tickets.py` reads it only when no result/plan file exists. An entry with no file and no receipt/plan is `planned`, and it is ready to start once its prerequisites are done or in review; an epic file's `after` still waits for that epic to be done. No pull is needed.
- On the repo store, the board state comes from `status`: none, `draft`, `ready-for-dev` → `backlog`; `in-progress`, `blocked` → `in-progress`; `in-review`, `built` → `review`; `done` and `dropped` are themselves.
- `assignee`, `baseline_revision`, `blocked_at`, and `blocked_reason` also sit in the result/plan file's frontmatter. `tickets.py mark` writes them (`--baseline <sha>` records `baseline_revision` when unset). Given a leaf with no receipt/plan, `mark` creates `<type>-<slug>-result.md` with only its frontmatter. On tracker stores, a published ticket uses the mirrored leaf assignment even if an old result names a different assignee. Switching to `repo` restores local control.

| Status | Written by |
|---|---|
| `draft`, `ready-for-dev`, `in-progress`, `built` | `bmad-agent-dev` as it works (legacy `bmad-build` / `bmad-build-auto` also write `in-review`) |
| `blocked` | `bmad-agent-dev` when it halts on an unresolved blocker or check failure, with `blocked_reason` in the receipt/plan |
| `done` | the user, or an orchestrator, through the configured store |
| `dropped` | `bmad-agent-po`, when the user says so |

- An open ticket follows its type's template. A done or dropped ticket and its receipt/plan are the record: no skill reshapes them to a newer template.
- No skill moves a ticket past `built`: the build's last status, meaning the build finished and nobody has called it done. On acceptance, use `mark` on the repo store or transition, query and mirror on a tracker. `bmad-code-review` never changes `status`.

### Container status metadata

`tickets.py status` checks the shape of `sources:` and `companions:` without following links or scanning for documents. Sofia checks planning material against the ticket, its decisions and the configured sources when the task calls for it. Use ticket data for a board lookup. Read the team's actual ticket and later decisions to judge whether a spec exists and which questions remain. The explicit `unknown` field and its `Unknown:` line after pull still gate pickup.

Container and `backlog/` metadata include the following fields.

- `container_type`: `"program"`, `"initiative"`, `"epic"`, or `null` (`backlog/`).
- `unrefined_epics`: open epic slugs with `refined: false` (`[<folder>]` on an unrefined epic; rolled up as `<child>/<epic>` on programs and parent initiatives).
- `ready_entries`: ready-to-start entry refs (`<child>/<ref>` on program/parent rollup; rewritten to `file` inside `backlog` under active `status`).

## Baseline

- Before any code change, `bmad-agent-dev` records `baseline_revision` in the result/plan file (`tickets.py mark <ref> in-progress --baseline <sha>`): the commit the work starts from. It keeps an existing value when it resumes.
- Code review diffs from `baseline_revision`. The retrospective reads it to find each ticket's changes.

## Where review and retrospective write

- `bmad-code-review` appends a `## Code Review` section to the reviewed ticket's result/plan file (`*-result.md` or legacy `*-plan.md`). Each run adds a dated block with that run's findings (and appends deferred findings to `deferred-work.md`); `bmad-agent-dev` records built-in review results under `## Review` in `<slug>-result.md` and surfaces out-of-scope bugs as 1-line `Follow-ups:` bullets in its closing summary.
- `bmad-retrospective` works on any scope (session, story, branch/PR, epic, or project) to improve the coding agent's environment (automated checks, `REVIEW.md`, `CONTRIBUTING.md`, lean `AGENTS.md`, pruning bloat/no-ops, navigation, tool economy) using only explicitly approved diffs in interactive runs. When run on a `tickets.toml` epic (or `-H <epic>`), it checks `tickets.py status` for `pending_tickets`, writes a compact `epic-<slug>-retrospective.md` beside the epic file (outside `tickets/`) with `verdict` in its frontmatter (`pending_tickets` forces machine verdict `rejected`), and leaves epic files, story files, receipts/plans, and ticket statuses untouched. Closing the epic is still `bmad-agent-po`'s closure check, confirmed by the user.
