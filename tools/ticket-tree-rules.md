# Rules for skills that use the ticket tree

Every skill that takes work from the tree, builds it, reviews it, or looks back on it follows these rules: `bmad-agent-po`, `bmad-agent-dev`, `bmad-code-review`, `bmad-retrospective`, and `bmad migrate`.

This page is for people and agents who change those skills. No skill loads it: each one states the rules it acts on in its own files. When a rule changes here, change it in every skill that states it.

External modules restate the identity rules for their own artifacts. The Test Architect module (TEA) does so in `skills/bmod-tea/contracts/story-identity.md` in `bmad-code-org/bmad-method-test-architecture-enterprise`. When a rule about ticket identity, `find`, or re-keying changes here, open an issue or PR there too.

## Which level

John (`bmad-agent-pm`) and Sofia (`bmad-agent-po`) each state this rule in their own files, and the method module's `help/routing.toml` states it for the `bmad` help agent.

The level comes from the work itself, never from team size or time:

- One story, one end-to-end behavior: a story.
- More than one story of one capability: an epic.
- Several capabilities that share outcomes, invariants or nouns: an initiative.
- Several initiatives: a program, a parent initiative.

Work starts at the lowest level that holds it and moves up when it proves bigger.

## Finding the tree

- The tree is `{output_folder}/{active_initiative}`: `output_folder` and `active_initiative` from `[core]` in the merged BMad config. `active_initiative` accepts top-level `program-*`, `initiative-*`, or `epic-*`, or `{output_folder}`-relative nested paths such as `program-shop/tickets/initiative-checkout`.
- Top-level containers under `{output_folder}` may start at any altitude (`program-<slug>/`, `initiative-<slug>/`, or standalone `epic-<slug>/`). Each container (`program`, `initiative`, or `epic`) keeps its own file (`<type>-<slug>.md`), `.memlog.md`, other skills' run folders, and its retrospective at the top of its folder, and its breakdown in a `tickets/` folder inside it: `tickets.toml`, child container folders (`initiative-*` in a program, `epic-*` in an initiative), and leaf files and plans. `backlog/` has no `tickets/` folder. `tickets.py` folder arguments name the container, and it refuses the earlier layout (including misnested `program-*`, `initiative-*`, or `epic-*` beside `<folder>.md`) with an error naming `bmad migrate`.
- Pre-commitment and standalone runs (`brief-*`, `prfaq-*`, `opportunity-*`, `research-*`, `brainstorm-*`, `forge-*`, and non-ticket `bmad-agent-dev` work) drop `/{active_initiative}` and write loose under `{output_folder}/` without prompting when `active_initiative` is unset; only ticket-tree deliverables prompt for or create a container. When a new container is created from dedicated loose seed run folders under `{output_folder}/`, Sofia and `bmad` offer to move them inside the new container and cite their moved paths in `sources:` so the work lives and archives together.
- Programs (`type: program`) nest child `initiative-*` folders under `tickets/` (listed via `[[initiative]]` in `tickets.toml`, or unlisted `tickets/initiative-*` folders) and reject `[[epic]]` or `[[entry]]` in their `tickets.toml`. Parent initiatives (`type: initiative` with `[[initiative]]` in `tickets.toml`) check nested `tickets/initiative-*` first and preserve backward-compatible reads of legacy sibling `../initiative-*` folders.
- `tickets.py` and `spec_lint.py` are installed at `{project-root}/_bmad/method/scripts/`. `bmod-method` declares them in its `bmod.toml`. Skills run them from there and never open another skill's folder.
- Called with no folder, `tickets.py next`, `status`, `trace`, `find`, `mark`, and `mirror` resolve the active initiative themselves; `next`, `status`, and `trace` then also report `backlog/`. When no initiative is set, they exit with an error that names the missing key, and the calling skill works without the tree.
- On a program or parent initiative, `find`, `pull`, `mark`, `mirror`, `note`, `add`, and `move` exit with an error stating it holds initiatives (naming its children when present). `next` lists `initiatives`, `order_conflict`, and `ready`. `status` preserves the same `initiatives[]` rows and recursively rolls up existing children into aggregate `counts`, `unrefined_epics` (`<child>/<epic>`), `ready_entries` (`<child>/<ref>`), and `open_questions_count` (`done`/`dropped` children contribute only to `counts`; `waiting_on`-blocked children are also excluded from `ready_entries`). `trace` rolls up child initiative traces and checks parent declared IDs and governing invariants across children. A build needs a child as the active initiative.
- A ticket is read through `tickets.py find`: its entry's fields (`description`, `verify`, `covers`, `okrs`, `invariants`, `context`, `references`, `notes`, `unknown`), its epic file, its story file when one was pulled, and its plan path, whether or not the plan exists yet. The build's input is the entry and its epic, plus the story file when there is one. No skill writes a ticket file to start work. A build may add a one-line note to a later ticket of the same epic with `tickets.py note`, which writes the entry's `notes` or the leaf file's `## Notes`, on the repo store only, and refuses a ticket with a plan or a status.

