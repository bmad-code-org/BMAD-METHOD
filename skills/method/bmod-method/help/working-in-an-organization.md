---
title: "Working in an Organization"
when: "Org coding standards, DESIGN.md, Jira, multi-team"
tags: [organization, enterprise, approvals, jira, confluence, coding-standards, design-md, personas, multi-team, replan]
related: [method/team-rollout, method/epic-sizing-and-inception, method/multi-engineer-teams, method/ticketing-setup, method/monorepo-and-polyrepo, core-tools/team-adoption]
---

# Working in an Organization

Use the full path (`prd`, `ux-system` if UI-bearing, `arch-spine`, Epic Inception, tracking) when external stakeholders must approve scope, multiple teams/epics share contracts, or compliance mandates named deliverables. Solo builders or aligned small teams skip straight to Sofia or `bmad-agent-dev`.

## Existing PRDs, trackers & Confluence

- **Existing PRD / docs:** Pass external PRDs to John (`bmad-agent-pm`) to `validate` read-only or reshape into an altitude-appropriate `prd` (tagging gaps `[ASSUMPTION]`). Never hand-edit generated `prd-*.md` files; update via John so diffs stay consistent.
- **Sally & Winston:** Both inherit existing design systems, architecture docs, and live code rather than inventing greenfield stacks.
- **Jira, Linear, GitHub Issues:** Keep your tracker for team visibility and reviews. Markdown files remain the working spec; Sofia syncs via `publication` (`at_inception` or `on_start`) without overwriting local result files or legacy build plans. Teams with custom release/MVP fields can add them via `bmad-customize` on Sofia.

## Roles, personas, and document ownership

Each artifact has one owning agent so downstream specs never conflict silently (one person can wear several hats — roles are clean context lenses, not required headcount):

| Role | Skill | Owns |
|---|---|---|
| Analyst | `bmad-agent-analyst` | `brief`, `prfaq`, `opportunity`, `business-case`, `narrative`, `brd` |
| Product manager | `bmad-agent-pm` | `prd-program`, `prd`, `prd-epic`, `srs`, `pitch`, `launch`, `prototype-plan` |
| Designer | `bmad-agent-ux-designer` | `DESIGN.md`, `EXPERIENCE.md`, `BRAND.md`, mockups |
| Architect | `bmad-agent-architect` | `arch-enterprise`, `arch-spine`, `arch-epic` (+ `contract.yaml`), RFCs, readiness, ADRs |
| Epic / Board / Delivery | `bmad-agent-po`, `bmad-agent-dev`, `bmad-retrospective` | Container SOTs, ticket tree, stories, local result files, code, retrospectives |

**Why distinct personas beat one orchestrator:** Separating Mary, John, Sally, Winston, Sofia, and Amelia keeps each session's context focused on one discipline's rubric (product discovery vs. architecture vs. verification) instead of blending conflicting goals in one long prompt.

## Enforcing coding standards & `DESIGN.md`

- **Coding standards & gates:** Keep `AGENTS.md` short for mandatory always-on build rules (`bmad-project-context`), keep build-time guides in `TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, and `docs/adr/` and review-time standards in `REVIEW.md`, `CODE_REVIEW_GUIDELINES.md`, `CODING_STANDARDS.md`, and `CONTRIBUTING.md` (loaded hierarchically during review at `baseline_revision` when modified; put mandatory build-time rules in `AGENTS.md` or `agent.persistent_facts`). Wire extra team review checks into `workflow.extra_review_lenses` and custom tiers into `[[workflow.review_levels]]` in `_bmad/custom/bmad-agent-dev.toml` (with standing context in `agent.persistent_facts`) or `_bmad/custom/bmad-code-review.toml` (with standing context in `workflow.persistent_facts`; see `core-tools/team-adoption`), and enforce lint, test, and suppression checks via `.pre-commit-config.yaml`/CI.
- **Faithful `DESIGN.md` builds:** Attach `DESIGN.md`, `EXPERIENCE.md`, and mockups as `companions:` on the initiative/epic via Sofia's reconcile pass, and let Sofia cite the relevant paths in each UI story's `context:` when slicing. `bmad-agent-dev` reads the story's `context:` contracts directly alongside repo-native `DESIGN.md` on UI edits.

## Multi-team, multi-app & sign-off gates

- **Multi-app / multi-team:** Put shared cross-app/API work in a `program-*` container (`prd-program` + `arch-enterprise` for coupled seams, or `narrative`/`charter` + rollup if loose) at the workspace root above repos (`method/monorepo-and-polyrepo`).
- **Sign-off gates:** Mary's PRFAQ verdict → John's PRD validation → Winston's `arch-spine` review → Sofia's slicing approval at Epic Inception → `bmad-retrospective` verdict.
- **Mid-flight changes:** Always start with Sofia (`bmad-agent-po` `REPLAN` — "this changed, what now"): she maps story, cross-epic, and companion blast radius, resolves contained changes in one pass, and routes only invalidated product (`John`), UX (`Sally`), or architecture (`Winston`) companions with focused briefs before a final reconcile pass (never rewriting built result files or legacy plans).
