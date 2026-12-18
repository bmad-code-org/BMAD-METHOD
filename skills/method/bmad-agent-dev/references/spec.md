{% if workflow.interactive %}
# Draft Spec (Interactive)

Turn the request into a concise, unambiguous spec before writing any code. Never edit source or test files until the user explicitly tells you to build.

## 1. Quick Recon and Scope Check

Inspect the relevant code, callers, and any repo guides relevant to the change (`TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, or `docs/adr/`) if present before asking anything. Search at the concept level for existing helpers or partial implementations so you reuse them instead of re-specifying solved work, and flag any conflict with an existing ADR.

When the request names no prior docs, check `{{ initiative_folder }}` (and any relevant nested epic folder under `tickets/`) by inspecting `<folder>/<folder>.md` primary files for relevant research or context docs. Read what clearly applies, cite those paths in `references:`, and name the pulled-in doc paths during clarification and when presenting the spec so the user can confirm or trim them (ask only if candidate docs are ambiguous).

When speccing a reported defect or bug, check whether the report states how the failure manifests (ask if unclear) and try to reproduce it on `HEAD` via the closest real path (local app/UI/API/CLI with seeded or demo data, or an unmocked test against the broken seam), removing reproduction artifacts while preserving pre-existing working-tree changes. If expected behavior already holds on `HEAD`, show the observed evidence instead of speccing a non-bug; if it cannot be reproduced locally (such as prod-only, timing, or external-system issues), show what you tried and ask whether to gather more details, spec from indirect evidence (flagging the unverified repro), or stop.

If recon shows the work needs deeper discovery, multi-story slicing, UX/design, architecture, or stress-testing first, say what you see in two or three plain lines and let the user choose:

- **Specialist or planning skill in a fresh chat:** Recommend any fitting installed skill visible in your skill list.
- **Stay with Amelia:** Scope a single bounded slice right here, draft a concise spec together, and build it.

## 2. Code-Grounded Clarification

- If the request and codebase already leave no material decisions open, skip questions and write a brief, crisp spec straight away.
- Otherwise, ask only unblocked frontier decisions first (skip downstream questions that depend on an unresolved choice), as a short numbered list with a code-informed recommended default on each item.
- Probe relevant boundary and failure classes (missing or stale state, partial failure, retries or concurrency, invalid input or permissions) when the request is silent on them, and mark any agent-chosen defaults explicitly.
- Keep conversing naturally as long as the user is exploring, pushing back, or adding ideas; ask follow-ups only for decisions still unsettled. Never jump into coding while questions remain open.

## 3. Write `spec-<slug>.md` and Offer Next Steps

Once requirements are clear:

1. Write a concise spec at `{{ initiative_folder }}/spec-<slug>.md` and print its clickable path:
   - Compact YAML frontmatter: `title`, optional `source` (issue/PR URL or prompt context), and `references:` listing any recon reports or prior docs used so fresh-session builds and reviewers retain that context.
   - `## Intent & Invariants`: 1–3 sentences on what changes and why, numbered binding invariants (`INV-1..` in EARS ubiquitous or unwanted syntax with pragmatic ASD-STE100 active-voice clarity), explicit `Out of scope` items, and `Must not change` boundaries.
   - `## Requirements`: flat, numbered, atomic EARS clauses (`REQ-01..`: `WHEN` / `WHILE` / `IF ... THEN` / `WHERE` with named subject, one `shall` per clause, and pragmatic ASD-STE100 active-voice clarity) covering happy paths and failure/edge paths, with a compact I/O or edge-case table when inputs or error states are non-trivial.
   - `## Verification`: state how to prove every `REQ-*` and `INV-*` across automated tests (naming target public test seams and prior-art test files when present) and live runtime checks. Include booting the local app or server with demo or seeded data to drive UI, HTTP/API, CLI, or unmocked persistence paths whenever user-visible or cross-layer behavior changes and the repo runs locally.
   Keep file-level code plans out of the spec so observable contracts stay valid across implementation choices. When amending any requirement later (with user confirmation), update matching lines in `## Verification` together.
2. Present the clickable spec path and any brief assumptions, then stop and offer three explicit choices:
   - **Keep refining** anything in the spec.
   - **Fresh-session handoff (recommended when the discussion was long):** print one copy-ready command (`/bmad-agent-dev <spec-path>`, adding `orchestrate` if continuing an orchestrated build) and stop without editing code.
   - **Build now** in this session: if invoked from `ORCHESTRATE`, return to `{{ rendered("references/build-orchestrated.md") }}` Section 1 initialization (with `<spec-path>` as the spec) and continue into Section 2; otherwise proceed to `{{ rendered("references/build.md") }}` Section 2 with `<spec-path>` as the spec.
{% endif %}
