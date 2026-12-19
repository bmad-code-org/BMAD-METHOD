---
title: Standardize on AGENTS.md and Call BMad Directly in IDEs
description: Keep project repos standardized on open AGENTS.md and invoke BMad skills directly inside IDEs instead of generic plan modes.
tags:
  - context
contributor: Brian & J
validated: v7.1+
---

Keep two clean boundaries across every coding tool and integrated development environment (IDE) your team uses:

1. **Standardize repositories on `AGENTS.md`**: Maintain one concise `AGENTS.md` (~60–120 lines) at the repository root through `bmad-project-context`, linking to deeper repo-native standards (`CONTRIBUTING.md`, `CODING_STANDARDS.md`, `TESTING.md`, `REVIEW.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `SECURITY.md`, `docs/adr/`) with trigger-gated pointers instead of adding competing repo-level vendor files beside it. Personal user-home profiles (such as `~/.claude/CLAUDE.md`) stay safe for individual preferences across projects.
2. **Invoke BMad skills directly inside IDEs**: In editors such as Cursor, call BMad agents and `bmad-agent-dev` directly in chat rather than switching into a generic built-in "Create Plan" mode that bypasses your `_bmad-output/` ticket state.

## Try This in Chat

```text
Run bmad-project-context to set up or audit our root AGENTS.md with only verified commands, pitfalls, and boundaries.
```

See [Repo-Native Docs for Agents](./repo-docs-for-agents.md) and [Set and Maintain Project Context](../existing-codebases/set-and-maintain-project-context.md).
