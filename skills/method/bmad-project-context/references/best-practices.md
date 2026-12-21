# What belongs in a repo's AGENTS.md

Rules for deciding what goes in `AGENTS.md`, for judging what a repo already has, and for explaining both to the user.

## The test

Ask not *could an agent derive this*, but *what does it cost when it does not*. Weigh how much exploration finding it takes, whether an agent will search the right place before guessing, and whether missing it causes wasted search or corrupt data. Distinguish rules that must hold from details the code already shows.

A line that stops the same rediscovery every session earns its place, derivable or not. A stored copy of what the agent reads more accurately first-hand does not — it rots, and it is charged every session.

## Admit

- **Policy the code cannot express** — branch rules, frozen and protected paths, generated files, secrets, security and compliance. Stated by a human or read off an enforcing config, never inferred.
- **Trigger-gated pointers to Tier 1 & Tier 2 repo-native standards** — 1-line pointers under `## Where things are` naming an observable trigger (path, file type, or task) for existing `CONTRIBUTING.md`, `CODING_STANDARDS.md`, `TESTING.md`, `REVIEW.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `SECURITY.md`, `docs/adr/` or `docs/decisions/`, `.github/PULL_REQUEST_TEMPLATE.md`, and `.env.example`. Keep mandatory always-on build rules in `AGENTS.md` (or `agent.persistent_facts`), point `REVIEW.md` and `CODING_STANDARDS.md` at review passes, and point `TESTING.md` at test and live-app verification; do not copy their contents into `AGENTS.md`, and leave `CODEOWNERS` unlinked for coding runs (optional for human PR ownership escalation only).
- **What a config file cannot say about running the project** — single-command verify entry points (`Makefile`, `justfile`, `.pre-commit-config.yaml`) and caveats manifests do not state (the root test script does nothing in this workspace, integration tests need a service up first, the suite is slow so iterate on single files, CI runs a typecheck the test script omits). Obvious invocations already clear from `package.json`, `Makefile`, `pyproject.toml`, or CI stay out — the correction, caveat, and exact working command earn a line.
- **Conventions that differ from ecosystem defaults** — agents follow norms unless told otherwise, so only divergences earn a line. Command invocations count when the obvious command is wrong here (a required wrapper or prefix) even without an observed mistake.
- **Pitfalls with observed evidence** — a recorded lesson, maintainer recollection, a mistake fixed repeatedly in history, or one this session made and caught. Surprising scan findings are questions to ask, not lines to write.
- **Runtime behavior invisible from the repo** — replaying webhooks, lying health endpoints, environment quirks — once a human confirms it.
- **Cross-component rules** — what must stay true across parts of the system an agent cannot see from the file it is editing (ownership, data flow, pipeline ordering). Keep it to a short map; exclusions below still bind.
- **Required tool and runtime versions** — read from project declarations, never from the current session's environment.
- **Entry points and child pointers** — where work lands and where verified child `AGENTS.md` files live.

Prefer prohibitions to advice, and name the permitted alternative in the same line.

## Exclude

| | Why |
|---|---|
| Repo overviews, directory trees, stack lists | Derived fresh, more accurately; stored copies rot |
| Copied prose from `CONTRIBUTING.md`, `CODING_STANDARDS.md`, `TESTING.md`, `REVIEW.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `SECURITY.md` | Emit a 1-line trigger-gated pointer instead; copies drift and bloat every session |
| `CODEOWNERS` and Tier 3 human-facing files (`README.md`, `CHANGELOG.md`, `llms.txt`) | Human ownership or external-consumer prose that dilutes coding attention; do not auto-link into coding turns |
| Anything included for being interesting | Interest is not need |
| Style rules an agent self-enforces | Belongs in a formatter, linter, `.pre-commit-config.yaml`, hook, or CI check — propose the check instead |
| Platitudes | Already the default |
| Transcribed command lists whose obvious invocation is already right | Read from manifests, `Makefile`, `justfile`, or CI config; copies drift when scripts rename |
| Pasted code, changelog content, fast-changing facts | Stale immediately |
| Aspirational state | Describe what is; intent belongs in specs |
| History and edit narration | Git holds it; state present truth |

