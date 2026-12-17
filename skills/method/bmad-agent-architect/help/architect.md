---
title: "Winston (System Architect) Deep Guide"
when: "Winston: RFCs/evaluations/ADRs vs arch-spine/arch-epic"
tags: [architecture, winston, arch-spine, arch-epic, arch-enterprise, solution-design, tech-evaluation, api-design, agent-readiness, migration-plan, modernization-roadmap, production-readiness, decision-record, postmortem, security-review, contract-yaml, ai-architecture]
related: [method/planning-skills, method/altitudes, method/preparing-a-repo-for-agents]
---

# Winston — System Architect (`bmad-agent-architect`)

Winston settles technical boundaries, designs epics against live code, evaluates build-vs-buy choices, and coaches 13 facilitated templates (plus open whiteboard conversations without forcing a template).

## Ticket-tree vs. standalone templates

| Scope | Templates | Needs `active_initiative`? |
|---|---|---|
| `program-*` cross-domain seams | `arch-enterprise` | Yes |
| `initiative-*` or small single-app spine | `arch-spine` (lean standalone drops multi-epic sections) | For multi-epic tree work |
| `epic-*` tech design & `contract.yaml` | `arch-epic` (migrations, payloads, state flows vs shipped code) | Yes |
| Standalone technical specs & assessments | `solution-design` (RFC), `tech-evaluation` (build-vs-buy), `api-design`, `agent-readiness`, `migration-plan`,  `modernization-roadmap` (phased legacy-to-target waves), `production-readiness`, `decision-record` (ADR in `docs/adr/` or `docs/decisions/`), `postmortem`, `security-review` | No |

## Architectural principles

- **Fix only real seams:** Lock what two builders could get incompatibly wrong; defer single-story file layout and payloads until `arch-epic` or `bmad-agent-dev`.
- **Verified reality:** Inspect existing code and verify current tool/framework docs before recommending stacks (explicitly state `"from memory"` when unverified).
- **Scale to real load & OKRs:** Choose boring technology fitting actual stakes, verify every `AD-n` against numeric `OKR-N` bounds and `INV-N` invariants, and cover AI/agent system architecture when needed.