## Spec format, traceability, and linting

- **Verbatim IDs:** Technical specs and tickets preserve upstream IDs verbatim — `CAP-N` capabilities, `E0X-REQ-xx` / `REQ-NN` atomic EARS requirements, `INV-N` binary invariants, and `OKR-N` key results — without minting `R<n>` wrappers. Existing v7.0 and v7.1 trees using `R<n>`, `FR`, `C<n>`, Given/When/Then criteria, or a custom `ticket_template` override remain supported without migration.
- **Brownfield single-story flow:** A single bounded change in an existing codebase runs directly in `bmad-agent-dev` or as a standalone leaf in `backlog/story-<slug>.md` (omitting `parent`, with EARS requirements, binding invariants, and `{project-root}`-relative `context:` paths) without creating an initiative or epic.
- **Traceability audit (`tickets.py trace`):** `tickets.py trace [dir]` deterministically verifies declared requirement/capability coverage, dangling `covers` or `invariants`, `covers` drift between `tickets.toml` and leaf files, closed-loop `OKR-N` mapping, `context:` path existence, and result/plan coverage (all story IDs verified in `*-result.md` bodies, plus `context:` paths carried into legacy `*-plan.md` bodies normalizing `{project-root}/` and `./` prefixes). Dropped tickets and frontmatter-only `mark` receipts/plans are skipped; `done` tickets stay in coverage accounting while legacy `done` plans (lacking `context:` and `## Frozen Contract`) are flagged `legacy_done` without failing `clean`.
- **Advisory linter (`spec_lint.py`):** Installed at `{project-root}/_bmad/method/scripts/spec_lint.py`, `spec_lint.py` checks technical specs and open tickets for EARS clause shape and pragmatic ASD-STE100 clarity (banned vague words, actorless passive traps, multi-`shall` clauses, >25-word sentences), skipping `*-result.md`, `*-plan.md`, `done`/`dropped` tickets, and hidden subdirectories. It exits `0` with JSON warnings by default so human-edited artifacts are nudged rather than hard-blocked (`--fail-on-findings` opts into non-zero CI gating). Persuasive, narrative, Founder, and Creative documents stay in natural human voice.

## The result receipt (and legacy plan files)

- One compact receipt per leaf, written by `bmad-agent-dev` when a ticketed or specced build finishes or blocks (no upfront code plan is drafted). It sits in the leaf's folder (its epic's `tickets/` folder, the initiative's `tickets/` folder when the initiative has no epics, or `backlog/`) and is named `<type>-<slug>-result.md` (with `-<id>` added while another ticket's file, receipt, or legacy plan holds that stem). Existing legacy `<type>-<slug>-plan.md` files remain recognized and joined seamlessly; `find` returns the joined path under `plan`.
- Its frontmatter carries `ticket: <entry id>` (or `<file stem>` for a backlog leaf), `status`, full `baseline_revision` SHA (set via `tickets.py mark <ref> in-progress --baseline <sha>` and preserved on resume), `interactive`, `review`, and `blocked_reason` when blocked. Its body records `## Verification & AC Proof` (citing every traced `REQ`/`CAP`/`FR`/`R<n>`, `INV`, and `OKR` ID verbatim with post-edit implementation locations and executed test results) and `## Review`. Ticket files, `spec-*.md`, and user-supplied intent files remain immutable.
- It stays local on every store. A tracker never receives it.
- On a tracker store, publishing writes the leaf's file, because that file is the body the tracker receives. `tracker_id`, `remote`, and `tracker_status` stay in that file, written by `tickets.py mirror`. The result/plan file is still a separate file beside it.

## Status

