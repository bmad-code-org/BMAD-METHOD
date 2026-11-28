---
name: bmod-toolsmith
description: Required bmod metadata. Never invoke this skill.
disable-model-invocation: true
---
This folder is the Toolsmith module's record, not something to run. Invoke the `bmad` skill with `setup toolsmith`; it sets the module up if it never was, and otherwise reports its state. If there is no `bmad` skill, say so and offer `npx skills add bmad-code-org/BMAD-METHOD --skill bmad`.
