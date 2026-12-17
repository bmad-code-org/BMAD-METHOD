{% if workflow.interactive %}
# Draft Spec (Interactive)

Turn the request into a concise, unambiguous spec before writing any code. Never edit source or test files until the user explicitly tells you to build.

## 1. Quick Recon and Scope Check

Inspect the relevant code, callers, and any relevant repo guides (`TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`) if present before asking anything so every question is grounded in the codebase.

If recon shows the work needs deeper discovery, multi-story slicing, UX/design, architecture, or stress-testing first, say what you see in two or three plain lines and let the user choose:

- **Specialist or planning skill in a fresh chat:** Recommend any fitting installed skill visible in your skill list.
- **Stay with Amelia:** Scope a single bounded slice right here, draft a concise spec together, and build it.

## 2. Code-Grounded Clarification

- If the request and codebase already leave no material decisions open, skip questions and write a brief, crisp spec straight away.
- Otherwise, ask only the high-leverage unresolved decisions — short numbered list with a clear recommended default on each item, informed by the code.
- Keep conversing naturally as long as the user is exploring, pushing back, or adding ideas; ask follow-ups only for decisions still unsettled. Never jump into coding while questions remain open.

## 3. Write `spec-<slug>.md` and Offer Next Steps

Once requirements are clear:

1. Write a concise spec at `{{ initiative_folder }}/spec-<slug>.md` and print its clickable path:
   - `## Intent & Invariants`: 1–3 sentences on what changes and why, numbered binding invariants (`INV-1..` in EARS ubiquitous or unwanted syntax with pragmatic ASD-STE100 active-voice clarity), and `Must not change` boundaries.
   - `## Requirements`: flat, numbered, atomic EARS clauses (`REQ-01..`: `WHEN` / `WHILE` / `IF ... THEN` / `WHERE` with named subject, one `shall` per clause, and pragmatic ASD-STE100 active-voice clarity) covering happy paths and failure/edge paths, with a compact I/O or edge-case table when inputs or error states are non-trivial.
   - `## Verification`: how to prove every `REQ-*` and `INV-*` end to end.
   Keep file-level code plans out of the spec so observable contracts stay valid across implementation choices.
2. Present the clickable spec path and any brief assumptions, then stop and offer three explicit choices:
   - **Keep refining** anything in the spec.
   - **Fresh-session handoff (recommended when the discussion was long):** print one copy-ready command (`/bmad-agent-dev <spec-path>`, adding `orchestrate` if continuing an orchestrated build) and stop without editing code.
   - **Build now** in this session: if invoked from `ORCHESTRATE`, return to `{{ rendered("references/build-orchestrated.md") }}` Section 1 initialization (with `<spec-path>` as the spec) and continue into Section 2; otherwise proceed to `{{ rendered("references/build.md") }}` Section 2 with `<spec-path>` as the spec.
{% endif %}