- On the repo store, a leaf's status lives in its result/plan file's `status`. An older leaf file can still carry `status`; `tickets.py` reads it only when no result/plan file exists. An entry with no file and no receipt/plan is `planned`, and it is ready to start once its prerequisites are done or in review; an epic file's `after` still waits for that epic to be done. No pull is needed.
- The board state comes from `status`: none, `draft`, `ready-for-dev` → `backlog`; `in-progress`, `blocked` → `in-progress`; `in-review`, `built` → `review`; `done` and `dropped` are themselves.
- `assignee`, `baseline_revision`, `blocked_at`, and `blocked_reason` also sit in the result/plan file's frontmatter. `tickets.py mark` writes them (`--baseline <sha>` records `baseline_revision` when unset). Given a leaf with no receipt/plan, `mark` creates `<type>-<slug>-result.md` with only its frontmatter. On a tracker store the assignee is the tracker's: `tickets.py mirror` writes it into the leaf file, and a receipt/plan with no `assignee` key leaves it there.

| Status | Written by |
|---|---|
| `ready-for-dev`, `in-progress`, `built` | `bmad-agent-dev` as it works (`draft` and `in-review` remain supported for legacy `bmad-build` / `bmad-build-auto`) |
| `blocked` | `bmad-agent-dev` when it halts on an unresolved blocker or check failure, with `blocked_reason` in the receipt/plan |
| `done` | the user, or an orchestrator, through `tickets.py mark` |
| `dropped` | `bmad-agent-po`, when the user says so |

- An open ticket follows its type's template. A done or dropped ticket and its receipt/plan are the record: no skill reshapes them to a newer template.
- No skill moves a ticket past `built`: the build's last status, meaning the build finished and nobody has called it done. When the user tells a skill that a ticket is done, the skill runs `mark` for them. `bmad-code-review` never changes `status`.

### Container status metadata

`tickets.py status` emits seven factual, template-agnostic metadata fields on every container (and `backlog/`), leaving `next` unchanged:

- `container_type`: `"program"`, `"initiative"`, `"epic"`, or `null` (`backlog/`).
- `has_spec`: `true` when `<folder>.md` exists, `refined` is not `false`, and `## Requirements`, `## Capabilities`, or `## Capabilities Matrix` has non-empty content after HTML comment removal.
- `unadopted_runs`: container-local `[{path, template, status}]` for non-reserved, non-container run folders with a frontmatter `.md` not yet listed in `sources:` or `companions:`. `template` comes verbatim from frontmatter `template:` (falling back to the run-folder prefix, never a hardcoded template enum); `status` falls back to sibling `DESIGN.md` when the wrapper's `status` is empty.
- `companions`: `[{path, template}]` from frontmatter `companions:`, keeping `path` verbatim and reading `template` from the `.md` file, its sibling primary `.md` doc, or prefix fallback (`""` for URLs or unprefixed/missing files).
- `unrefined_epics`: open epic slugs with `refined: false` (`[<folder>]` on an unrefined epic; rolled up as `<child>/<epic>` on programs and parent initiatives).
- `ready_entries`: ready-to-start entry refs (`<child>/<ref>` on program/parent rollup; rewritten to `file` inside `backlog` under active `status`).
- `open_questions_count`: count of active `Open question:` / `Unknown:` lines on the container (plus open child epics on an initiative) and open in-scope tickets' `unknown` items, excluding HTML comments and `done`/`dropped` items.

## Baseline

- Before any code change, `bmad-agent-dev` records `baseline_revision` in the result/plan file (`tickets.py mark <ref> in-progress --baseline <sha>`): the commit the work starts from. It keeps an existing value when it resumes.
- Code review diffs from `baseline_revision`. The retrospective reads it to find each ticket's changes.

## Where review and retrospective write

- `bmad-code-review` appends a `## Code Review` section to the reviewed ticket's result/plan file (`*-result.md` or legacy `*-plan.md`). Each run adds a dated block with that run's findings (and appends deferred findings to `deferred-work.md`); `bmad-agent-dev` records built-in review results under `## Review` in `<slug>-result.md` and surfaces out-of-scope bugs as 1-line `Follow-ups:` bullets in its closing summary.
- `bmad-retrospective` works on any scope (session, story, branch/PR, epic, or project) to improve the coding agent's environment (automated checks, `REVIEW.md`, `CONTRIBUTING.md`, lean `AGENTS.md`, pruning bloat/no-ops, navigation, tool economy) using only explicitly approved diffs in interactive runs. When run on a `tickets.toml` epic (or `-H <epic>`), it checks `tickets.py status` for `pending_tickets`, writes a compact `epic-<slug>-retrospective.md` beside the epic file (outside `tickets/`) with `verdict` in its frontmatter (`pending_tickets` forces machine verdict `rejected`), and leaves epic files, story files, receipts/plans, and ticket statuses untouched. Closing the epic is still `bmad-agent-po`'s closure check, confirmed by the user.
