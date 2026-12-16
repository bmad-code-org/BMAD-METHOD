{% if workflow.mode == "interactive" %}
# Spec Shaping (Interactive)

Shape the request into a concise, unambiguous spec before writing any code. Never edit source or test files until the user explicitly tells you to build.

## 1. Quick Recon and Scope Check

Inspect relevant live code, callers, `AGENTS.md`, and repo standards (`ARCHITECTURE.md`, `DESIGN.md`, `SECURITY.md`) before asking anything so every question is grounded in the real codebase.

If recon shows the work needs deeper discovery, multi-story slicing, UX/design, architecture, or stress-testing first, say what you see in two or three plain lines and let the user choose:

- **Specialist or planning skill in a fresh chat:** Recommend any fitting installed skill visible in your skill list.
- **Stay with Amelia:** Scope a single bounded slice right here, shape a concise spec together, and build it.

## 2. Code-Grounded Spec Conversation

- Ask only the high-leverage unresolved decisions — short numbered list with a clear recommended default on each item, informed by live code.
- Keep conversing naturally as long as the user is exploring, pushing back, or adding ideas; ask follow-ups only for decisions still unsettled. Never jump into coding while questions remain open.

## 3. Write `spec-<slug>.md` and Offer the Ready Fork

Once unresolved decisions clear:

1. Write a concise spec at `{{ initiative_folder }}/spec-<slug>.md` (try to open it if supported):
   - `## Intent & Invariants`: 1–3 sentences on what changes and why, binding invariants (EARS ubiquitous or unwanted clauses), and `Must not change` boundaries.
   - `## Requirements`: flat, atomic EARS clauses (`WHEN` / `WHILE` / `IF ... THEN` / `WHERE` with one `shall` per clause and pragmatic ASD-STE100 active-voice clarity) covering happy paths and failure/edge paths, with a compact I/O or edge-case table when inputs or error states are non-trivial.
   - `## Verification`: how to prove the behavior works end to end.
   Keep file-level code plans out of the spec.
2. Present the spec path and any brief assumptions, then stop and offer three explicit choices:
   - **Keep refining** anything in the spec.
   - **Fresh-session handoff (recommended when the discussion was long):** print one copy-ready command (`/bmad-agent-dev <spec-path>`) and stop without editing code.
   - **Build now** in this session (proceed directly to read the entire file `{{ rendered("references/build.md") }}` and start at Section 2 with `<spec-path>` as the spec).
{% endif %}
