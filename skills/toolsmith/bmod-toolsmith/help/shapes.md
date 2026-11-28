---
title: "Toolsmith Shapes (Skills, Agents, Memory Agents, Modules)"
when: "Skill/module shapes (plain/agent/memory/utility)"
tags: [shapes, plain-skill, agent, memory-agent, rendered-skill, script-utility, module, sanctum]
related: [toolsmith/craft, toolsmith/packaging-and-registration]
---

# Toolsmith Shapes

Smithy picks the shape from discovery (purpose, consumer, output) and names it in the execution plan; users do not need to pick a shape up front.

| Shape | When Smithy chooses it | Core files |
|---|---|---|
| **Plain skill** | Default for one repeatable job with no persona or cross-session memory. | `SKILL.md`, optional `references/`, `scripts/`, `assets/`, `customize.toml`, `bmod.toml` |
| **Agent with capabilities** | User wants a persistent persona (`<prefix>-agent-<name>`) guiding related capabilities across turns. | `SKILL.md`, `customize.toml` (`[agent]` + `[[agent.menu]]`), capability refs, optional `doc-templates/` |
| **Memory agent** | Agent must accrue knowledge across daily sessions (30th session materially differs from 1st); fails test → stateless agent + `persistent_facts`. | Bootloader `SKILL.md`, `customize.toml` (`[[agent.dominion]]`), `wake.py` + `init_sanctum.py` managing `_bmad/memory/<skill>/` |
| **Rendered skill / agent** | Explicitly requested for compile-time template filling via `render_skill.py` (`bmad-build` is one). Never used for memory agents. | `workflow.md` / step templates rendered at activation |
| **Script-backed utility** | Most work has one deterministic answer per input (parsing, counting, path resolution, transforms). | Thin `SKILL.md` + PEP 723 `scripts/*.py` + external `tests/` |
| **Document template** | User talks through a structured document (`bmad-facilitate` authors it; Smithy decides fit and wires agents). | `template-<id>.md` in `doc-templates/` or `assets/` |
| **Single-skill module** | Default registration for one skill in a BMad project. | `bmod.toml` holding both `[bmod]` and `[skill]` + `help/routing.toml` |
| **Multi-skill module** | Several related skills sharing config, help, and roster. | `bmod-<code>/` record folder (`bmod.toml`, stub `SKILL.md`, `help/routing.toml`, `roster.toml`, `retired.toml`) + member folders |

## Memory-agent specifics

- **Sanctum & dominion:** `_bmad/memory/<skill>/` holds identity (`PERSONA`, `CREED`, `BOND`, `HOW-I-REMEMBER`, `CAPABILITIES`) and `memory/<kind>/` + write-once `raw/`. Built-in capabilities and scripts stay in the skill so updates reach born agents.
- **First Breath & Pulse:** First run discovers user name/language and mission (marking `memory/.born`); optional `PULSE.md` runs scheduled tending and tasks.
