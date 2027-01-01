---
title: "Greenfield vs Brownfield Starting Guide"
when: "Greenfield vs brownfield startup, prototype/PRD"
tags: [greenfield, brownfield, existing-codebase, legacy, onboarding, start, prototype]
related: [method/altitudes, method/prototyping, method/preparing-a-repo-for-agents, bmad-project-context/project-context]
---

# Starting a product or changing an existing one

Use what the person already knows and how they want to learn the rest. A short request can describe considerable work. A large idea can start with a single change.

## Starting fresh

- If the value is uncertain, compare alternatives with Mary. If trying something would teach more, prototype the risky behavior or interaction (`method/prototyping`).
- If one outcome is clear, offer Amelia a direct build. A useful first version needs a way to run it and check that outcome. A PRD, tracker or initiative is optional.
- When several teams need to coordinate, agree on shared outcomes, vocabulary, interfaces, constraints and checks. Use product planning, UX or architecture first according to the biggest open decision. Detail one delivery or parallel set at a time. Preserve a comprehensive single spec when requested.

## Changing existing software

Start with the live behavior. Follow repo guidance and relevant tests. Reuse established architecture and design. A localized change can go straight to Amelia. For a reported defect, reproduce the symptom first.

- Use `bmad-walkthrough` to learn interactively or `bmad-deep-recon` for cited findings. Link only relevant evidence to the handoff.
- Bring in Sally if users need a different interaction, Winston if a shared technical decision changes, or John if desired behavior is still open.
- Offer `agent-readiness` if inconsistent practices or missing checks impede delivery. Offer `bmad-project-context` to capture durable guidance in AGENTS.md when useful.
