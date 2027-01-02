---
title: "Toolsmith Shapes (Skills, Agents, Memory Agents, Modules)"
when: "Skill/module shapes (plain/agent/memory/rendered)"
tags: [language, shapes, plain-skill, agent, memory-agent, rendered, document-template, module, sanctum]
related: [toolsmith/craft, toolsmith/packaging-and-registration]
---

# Toolsmith Shapes

Add `--resolve-languages` to the plain skill’s activation call and follow its guidance before speaking. Leave standalone preferences to the user’s own instructions. Rendered workflows use `language_guidance` at entry, `document_language_guidance` before writing and `conversation_language_guidance` before choices. Test a template handoff with different languages for chat and documents. Check that resuming in another chat language preserves the draft. Preserve keys at every depth, machine headings and IDs.

For chat, use `agent.icon` for a person and `workflow.icon` for an activity. Show the speaker first. Keep script results and documents free of chat prefixes.

Smithy picks the shape from discovery (purpose, consumer, output) and names it in the execution plan; users do not need to pick a shape up front.

| Shape | When Smithy chooses it | Core files |
|---|---|---|
| **Plain skill** | Default for one repeatable job with no persona or cross-session memory. Bundle a script only when the job needs a guarantee the model and available tools cannot reliably provide. | `SKILL.md`, optional `references/`, `scripts/`, `assets/`, `customize.toml`, `bmod.toml` |
| **Agent with capabilities** | Use a recurring stance or voice when it helps. A sentence can add a capability to an ordinary conversation. Offer a menu only when useful. | `SKILL.md` and `customize.toml` with optional routes and references |
| **Memory agent** | One owner wants history that changes future decisions. Use a shared source for team policy. | Bootloader, identity templates, wake and setup scripts |
| **Rendered skill / agent** | Explicitly requested for compile-time Jinja rendering via `render_skill.py` (`bmad-agent-dev` is one). Never used for memory agents. | `workflow.md`, step or capability templates, and `customize.toml` rendered at activation |
| **Document template** | User talks through a structured document (`bmad-facilitate` authors it; Smithy decides fit and wires agents). | `template-<id>.md` in `doc-templates/` or `assets/` |
| **Module (single- or multi-skill)** | Default registration in a BMad project: one skill folder (module metadata + skill help) or a shared `bmod-<code>/` record (`help/`, `customize.toml`, `retired.toml`) beside member folders. | `bmod.toml`, `help/routing.toml`, optional `customize.toml` and `retired.toml` |

Toolsmith identifies each bundled Python helper and its destination before copying. You can inspect the source and verify the copies are identical.

## Memory-agent specifics

- **Sanctum & dominion:** `_bmad/memory/<skill>/` holds identity (`PERSONA`, `CREED`, `BOND`, `HOW-I-REMEMBER`, `CAPABILITIES`) and `memory/<kind>/` and approved `raw/` sources. Built-in capabilities and scripts stay in the skill so updates reach born agents.
- First Breath asks before saving personal details or reopening unfinished answers. Decline for one-off help. Completed setups wake normally. Ask to inspect, correct or forget a fact. Add `--map-offset 40` to the wake command for the next page of folders. Enable Pulse only after approving the completed checklist and schedule. Scheduled tasks respect agent settings and stop if they cannot resolve them.
