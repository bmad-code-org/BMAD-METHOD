---
title: "External Agent Skill Specifications and References"
when: "Agent Skills spec & Claude/Codex/Cursor loading"
tags: [references, specification, agentskills, claude-code, codex, cursor, skills-cli]
related: [toolsmith/craft]
---

# External Agent Skill Specifications and References

Give only the relevant links and summaries below; do not fetch these pages for questions BMad's own help already answers.

| Resource | Covers |
|---|---|
| [Agent Skills specification](https://agentskills.io/specification) | Open `SKILL.md` format (`name`, `description`, `scripts/`, `references/`, `assets/`, progressive disclosure). BMad uses `name` and `description` only. |
| [Agent Skills overview](https://agentskills.io/) | Ecosystem overview and compatible harnesses. |
| [Anthropic Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview) & [Best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) | 3-level progressive loading, third-person triggers, concise writing, eval-first practices. |
| [Anthropic skills repo](https://github.com/anthropics/skills) | Reference skills and `skill-creator` loop. |
| [Claude Code skills](https://code.claude.com/docs/en/skills) | Skill paths, `disable-model-invocation`, slash commands. |
| [Codex & ChatGPT skills](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills` discovery, explicit vs implicit firing, description budgets. |
| [Cursor rules](https://cursor.com/docs/rules) | `.mdc` format (`alwaysApply`, `description`, `globs`) converted by Toolsmith. |
| [`skills` CLI](https://github.com/vercel-labs/skills) & [skills.sh](https://skills.sh/) | `npx skills add` installer and public directory. |
| [Superpowers](https://github.com/obra/superpowers) | Skills-based authoring methodology. |
