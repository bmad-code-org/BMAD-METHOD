---
title: "Ghost Evals and gauntlets"
when: "Simulate users in live sessions or set up interactive tests"
tags: [ghostevals, gauntlet, ghosts, simulations, drivers, sessions, multi-turn, models, setup, cleanroom]
related: [bmad-eval/evals, bmad-eval/eval-best-practices]
---

# Send in the ghosts

Ask `bmad-eval` to “Compare my interview workflow with last week's version. Try a rushed expert and a first-timer. Watch for repeated questions.”

A ghost is a simulated person with private motivations. The driver gets the private brief and stopping rule, then adapts to what the workflow actually asks. Give Eval the scenario and models in chat. Each trial gets a fresh interactive session.

For personal use, test with the rules and skills you normally rely on. For distribution, try a cleanroom with the complete installation and normal host tools, excluding parent instructions, personal history and unrelated skills. Test missing tools separately.

A reusable `gauntlet.json` combines scenarios, ghosts, builds, models and criteria. On first use, Eval helps choose session controls, workspaces, drivers and evaluators. Save project or personal defaults through `bmad-customize` or keep the choices local to that experiment.

Ask to rerun one scenario or review the private report. Follow the evidence to the actual exchange and files. For a goal like “ready to forward,” the driver reviews the actual deliverable and decides when to stop. Check that the driver stayed in character before relying on the result. If sessions are unavailable, Eval can still give you a ready-to-try opening and private role.
