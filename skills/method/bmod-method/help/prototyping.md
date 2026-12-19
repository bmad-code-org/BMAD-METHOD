---
title: "Prototyping with the Method"
when: "Pre-plan prototyping: throwaway/prototype-plan/ux-quick"
tags: [prototyping, vibe-coding, prototype-plan, ux-quick, spike, throwaway]
related: [method/greenfield-vs-brownfield, method/altitudes]
---

# Prototyping with the Method

Prototypes prove feasibility, expose unknowns, and test user value cheaply before committing to a full spec. Anyone (PM, designer, analyst, engineer) can prototype.

## Ways to prototype

| Goal | Recommend | Why |
|---|---|---|
| Fast throwaway to test an idea | Prompt directly (no skill) | Lowest overhead when code will be discarded. |
| Working first slice with quick spec, tests, review, local commit | `bmad-agent-dev` with short prompt | Investigates existing code first so changes fit the repo. |
| Recorded hypothesis + structured spike | John (`prototype-plan`) → `bmad-agent-dev` (`auto`) → Outcome update | Captures goal and kill criteria, runs the spike, then updates Outcome with what it taught. |
| Key screens and flows before code | Sally (`ux-quick` or `ux-system`) | Produces `DESIGN.md`, `EXPERIENCE.md`, and HTML mockups. |
| Technical unknown from docs/code/history | `bmad-deep-recon` | Answers feasibility questions via research instead of code. |

## After the prototype: decide explicitly

Never let a throwaway prototype accidentally become production code with no spec:

- **Throw away (default for enterprise/non-engineer prototypes):** Capture what worked, surprised you, and failed; hand those notes to Sofia (`initiative-*` or `epic-*`) or Mary (`brief`/`prfaq`) and build cleanly.
- **Keep it:** Treat as brownfield (`method/greenfield-vs-brownfield`): run `bmad-project-context`, have Sofia write the container SOT, and have Winston ratify existing decisions before slicing remaining work.
- **Drop:** Stop; the prototype did its job cheaply.
