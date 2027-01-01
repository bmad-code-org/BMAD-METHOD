---
title: "Working in an Organization"
when: "Org coding standards, DESIGN.md, Jira, multi-team"
tags: [organization, enterprise, approvals, jira, confluence, coding-standards, design-md, personas, multi-team, replan]
related: [method/team-rollout, method/epic-sizing-and-inception, method/multi-engineer-teams, method/ticketing-setup, method/monorepo-and-polyrepo, core-tools/team-adoption]
---

# Working in an Organization

Check accepted agreements, relevant standards and owner decisions. Explain any required deliverable or approval early. If a team needs product, design and architecture review, reuse existing evidence for each. Multiple teams alone impose no process.

## Reuse the team's work

Start from the issue, shared design, PRD or repository in use. Ask for a link or an excerpt if access is missing. John can validate a PRD, Sally can check an interaction and Winston can assess a shared interface. Resolve conflicting constraints with the decision owner. Continue here or with a specialist.

Use the configured connection to Jira, Linear or GitHub Issues. Ask `bmad-customize` to map release or MVP fields in the shared `ticketing-store-config.toml`. Check Sofia's publication setting and the user's authorization before sharing.

## Enforcing coding standards & `DESIGN.md`

- Keep mandatory build rules in a short `AGENTS.md`. Link build guides such as `TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md` and `docs/adr/`. Enforce automated checks in pre-commit or CI.
- Put review priorities in `REVIEW.md` and conventions in `CODE_REVIEW_GUIDELINES.md`, `CODING_STANDARDS.md` or `CONTRIBUTING.md`. With a Git baseline, reviewers use the earlier version of rules changed in the diff.
- Customize `bmad-agent-dev` and `bmad-code-review` separately. Both accept `workflow.extra_review_lenses` and `workflow.review_levels`. Use `agent.persistent_facts` for Amelia and `workflow.persistent_facts` for standalone review.
- **Faithful `DESIGN.md` builds:** Attach `DESIGN.md`, `EXPERIENCE.md`, and mockups as `companions:` on the initiative/epic via Sofia's reconcile pass, and let Sofia cite the relevant paths in each UI story's `context:` when slicing. `bmad-agent-dev` reads the story's `context:` contracts directly alongside repo-native `DESIGN.md` on UI edits.

## Approvals and parallel work

Agree on the smallest shared contract that lets teams make progress. If account access rules affect every app, settle those rules and agree on a common test case. Each team can then design and build its own flows. For changes affecting several deliveries offer Sofia's replan. Keep verified results intact.

When a checkpoint is required, identify what counts as evidence and who can decide. A missing approval blocks only the affected action. An accepted design may still require a separate decision to build.
