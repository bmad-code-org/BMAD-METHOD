---
title: "Toolsmith Shapes (Skills, Agents, Memory Agents, Modules)"
when: "Skill/module shapes (plain/agent/memory/rendered)"
tags: [shapes, plain-skill, agent, memory-agent, rendered, document-template, module, sanctum]
related: [toolsmith/craft, toolsmith/packaging-and-registration]
---

# Toolsmith Shapes

Smithy picks the shape from discovery (purpose, consumer, output) and names it in the execution plan; users do not need to pick a shape up front.

| Shape | When Smithy chooses it | Core files |
|---|---|---|
| **Plain skill** | Default for one repeatable job with no persona or cross-session memory. Uses goal prose, inline shell commands, or earned PEP 723 `scripts/*.py` + `tests/` when deterministic or scale requirements beat shell tools. | `SKILL.md`, optional `references/`, `scripts/`, `assets/`, `customize.toml`, `bmod.toml` |
| **Agent with capabilities** | User wants a persistent persona (`<prefix>-agent-<name>`) guiding related capabilities across turns. | `SKILL.md`, `customize.toml` (`[agent]` + `[[agent.menu]]`), capability refs, optional `doc-templates/` |
| **Memory agent** | Agent must accrue knowledge across daily sessions (30th session materially differs from 1st); fails test → stateless agent + `persistent_facts`. | Bootloader `SKILL.md`, `customize.toml` (`[[agent.dominion]]`), `wake.py` + `init-sanctum.py` managing `_bmad/memory/<skill>/` |
| **Rendered skill / agent** | Explicitly requested for compile-time Jinja rendering via `render_skill.py` (`bmad-agent-dev` is one). Never used for memory agents. | `workflow.md`, step or capability templates, and `customize.toml` rendered at activation |
| **Document template** | User talks through a structured document (`bmad-facilitate` authors it; Smithy decides fit and wires agents). | `template-<id>.md` in `doc-templates/` or `assets/` |
| **Module (single- or multi-skill)** | Default registration in a BMad project: one skill folder (module metadata + skill help) or a shared `bmod-<code>/` record (`help/`, `roster.toml`, `retired.toml`) beside member folders. | `bmod.toml`, `help/routing.toml`, optional `roster.toml` and `retired.toml` |

## Memory-agent specifics

- **Sanctum & dominion:** `_bmad/memory/<skill>/` holds identity (`PERSONA`, `CREED`, `BOND`, `HOW-I-REMEMBER`, `CAPABILITIES`) and `memory/<kind>/` + write-once `raw/`. Built-in capabilities and scripts stay in the skill so updates reach born agents.
- **First Breath & Pulse:** First run discovers user name/language and mission (marking `memory/.born`); optional `PULSE.md` runs scheduled tending and tasks.
