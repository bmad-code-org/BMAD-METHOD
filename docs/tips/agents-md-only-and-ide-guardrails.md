---
title: Standardize on AGENTS.md and Call BMad Directly in IDEs
description: Keep project repos standardized on open AGENTS.md and invoke BMad skills directly inside IDEs instead of generic plan modes.
tags:
  - context
contributor: Brian & J
validated: v7.1+
---

Keep two clean boundaries across every coding tool and integrated development environment (IDE) your team uses:

1. **Standardize repositories on `AGENTS.md`**: Maintain one concise project instruction block at the repository root through `bmad-project-context`. Avoid adding competing repo-level vendor files that duplicate or split instructions beside it. If a tool requires another root filename such as `CLAUDE.md`, keep project rules in `AGENTS.md` and use a verified one-line `@AGENTS.md` import bridge rather than a separate instruction set. Personal operating-system user-home profiles (such as `~/.claude/CLAUDE.md`) stay safe for individual preferences across projects.
2. **Invoke BMad skills directly inside IDEs**: In editors such as Cursor, call BMad agents and `bmad-build` directly in chat rather than switching into a generic built-in "Create Plan" mode that bypasses your `_bmad-output/` ticket state.

## Try This in Chat

```text
Run bmad-project-context to set up or audit our root AGENTS.md with only verified commands, pitfalls, and boundaries.
```

See [Set and Maintain Project Context](../existing-codebases/set-and-maintain-project-context.md).