## Retire

A policy or pitfall goes only when the thing it guards is gone, or the user retires it. Nothing failing lately is not evidence — a working rule erases its own evidence. Any other existing instruction goes only on one of the four grounds under "Judging an existing file".

Every line faces one question at each write: would removing it change agent behavior? If no, cut it — for a line a human wrote, that answer opens a candidate, and a ground still has to carry it.

## Size

Target ~60–120 lines for root `AGENTS.md`. Every line is paid in every session, and instruction-following degrades as the loaded set grows. Count what other always-loaded files add. Over budget means cut the weakest lines or move them behind an observable trigger — ten lines of evidence means ten lines.

An adopted file fits the budget differently: move weak or task-specific instructions into a linked standard, child file, or automated check first. Deleting still needs one of the four grounds. If the file remains over budget with no ground justifying another deletion, show the user and let them decide — an over-budget file they chose beats a gutted one they did not.

## Retrieval

An index the agent must choose to fetch gets skipped; one already in context does not. Keep load-bearing rules in `AGENTS.md`, and give every pointer an observable trigger — a path, a file type, or a named task — rather than one the agent must judge ("when the task is complex") or track about itself ("before your first edit").

Rules bounded to a directory can go in a nested `AGENTS.md` attached by location when they are subtree-exclusive and substantial, splitting materially reduces root `AGENTS.md`, the user approves it, and **loading is verified for every harness in use**. Even with verified loading, keep a rule at root when it applies before entering that directory or affects work outside the child. Several harnesses build the instruction chain once at session start from root to working directory, so unverified nested files stay invisible — use path-qualified lines at root (`in src/importer/: ...`) instead.

Use a linked file only when the trigger is not a path.

## Maintain

- Re-check that caveats still hold — a slow suite that got fast, a workaround for a fixed bug.
- Diff deletions and renames since the verified SHA against every line, and re-inventory Tier 1/2 standards.
- Keep the verification provenance comment current so the next refresh knows what SHA to diff from.
- Capture mistakes when they happen, not at review time. One occurrence is a note; recurrence earns a line.
- Route mechanically preventable rules to `.pre-commit-config.yaml`, a linter, or a CI check. A live check deletes its prose line.

## Repo or home directory

`AGENTS.md` belongs committed: shared by the team, consistent across machines, versioned with the code it constrains.

Two things belong in the user's global agent config instead — rules repeating across all their projects, and personal preferences that are theirs rather than the team's.

## Judging an existing file

Every instruction a human wrote is presumed intentional: someone paid for it, usually by watching an agent fail. The file is the baseline being improved, not raw material. Keep its phrasing where it works, and carry each instruction through a ledger entry (`retain | rewrite | relocate | automate | delete`) so the user sees where all of it went.

**Deletion needs one of four grounds:**

1. **Stale or incorrect** — the referent is gone, or the instruction was never true; the evidence is named.
2. **Mechanically enforced** — a hook, linter, formatter, `.pre-commit-config.yaml` hook, or CI check already fails the violation named by the instruction. A tool that only covers the same files or topic does not enforce the instruction.
3. **Harmful or contradictory** — it points agents at the wrong thing, or it contradicts another live instruction and loses the reconciliation.
4. **The user approved this deletion** — asked as a line item, never implied by approving a diff.

Grounds 1–3 carry their own evidence and ride the diff approval; ground 4 is the ask-first path everything else takes. Brevity, nothing failing lately, "the agent could derive it", and **"it is discoverable somewhere in the repository" are never, alone, grounds for deletion**. Content in the Exclude table has no ground of its own: propose the deletion and let it land under ground 4, asked rather than assumed.

Report, in this order: what is unverifiable or stale, what is missing against the sections above (including unlinked Tier 1/2 standards), what is already good, and the ledger with every relocation, automation, and deletion itemized. Recorded lessons are maintainer testimony — kept by default, challenged only with evidence that the thing they name is gone or wrong.
