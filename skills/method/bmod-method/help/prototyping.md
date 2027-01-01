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

## Learning from a prototype

Try the uncertain part with realistic, safe data. Compare distinct interactions for the same task. For a rule or state change, make the before and after visible and try a counterexample. Give the person a way to try it and decide.

They can iterate, stop or carry the findings into a real build. Retain their decisions, what changed and what still needs proof. A prototype may be disposable. If they want to keep code, assess the gaps against the intended use and verify it before treating it as ready.
